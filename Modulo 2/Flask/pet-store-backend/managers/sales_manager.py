from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from cache_manager import (
    ALL_INVOICES_KEY,
    INVOICE_TTL,
    get_cache,
    invoice_key,
    user_invoices_key,
)
from database import SessionLocal
from errors import BadRequestError, ConflictError, NotFoundError
from managers.cart_manager import cart_manager
from managers.product_manager import product_manager
from models import (
    CART_COMPLETED,
    INVOICE_PAID,
    INVOICE_PARTIALLY_RETURNED,
    INVOICE_RETURNED,
    BillingAddress,
    Invoice,
    InvoiceItem,
    Payment,
    Product,
    Return,
    ReturnItem,
    utc_now,
)


def invoice_loading_options():
    return (
        selectinload(Invoice.user),
        selectinload(Invoice.items),
        selectinload(Invoice.billing_address),
        selectinload(Invoice.payment),
        selectinload(Invoice.returns)
        .selectinload(Return.items)
        .selectinload(ReturnItem.invoice_item),
    )


class SalesManager:
    # -----------------------------------------------------------------------
    # Checkout: cart -> invoice
    # -----------------------------------------------------------------------

    def checkout(self, cart_id, user, billing_address, payment):
        with SessionLocal() as session:
            cart = cart_manager.load_editable_cart(session, cart_id, user)

            if not cart.items:
                raise BadRequestError("The cart is empty")

            products = self._lock_products(
                session, [item.product_id for item in cart.items]
            )

            # 1. Validate the stock of every product before changing anything.
            for item in cart.items:
                product = products[item.product_id]

                if item.quantity > product.stock:
                    raise ConflictError(
                        f"Not enough stock for '{product.name}'. "
                        f"Available: {product.stock}"
                    )

            total = sum(
                (products[item.product_id].price * item.quantity for item in cart.items),
                Decimal("0"),
            )

            # 2. Create the invoice and its related records.
            invoice = Invoice(
                user_id=user["id"],
                cart_id=cart.id,
                total=total,
                status=INVOICE_PAID,
            )
            session.add(invoice)
            session.flush()  # Generates invoice.id
            invoice.invoice_number = f"INV-{invoice.id:06d}"

            for item in cart.items:
                product = products[item.product_id]
                invoice.items.append(InvoiceItem(
                    product_id=product.id,
                    product_name=product.name,
                    unit_price=product.price,
                    quantity=item.quantity,
                ))
                # 3. Reduce the stock of each product sold.
                product.stock -= item.quantity

            invoice.billing_address = BillingAddress(**billing_address)
            invoice.payment = Payment(amount=total, **payment)

            # 4. The cart is finished and cannot be modified anymore.
            cart.status = CART_COMPLETED
            cart.completed_at = utc_now()

            session.commit()

            invoice_number = invoice.invoice_number
            product_ids = list(products)

        product_manager.invalidate(product_ids)
        self._invalidate_invoice_lists(user["id"])

        return self.get_invoice(invoice_number, user, is_admin=True)

    # -----------------------------------------------------------------------
    # Invoices
    # -----------------------------------------------------------------------

    def get_invoices(self, user, include_all_users):
        cache = get_cache()
        key = ALL_INVOICES_KEY if include_all_users else user_invoices_key(user["id"])

        cached_invoices = cache.get_data(key)

        if cached_invoices is not None:
            return cached_invoices

        with SessionLocal() as session:
            statement = select(Invoice).options(*invoice_loading_options())

            if not include_all_users:
                statement = statement.where(Invoice.user_id == user["id"])

            statement = statement.order_by(Invoice.created_at.desc(), Invoice.id.desc())
            invoices = session.scalars(statement).all()
            result = [self.serialize(invoice) for invoice in invoices]

        cache.store_data(key, result, INVOICE_TTL)
        return result

    def get_invoice(self, invoice_number, user, is_admin):
        cache = get_cache()
        invoice = cache.get_data(invoice_key(invoice_number))

        if invoice is None:
            with SessionLocal() as session:
                db_invoice = self._load_invoice(session, invoice_number)
                invoice = self.serialize(db_invoice)

            cache.store_data(invoice_key(invoice_number), invoice, INVOICE_TTL)

        # The ownership check runs on cached data too.
        if not is_admin and invoice["user"]["id"] != user["id"]:
            raise NotFoundError("Invoice not found")

        return invoice

    def update_billing_address(self, invoice_number, data):
        with SessionLocal() as session:
            invoice = self._load_invoice(session, invoice_number)

            for field, value in data.items():
                setattr(invoice.billing_address, field, value)

            session.commit()
            user_id = invoice.user_id

        self._invalidate_invoice(invoice_number, user_id)
        return self.get_invoice(invoice_number, None, is_admin=True)

    def delete_invoice(self, invoice_number):
        """Voids an invoice and puts back the units that were not returned."""
        with SessionLocal() as session:
            invoice = self._load_invoice(session, invoice_number)
            product_ids = [item.product_id for item in invoice.items if item.product_id]
            products = self._lock_products(session, product_ids)

            for item in invoice.items:
                pending_units = item.quantity - item.returned_quantity

                if item.product_id in products and pending_units > 0:
                    products[item.product_id].stock += pending_units

            user_id = invoice.user_id
            session.delete(invoice)
            session.commit()

        product_manager.invalidate(list(products))
        self._invalidate_invoice(invoice_number, user_id)

    # -----------------------------------------------------------------------
    # Returns
    # -----------------------------------------------------------------------

    def create_return(self, invoice_number, admin_user, items, reason):
        with SessionLocal() as session:
            invoice = self._load_invoice(session, invoice_number)
            invoice_items = {item.id: item for item in invoice.items}

            requested = {}
            for entry in items:
                invoice_item = invoice_items.get(entry["invoice_item_id"])

                if invoice_item is None:
                    raise NotFoundError(
                        f"Invoice item {entry['invoice_item_id']} does not "
                        "belong to this invoice"
                    )

                if invoice_item.id in requested:
                    raise BadRequestError("Each invoice item can appear only once")

                available = invoice_item.quantity - invoice_item.returned_quantity

                if entry["quantity"] > available:
                    raise ConflictError(
                        f"Only {available} unit(s) of '{invoice_item.product_name}' "
                        "can still be returned"
                    )

                requested[invoice_item.id] = entry["quantity"]

            product_ids = [
                invoice_items[item_id].product_id
                for item_id in requested
                if invoice_items[item_id].product_id
            ]
            products = self._lock_products(session, product_ids)

            refund_amount = Decimal("0")
            return_record = Return(
                processed_by=admin_user["id"],
                reason=reason,
                refund_amount=Decimal("0"),
            )

            for item_id, quantity in requested.items():
                invoice_item = invoice_items[item_id]
                invoice_item.returned_quantity += quantity
                refund_amount += invoice_item.unit_price * quantity
                return_record.items.append(
                    ReturnItem(invoice_item=invoice_item, quantity=quantity)
                )

                # Restores the stock (if the product still exists).
                if invoice_item.product_id in products:
                    products[invoice_item.product_id].stock += quantity

            return_record.refund_amount = refund_amount
            invoice.returns.append(return_record)
            invoice.status = self._calculate_status(invoice)

            session.commit()
            user_id = invoice.user_id

        product_manager.invalidate(list(products))
        self._invalidate_invoice(invoice_number, user_id)
        return self.get_invoice(invoice_number, None, is_admin=True)

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _load_invoice(session, invoice_number):
        statement = (
            select(Invoice)
            .options(*invoice_loading_options())
            .where(Invoice.invoice_number == invoice_number)
        )
        invoice = session.scalar(statement)

        if invoice is None:
            raise NotFoundError("Invoice not found")

        return invoice

    @staticmethod
    def _lock_products(session, product_ids):
        if not product_ids:
            return {}

        # FOR UPDATE stops two purchases from selling the same stock at once.
        # The ids are sorted to always lock rows in the same order.
        # populate_existing reloads products that were already in the session
        # (for example, loaded with the cart), so the stock read is current.
        statement = (
            select(Product)
            .where(Product.id.in_(product_ids))
            .order_by(Product.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return {product.id: product for product in session.scalars(statement)}

    @staticmethod
    def _calculate_status(invoice):
        returned_units = sum(item.returned_quantity for item in invoice.items)
        total_units = sum(item.quantity for item in invoice.items)

        if returned_units == 0:
            return INVOICE_PAID
        if returned_units == total_units:
            return INVOICE_RETURNED
        return INVOICE_PARTIALLY_RETURNED

    @staticmethod
    def _invalidate_invoice_lists(user_id):
        get_cache().delete_data(ALL_INVOICES_KEY, user_invoices_key(user_id))

    def _invalidate_invoice(self, invoice_number, user_id):
        get_cache().delete_data(
            invoice_key(invoice_number),
            ALL_INVOICES_KEY,
            user_invoices_key(user_id),
        )

    @staticmethod
    def serialize(invoice):
        address = invoice.billing_address
        payment = invoice.payment
        refunded_total = sum(
            (return_record.refund_amount for return_record in invoice.returns),
            Decimal("0"),
        )

        return {
            "invoice_number": invoice.invoice_number,
            "status": invoice.status,
            "user": {
                "id": invoice.user.id,
                "name": invoice.user.name,
                "email": invoice.user.email,
            },
            "cart_id": invoice.cart_id,
            "total": float(invoice.total),
            "refunded_total": float(refunded_total),
            "created_at": invoice.created_at.isoformat(),
            "items": [
                {
                    "id": item.id,
                    "product_id": item.product_id,
                    "product_name": item.product_name,
                    "unit_price": float(item.unit_price),
                    "quantity": item.quantity,
                    "returned_quantity": item.returned_quantity,
                    "subtotal": float(item.unit_price * item.quantity),
                }
                for item in invoice.items
            ],
            "billing_address": {
                "full_name": address.full_name,
                "email": address.email,
                "phone": address.phone,
                "address_line": address.address_line,
                "city": address.city,
                "province": address.province,
                "postal_code": address.postal_code,
                "country": address.country,
            },
            "payment": {
                "method": payment.method,
                "amount": float(payment.amount),
                "card_holder": payment.card_holder,
                "card_last_four": payment.card_last_four,
                "sinpe_phone": payment.sinpe_phone,
                "sinpe_reference": payment.sinpe_reference,
                "paid_at": payment.paid_at.isoformat(),
            },
            "returns": [
                {
                    "id": return_record.id,
                    "reason": return_record.reason,
                    "refund_amount": float(return_record.refund_amount),
                    "processed_by": return_record.processed_by,
                    "created_at": return_record.created_at.isoformat(),
                    "items": [
                        {
                            "invoice_item_id": return_item.invoice_item_id,
                            "product_name": return_item.invoice_item.product_name,
                            "quantity": return_item.quantity,
                        }
                        for return_item in return_record.items
                    ],
                }
                for return_record in invoice.returns
            ],
        }


sales_manager = SalesManager()
