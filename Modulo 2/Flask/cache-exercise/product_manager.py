
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from cache_manager import cache_manager
from config import PRODUCT_CACHE_TTL
from database import SessionLocal
from models import Product

# Cache keys:
#   product:<id>   -> one fruit (GET /products/<id>)
#   products:all   -> the full list (GET /products)
PRODUCT_LIST_KEY = "products:all"


def product_key(product_id):
    return f"product:{product_id}"


class ProductInUseError(Exception):
    """Raised when a product cannot be deleted because invoices use it."""


class ProductManager:
    def create(self, name, price, entry_date, quantity):
        product = Product(
            name=name,
            price=Decimal(str(price)),
            entry_date=date.fromisoformat(entry_date),
            quantity=quantity,
        )

        with SessionLocal() as session:
            session.add(product)
            session.commit()
            session.refresh(product)

            # A new fruit has no cache of its own yet, but the
            # cached list no longer includes it.
            cache_manager.delete_data(PRODUCT_LIST_KEY)

            return self._serialize(product)

    def get_all(self):
        cached_products = cache_manager.get_data(PRODUCT_LIST_KEY)

        if cached_products is not None:
            return cached_products

        with SessionLocal() as session:
            products = session.scalars(
                select(Product).order_by(Product.id)
            ).all()
            result = [self._serialize(product) for product in products]

        cache_manager.store_data(PRODUCT_LIST_KEY, result, PRODUCT_CACHE_TTL)
        return result

    def get_by_id(self, product_id):
        cached_product = cache_manager.get_data(product_key(product_id))

        if cached_product is not None:
            return cached_product

        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                return None

            result = self._serialize(product)

        cache_manager.store_data(
            product_key(product_id), result, PRODUCT_CACHE_TTL
        )
        return result

    def update(self, product_id, data):
        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                return None

            if "name" in data:
                product.name = data["name"]

            if "price" in data:
                product.price = Decimal(str(data["price"]))

            if "entry_date" in data:
                product.entry_date = date.fromisoformat(
                    data["entry_date"]
                )

            if "quantity" in data:
                product.quantity = data["quantity"]

            session.commit()
            session.refresh(product)

            self.invalidate_product_cache(product_id)

            return self._serialize(product)

    def delete(self, product_id):
        with SessionLocal() as session:
            product = session.get(Product, product_id)

            if product is None:
                return False

            try:
                session.delete(product)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise ProductInUseError

            self.invalidate_product_cache(product_id)

            return True

    def invalidate_product_cache(self, product_id):
        # Only this fruit's key is removed (other fruits stay cached).
        # The list is removed too because it contains this fruit.
        cache_manager.delete_data(product_key(product_id), PRODUCT_LIST_KEY)

    @staticmethod
    def _serialize(product):
        return {
            "id": product.id,
            "name": product.name,
            "price": str(product.price),
            "entry_date": product.entry_date.isoformat(),
            "quantity": product.quantity,
        }


product_manager = ProductManager()
