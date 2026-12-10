from sqlalchemy import func, select

from cache_manager import (
    CATEGORY_LIST_KEY,
    CATEGORY_TTL,
    PRODUCT_LIST_KEY,
    category_key,
    get_cache,
    product_key,
)
from database import SessionLocal
from errors import ConflictError, NotFoundError
from models import Category, Product


class CategoryManager:
    def get_all(self):
        cache = get_cache()
        cached_categories = cache.get_data(CATEGORY_LIST_KEY)

        if cached_categories is not None:
            return cached_categories

        with SessionLocal() as session:
            categories = session.scalars(select(Category).order_by(Category.id)).all()
            result = [self.serialize(category) for category in categories]

        cache.store_data(CATEGORY_LIST_KEY, result, CATEGORY_TTL)
        return result

    def get_by_id(self, category_id):
        cache = get_cache()
        cached_category = cache.get_data(category_key(category_id))

        if cached_category is not None:
            return cached_category

        with SessionLocal() as session:
            category = session.get(Category, category_id)

            if category is None:
                raise NotFoundError("Category not found")

            result = self.serialize(category)

        cache.store_data(category_key(category_id), result, CATEGORY_TTL)
        return result

    def create(self, name):
        with SessionLocal() as session:
            if self._name_exists(session, name):
                raise ConflictError("A category with that name already exists")

            category = Category(name=name)
            session.add(category)
            session.commit()

            get_cache().delete_data(CATEGORY_LIST_KEY)
            return self.serialize(category)

    def update(self, category_id, name):
        with SessionLocal() as session:
            category = session.get(Category, category_id)

            if category is None:
                raise NotFoundError("Category not found")

            if name != category.name and self._name_exists(session, name):
                raise ConflictError("A category with that name already exists")

            category.name = name
            product_ids = session.scalars(
                select(Product.id).where(Product.category_id == category_id)
            ).all()
            session.commit()

            # Products show their category name, so their cache is outdated too.
            get_cache().delete_data(
                category_key(category_id),
                CATEGORY_LIST_KEY,
                PRODUCT_LIST_KEY,
                *[product_key(product_id) for product_id in product_ids],
            )
            return self.serialize(category)

    def delete(self, category_id):
        with SessionLocal() as session:
            category = session.get(Category, category_id)

            if category is None:
                raise NotFoundError("Category not found")

            product_count = session.scalar(
                select(func.count(Product.id)).where(Product.category_id == category_id)
            )

            if product_count:
                raise ConflictError(
                    "This category has products and cannot be deleted"
                )

            session.delete(category)
            session.commit()

        get_cache().delete_data(category_key(category_id), CATEGORY_LIST_KEY)

    @staticmethod
    def _name_exists(session, name):
        statement = select(Category.id).where(func.lower(Category.name) == name.lower())
        return session.scalar(statement) is not None

    @staticmethod
    def serialize(category):
        return {"id": category.id, "name": category.name}


category_manager = CategoryManager()
