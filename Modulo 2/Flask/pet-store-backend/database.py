from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


# The engine is bound in configure_database(), so the same code can
# use PostgreSQL in the server and an in-memory SQLite in the tests.
SessionLocal = sessionmaker(expire_on_commit=False)

engine = None


def configure_database(database_url):
    global engine

    if database_url.startswith("sqlite"):
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    else:
        engine = create_engine(database_url, pool_pre_ping=True)

    SessionLocal.configure(bind=engine)
    return engine


def create_tables():
    # Imported here so every model is registered before creating tables.
    import models  # noqa: F401

    Base.metadata.create_all(engine)


def drop_tables():
    import models  # noqa: F401

    Base.metadata.drop_all(engine)
