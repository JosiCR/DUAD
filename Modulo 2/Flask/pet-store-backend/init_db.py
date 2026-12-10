"""Creates the database, its tables and the initial catalog.

Run it once before starting the server:  python init_db.py
It is safe to run it again: it only adds what is missing.
"""

from decimal import Decimal

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url

from config import Config
from database import SessionLocal, configure_database, create_tables
from models import ROLE_ADMIN, ROLE_CLIENT, Category, Product, Role
from seed_data import CATEGORIES, PRODUCTS


def create_database_if_missing(database_url):
    """Creates the empty PostgreSQL database (for example "pet_store").

    This is the only step that cannot be done with the ORM, because an
    ORM works *inside* a database. Tables and data are created with
    SQLAlchemy models below.
    """
    url = make_url(database_url)

    if not url.drivername.startswith("postgresql"):
        return

    database_name = url.database
    server_engine = create_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )

    with server_engine.connect() as connection:
        exists = connection.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": database_name},
        ).scalar()

        if not exists:
            quoted_name = server_engine.dialect.identifier_preparer.quote(database_name)
            connection.execute(text(f"CREATE DATABASE {quoted_name}"))
            print(f"Database '{database_name}' created.")

    server_engine.dispose()


def seed_initial_data():
    with SessionLocal() as session:
        for role_name in (ROLE_ADMIN, ROLE_CLIENT):
            if session.scalar(select(Role).where(Role.name == role_name)) is None:
                session.add(Role(name=role_name))

        categories = {
            category.name: category
            for category in session.scalars(select(Category)).all()
        }
        for category_name in CATEGORIES:
            if category_name not in categories:
                category = Category(name=category_name)
                session.add(category)
                categories[category_name] = category

        has_products = session.scalar(select(Product.id).limit(1)) is not None
        if not has_products:
            for product_data in PRODUCTS:
                session.add(Product(
                    name=product_data["name"],
                    description=product_data["description"],
                    price=Decimal(str(product_data["price"])),
                    stock=product_data["stock"],
                    image_url=product_data["image_url"],
                    category=categories[product_data["category"]],
                ))
            print(f"{len(PRODUCTS)} products added.")

        session.commit()


if __name__ == "__main__":
    create_database_if_missing(Config.DATABASE_URL)
    configure_database(Config.DATABASE_URL)
    create_tables()
    seed_initial_data()
    print("Database is ready! Now create an admin with: python create_admin.py")
