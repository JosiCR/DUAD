from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import SessionLocal
from errors import ConflictError, ForbiddenError, NotFoundError
from models import (
    CART_COMPLETED,
    CART_OPEN,
    ROLE_ADMIN,
    Cart,
    CartItem,
    Product,
    utc_now,
)

VALID_CART_STATUSES = (CART_OPEN, CART_COMPLETED)


class CartManager:
    def get_all(self, user, include_all_users=False, status=None):
        with SessionLocal() as session:
            statement = select(Cart).options(
                selectinload(Cart.items).selectinload(CartItem.product)
            )

            if not include_all_users:
                statement = statement.where(Cart.user_id == user["id"])

            if status is not None:
                statement = statement.where(Cart.status == status)

            statement = statement.order_by(Cart.updated_at.desc(), Cart.id.desc())
            carts = session.scalars(statement).all()

            return [self.serialize(cart) for cart in carts]

    def create(self, user):
        with SessionLocal() as session:
            cart = Cart(user_id=user["id"], status=CART_OPEN)
            session.add(cart)
            session.commit()
            session.refresh(cart)

            return self.serialize(cart)

    def get(self, cart_id, user, is_admin):
        with SessionLocal() as session:
            cart = self.load_cart(session, cart_id, user, is_admin)
            return self.serialize(cart)

    def delete(self, cart_id, user):
        with SessionLocal() as session:
            cart = self.load_editable_cart(session, cart_id, user)
            session.delete(cart)
            session.commit()

    def add_item(self, cart_id, user, product_id, quantity):
        with SessionLocal() as session:
            cart = self.load_editable_cart(session, cart_id, user)
            product = self._get_product(session, product_id)

            item = self._find_item(cart, product_id)
            new_quantity = quantity + (item.quantity if item else 0)
            self._check_stock(product, new_quantity)

            if item:
                item.quantity = new_quantity
            else:
                cart.items.append(CartItem(product=product, quantity=quantity))

            self._touch(cart)
            session.commit()
            return self.serialize(cart)

    def set_item_quantity(self, cart_id, user, product_id, quantity):
        with SessionLocal() as session:
            cart = self.load_editable_cart(session, cart_id, user)
            item = self._find_item(cart, product_id)

            if item is None:
                raise NotFoundError("That product is not in the cart")

            self._check_stock(item.product, quantity)
            item.quantity = quantity

            self._touch(cart)
            session.commit()
            return self.serialize(cart)

    def remove_item(self, cart_id, user, product_id):
        with SessionLocal() as session:
            cart = self.load_editable_cart(session, cart_id, user)
            item = self._find_item(cart, product_id)

            if item is None:
                raise NotFoundError("That product is not in the cart")

            cart.items.remove(item)
            self._touch(cart)
            session.commit()
            return self.serialize(cart)

    # -----------------------------------------------------------------------
    # Helpers (also used by the sales manager)
    # -----------------------------------------------------------------------

    @staticmethod
    def get_cart_with_products(session, cart_id):
        """Loads the cart, its items and their products in 3 queries total.

        Without selectinload, serialize() would run one extra query per
        product when it reads item.product (the N+1 problem).
        """
        statement = (
            select(Cart)
            .options(selectinload(Cart.items).selectinload(CartItem.product))
            .where(Cart.id == cart_id)
        )
        return session.scalar(statement)

    def load_cart(self, session, cart_id, user, is_admin):
        cart = self.get_cart_with_products(session, cart_id)

        # A client gets 404 for other people's carts so they cannot
        # discover which cart ids exist.
        if cart is None or (not is_admin and cart.user_id != user["id"]):
            raise NotFoundError("Cart not found")

        return cart

    def load_editable_cart(self, session, cart_id, user):
        cart = self.get_cart_with_products(session, cart_id)

        if cart is None:
            raise NotFoundError("Cart not found")

        if cart.user_id != user["id"]:
            if user["role"] == ROLE_ADMIN:
                raise ForbiddenError("You can only modify your own carts")
            raise NotFoundError("Cart not found")

        if cart.status != CART_OPEN:
            raise ConflictError("This cart is already completed")

        return cart

    @staticmethod
    def _get_product(session, product_id):
        product = session.get(Product, product_id)

        if product is None:
            raise NotFoundError("Product not found")

        return product

    @staticmethod
    def _find_item(cart, product_id):
        for item in cart.items:
            if item.product_id == product_id:
                return item
        return None

    @staticmethod
    def _check_stock(product, quantity):
        if quantity > product.stock:
            raise ConflictError(
                f"Not enough stock for '{product.name}'. "
                f"Available: {product.stock}"
            )

    @staticmethod
    def _touch(cart):
        # Marks the cart as recently used (helps to find unfinished carts).
        cart.updated_at = utc_now()

    @staticmethod
    def serialize(cart):
        items = []
        total = Decimal("0")

        for item in cart.items:
            subtotal = item.product.price * item.quantity
            total += subtotal
            items.append({
                "product_id": item.product_id,
                "product_name": item.product.name,
                "unit_price": float(item.product.price),
                "quantity": item.quantity,
                "available_stock": item.product.stock,
                "subtotal": float(subtotal),
            })

        return {
            "id": cart.id,
            "user_id": cart.user_id,
            "status": cart.status,
            "items": items,
            "total": float(total),
            "created_at": cart.created_at.isoformat(),
            "updated_at": cart.updated_at.isoformat(),
            "completed_at": cart.completed_at.isoformat() if cart.completed_at else None,
        }


cart_manager = CartManager()
