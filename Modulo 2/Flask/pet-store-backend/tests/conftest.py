"""Shared test setup.

The tests run the real Flask app with:
- an in-memory SQLite database (created again for every test), and
- the real CacheManager wrapping an in-memory fake Redis client,
so no PostgreSQL or Redis server is needed to run them.
"""

import sys
from pathlib import Path

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

PROJECT_DIRECTORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIRECTORY))

from app import create_app  # noqa: E402
from cache_manager import CacheManager  # noqa: E402
from config import Config  # noqa: E402
from database import create_tables, drop_tables  # noqa: E402
from generate_keys import generate_key_pair  # noqa: E402
from init_db import seed_initial_data  # noqa: E402
from managers.user_manager import user_manager  # noqa: E402
from models import ROLE_ADMIN  # noqa: E402

PRIVATE_KEY, PUBLIC_KEY = generate_key_pair()

VALID_CARD_PAYMENT = {
    "method": "card",
    "card_holder": "Ana Mora",
    "card_number": "4111 1111 1111 1111",
    "expiration": "12/99",
    "cvv": "123",
}

VALID_SINPE_PAYMENT = {
    "method": "sinpe",
    "sinpe_phone": "88887777",
    "sinpe_reference": "SINPE-123456",
}

VALID_BILLING_ADDRESS = {
    "full_name": "Ana Mora",
    "email": "ana@example.com",
    "phone": "8888-7777",
    "address_line": "200 m norte de la iglesia",
    "city": "Heredia",
    "province": "Heredia",
    "postal_code": "40101",
    "country": "Costa Rica",
}


class TestConfig(Config):
    TESTING = True
    DATABASE_URL = "sqlite://"
    JWT_PRIVATE_KEY = PRIVATE_KEY
    JWT_PUBLIC_KEY = PUBLIC_KEY


class FakeRedisClient:
    """Implements the 3 Redis commands the CacheManager uses, in memory."""

    def __init__(self):
        self.values = {}
        self.ttls = {}

    def get(self, key):
        return self.values.get(key)

    def set(self, key, value, ex=None):
        self.values[key] = value
        self.ttls[key] = ex
        return True

    def delete(self, *keys):
        deleted = 0
        for key in keys:
            if key in self.values:
                del self.values[key]
                self.ttls.pop(key, None)
                deleted += 1
        return deleted


class BrokenRedisClient:
    """Simulates a Redis server that is down."""

    def get(self, key):
        raise RedisConnectionError("Redis is down")

    def set(self, key, value, ex=None):
        raise RedisConnectionError("Redis is down")

    def delete(self, *keys):
        raise RedisConnectionError("Redis is down")


@pytest.fixture
def redis_client():
    return FakeRedisClient()


@pytest.fixture
def app(redis_client):
    app = create_app(TestConfig, cache=CacheManager(redis_client))

    drop_tables()
    create_tables()
    seed_initial_data()

    yield app

    drop_tables()


@pytest.fixture
def client(app):
    return app.test_client()


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, name, email, password="password123"):
    response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()


@pytest.fixture
def admin_headers(client):
    user_manager.create("Admin", "admin@petstore.com", "adminpass123", ROLE_ADMIN)
    response = client.post(
        "/auth/login",
        json={"email": "admin@petstore.com", "password": "adminpass123"},
    )
    return auth_header(response.get_json()["access_token"])


@pytest.fixture
def client_session(client):
    """Registers a client and returns its user data and headers."""
    data = register(client, "Ana Mora", "ana@example.com")
    return {"user": data["user"], "headers": auth_header(data["access_token"])}


@pytest.fixture
def client_headers(client_session):
    return client_session["headers"]


@pytest.fixture
def other_client_headers(client):
    data = register(client, "Luis Vega", "luis@example.com")
    return auth_header(data["access_token"])


def create_cart_with_items(client, headers, items):
    """items: list of (product_id, quantity). Returns the cart id."""
    cart_id = client.post("/carts", headers=headers).get_json()["id"]

    for product_id, quantity in items:
        response = client.post(
            f"/carts/{cart_id}/items",
            headers=headers,
            json={"product_id": product_id, "quantity": quantity},
        )
        assert response.status_code == 200, response.get_json()

    return cart_id


def checkout(client, headers, cart_id, payment=None, billing_address=None):
    return client.post(
        f"/carts/{cart_id}/checkout",
        headers=headers,
        json={
            "billing_address": billing_address or VALID_BILLING_ADDRESS,
            "payment": payment or VALID_CARD_PAYMENT,
        },
    )


def buy(client, headers, items):
    """Creates a cart, checks it out and returns the invoice."""
    cart_id = create_cart_with_items(client, headers, items)
    response = checkout(client, headers, cart_id)
    assert response.status_code == 201, response.get_json()
    return response.get_json()


def get_stock(client, headers, product_id):
    return client.get(f"/products/{product_id}", headers=headers).get_json()["stock"]
