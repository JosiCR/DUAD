from sqlalchemy import select
from sqlalchemy.orm import selectinload

from cache_manager import (
    ALL_INVOICES_KEY,
    PRODUCT_LIST_KEY,
    PRODUCT_TTL,
    get_cache,
    invoice_key,
    product_key,
    user_invoices_key,
)
from database import SessionLocal
from errors import BadRequestError, NotFoundError
from models import Category, Invoice, InvoiceItem, Product


class ProductManager:
    def get_all(self, category_id=None, search=None):
        # The full list is cached once and filtered in memory, so every
        # filter combination is served from the same cache entry.
        products = self._get_all_cached()

        if category_id is not None:
            products = [p for p in products if p["category"]["id"] == category_id]

        if search:
            search = search.lower()
            products = [p for p in products if search in p["name"].lower()]

        return products

    def get_by_id(self, product_id):
        cache = get_cache()
        cached_product = cache.get_data(product_key(product_id))

        if cached_product is not None:
            return cached_product

        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                raise NotFoundError("Product not found")

            result = self.serialize(product)

        cache.store_data(product_key(product_id), result, PRODUCT_TTL)
        return result

    def create(self, data):
        with SessionLocal() as session:
            self._ensure_category_exists(session, data["category_id"])

            product = Product(**data)
            session.add(product)
            session.commit()
            session.refresh(product)

            result = self.serialize(product)

        get_cache().delete_data(PRODUCT_LIST_KEY)
        return result

    def update(self, product_id, data):
        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                raise NotFoundError("Product not found")

            if "category_id" in data:
                self._ensure_category_exists(session, data["category_id"])

            for field, value in data.items():
                setattr(product, field, value)

            session.commit()
            session.refresh(product)
            result = self.serialize(product)

        self.invalidate([product_id])
        return result

    def delete(self, product_id):
        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                raise NotFoundError("Product not found")

            # Invoices that sold this product show product_id, so their
            # cached copies must be removed as well.
            affected_invoices = session.execute(
                select(Invoice.invoice_number, Invoice.user_id)
                .join(InvoiceItem, InvoiceItem.invoice_id == Invoice.id)
                .where(InvoiceItem.product_id == product_id)
                .distinct()
            ).all()

            # Open carts lose this item (cascade) and invoices keep their
            # snapshot (product_id becomes NULL), so the delete is safe.
            session.delete(product)
            session.commit()

        self.invalidate([product_id])

        if affected_invoices:
            get_cache().delete_data(
                ALL_INVOICES_KEY,
                *[invoice_key(number) for number, _ in affected_invoices],
                *{user_invoices_key(user_id) for _, user_id in affected_invoices},
            )

    def invalidate(self, product_ids):
        """Removes only the given products and the list that contains them."""
        get_cache().delete_data(
            PRODUCT_LIST_KEY,
            *[product_key(product_id) for product_id in product_ids],
        )

    def _get_all_cached(self):
        cache = get_cache()
        cached_products = cache.get_data(PRODUCT_LIST_KEY)

        if cached_products is not None:
            return cached_products

        with SessionLocal() as session:
            statement = (
                select(Product)
                .options(selectinload(Product.category))
                .order_by(Product.id)
            )
            products = session.scalars(statement).all()
            result = [self.serialize(product) for product in products]

        cache.store_data(PRODUCT_LIST_KEY, result, PRODUCT_TTL)
        return result

    @staticmethod
    def _ensure_category_exists(session, category_id):
        if session.get(Category, category_id) is None:
            raise BadRequestError("category_id does not exist")

    @staticmethod
    def serialize(product):
        return {
            "id": product.id,
            "name": product.name,
            "description": product.description,
            "price": float(product.price),
            "stock": product.stock,
            "image_url": product.image_url,
            "category": {
                "id": product.category.id,
                "name": product.category.name,
            },
            "created_at": product.created_at.isoformat(),
            "updated_at": product.updated_at.isoformat(),
        }


product_manager = ProductManager()
