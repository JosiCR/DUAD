import pytest

from app import create_app
from cache_manager import (
    ALL_INVOICES_KEY,
    CATEGORY_TTL,
    INVOICE_TTL,
    PRODUCT_LIST_KEY,
    PRODUCT_TTL,
    CacheManager,
    user_invoices_key,
)
from conftest import BrokenRedisClient, TestConfig, buy
from database import create_tables, drop_tables
from init_db import seed_initial_data


def test_product_is_cached_with_ttl(client, client_headers, redis_client):
    client.get("/products/1", headers=client_headers)

    assert "product:1" in redis_client.values
    assert redis_client.ttls["product:1"] == PRODUCT_TTL


def test_second_read_comes_from_cache(client, client_headers, redis_client):
    client.get("/products/1", headers=client_headers)
    # Change the cached copy: if the API returns it, the DB was not used.
    redis_client.values["product:1"] = redis_client.values["product:1"].replace(
        "Alimento Premium para Perro", "Cached Name"
    )

    response = client.get("/products/1", headers=client_headers)

    assert response.get_json()["name"] == "Cached Name"


def test_product_list_and_filters_share_one_cache_entry(client, client_headers, redis_client):
    client.get("/products?category_id=1", headers=client_headers)
    client.get("/products?search=perro", headers=client_headers)

    product_keys = [key for key in redis_client.values if key.startswith("products")]
    assert product_keys == [PRODUCT_LIST_KEY]


def test_update_invalidates_only_that_product(client, admin_headers, redis_client):
    client.get("/products", headers=admin_headers)
    client.get("/products/1", headers=admin_headers)
    client.get("/products/2", headers=admin_headers)

    client.put("/products/1", headers=admin_headers, json={"stock": 7})

    assert "product:1" not in redis_client.values
    assert PRODUCT_LIST_KEY not in redis_client.values
    assert "product:2" in redis_client.values  # other products stay cached
    assert client.get("/products/1", headers=admin_headers).get_json()["stock"] == 7


def test_create_product_invalidates_list(client, admin_headers, redis_client):
    client.get("/products", headers=admin_headers)

    client.post("/products", headers=admin_headers,
                json={"name": "Nuevo", "price": 100, "stock": 1, "category_id": 1})

    assert PRODUCT_LIST_KEY not in redis_client.values
    assert len(client.get("/products", headers=admin_headers).get_json()["products"]) == 11


def test_delete_product_invalidates_its_cache(client, admin_headers, redis_client):
    client.get("/products/1", headers=admin_headers)

    client.delete("/products/1", headers=admin_headers)

    assert "product:1" not in redis_client.values
    assert client.get("/products/1", headers=admin_headers).status_code == 404


def test_checkout_invalidates_sold_products(client, client_headers, redis_client):
    client.get("/products/1", headers=client_headers)
    client.get("/products/2", headers=client_headers)

    buy(client, client_headers, [(1, 2)])

    assert "product:1" not in redis_client.values
    assert "product:2" in redis_client.values
    assert client.get("/products/1", headers=client_headers).get_json()["stock"] == 28


def test_new_invoice_invalidates_invoice_lists(client, admin_headers, client_session,
                                               redis_client):
    headers = client_session["headers"]
    user_id = client_session["user"]["id"]
    client.get("/invoices", headers=headers)
    client.get("/invoices", headers=admin_headers)
    assert redis_client.ttls[user_invoices_key(user_id)] == INVOICE_TTL

    buy(client, headers, [(1, 1)])

    assert user_invoices_key(user_id) not in redis_client.values
    assert ALL_INVOICES_KEY not in redis_client.values
    assert len(client.get("/invoices", headers=headers).get_json()["invoices"]) == 1


def test_return_invalidates_invoice_and_products(client, admin_headers, client_headers,
                                                 redis_client):
    invoice = buy(client, client_headers, [(1, 2)])
    client.get("/invoices/INV-000001", headers=client_headers)
    client.get("/products/1", headers=client_headers)

    client.post("/invoices/INV-000001/returns", headers=admin_headers,
                json={"items": [{"invoice_item_id": invoice["items"][0]["id"], "quantity": 1}],
                      "reason": "Dañado"})

    # The old copy was replaced by the updated invoice.
    assert '"status": "partially_returned"' in redis_client.values["invoice:INV-000001"]
    assert "product:1" not in redis_client.values
    assert client.get("/products/1", headers=client_headers).get_json()["stock"] == 29


def test_cached_invoice_still_checks_ownership(client, client_headers, other_client_headers):
    buy(client, client_headers, [(1, 1)])
    client.get("/invoices/INV-000001", headers=client_headers)  # now cached

    response = client.get("/invoices/INV-000001", headers=other_client_headers)

    assert response.status_code == 404


def test_category_rename_invalidates_products_of_that_category(
    client, admin_headers, redis_client
):
    client.get("/categories", headers=admin_headers)
    client.get("/products/1", headers=admin_headers)  # category 1
    client.get("/products/3", headers=admin_headers)  # category 2

    client.put("/categories/1", headers=admin_headers, json={"name": "Comida"})

    assert "product:1" not in redis_client.values
    assert "product:3" in redis_client.values
    assert redis_client.ttls.get("categories:all") is None
    product = client.get("/products/1", headers=admin_headers).get_json()
    assert product["category"]["name"] == "Comida"


def test_renaming_user_invalidates_their_cached_invoices(
    client, admin_headers, client_session, redis_client
):
    buy(client, client_session["headers"], [(1, 1)])
    client.get("/invoices/INV-000001", headers=admin_headers)

    client.put(f"/users/{client_session['user']['id']}", headers=admin_headers,
               json={"name": "Ana María Mora"})

    assert "invoice:INV-000001" not in redis_client.values
    invoice = client.get("/invoices/INV-000001", headers=admin_headers).get_json()
    assert invoice["user"]["name"] == "Ana María Mora"


def test_categories_use_longer_ttl(client, client_headers, redis_client):
    client.get("/categories", headers=client_headers)

    assert redis_client.ttls["categories:all"] == CATEGORY_TTL


def test_corrupted_cache_value_is_ignored(client, client_headers, redis_client):
    redis_client.values["product:1"] = "{not valid json"

    response = client.get("/products/1", headers=client_headers)

    assert response.status_code == 200
    assert response.get_json()["name"] == "Alimento Premium para Perro"


@pytest.fixture
def app_without_redis():
    app = create_app(TestConfig, cache=CacheManager(BrokenRedisClient()))
    drop_tables()
    create_tables()
    seed_initial_data()
    yield app
    drop_tables()


def test_api_keeps_working_when_redis_is_down(app_without_redis):
    client = app_without_redis.test_client()
    data = client.post("/auth/register", json={
        "name": "Ana", "email": "ana@example.com", "password": "password123",
    }).get_json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    products = client.get("/products", headers=headers)
    invoice = buy(client, headers, [(1, 1)])

    assert products.status_code == 200
    assert invoice["invoice_number"] == "INV-000001"
