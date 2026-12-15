from sqlalchemy import event

import database
from conftest import buy, create_cart_with_items


def count_queries(action):
    """Runs action() and returns how many SQL queries it sent to the DB."""
    queries = []

    def before_cursor_execute(*args):
        queries.append(args[2])  # the SQL statement

    event.listen(database.engine, "before_cursor_execute", before_cursor_execute)
    try:
        action()
    finally:
        event.remove(database.engine, "before_cursor_execute", before_cursor_execute)

    return len(queries)


def test_client_can_create_empty_cart(client, client_session):
    response = client.post("/carts", headers=client_session["headers"])
    cart = response.get_json()

    assert response.status_code == 201
    assert cart["status"] == "open"
    assert cart["items"] == []
    assert cart["total"] == 0
    assert cart["user_id"] == client_session["user"]["id"]


def test_create_cart_requires_login(client):
    assert client.post("/carts").status_code == 401


def test_add_item_calculates_subtotal_and_total(client, client_headers):
    cart_id = client.post("/carts", headers=client_headers).get_json()["id"]

    client.post(f"/carts/{cart_id}/items", headers=client_headers,
                json={"product_id": 3, "quantity": 2})
    response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                           json={"product_id": 6})  # quantity defaults to 1
    cart = response.get_json()

    assert response.status_code == 200
    assert [item["product_id"] for item in cart["items"]] == [3, 6]
    assert cart["items"][0]["subtotal"] == 11000  # 2 x 5500
    assert cart["total"] == 11000 + 9900


def test_adding_same_product_again_adds_to_quantity(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(3, 2), (3, 3)])

    cart = client.get(f"/carts/{cart_id}", headers=client_headers).get_json()

    assert len(cart["items"]) == 1
    assert cart["items"][0]["quantity"] == 5


def test_cart_queries_do_not_grow_with_number_of_products(client, client_headers):
    small_cart = create_cart_with_items(client, client_headers, [(1, 1)])
    big_cart = create_cart_with_items(
        client, client_headers, [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1)]
    )

    small_queries = count_queries(
        lambda: client.get(f"/carts/{small_cart}", headers=client_headers)
    )
    big_queries = count_queries(
        lambda: client.get(f"/carts/{big_cart}", headers=client_headers)
    )

    # Products are loaded with selectinload, not one query per product.
    assert big_queries == small_queries


def test_cart_item_changes_do_not_grow_with_number_of_products(client, client_headers):
    small_cart = create_cart_with_items(client, client_headers, [(1, 1)])
    big_cart = create_cart_with_items(
        client, client_headers, [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1)]
    )

    small_queries = count_queries(lambda: client.put(
        f"/carts/{small_cart}/items/1", headers=client_headers, json={"quantity": 2}
    ))
    big_queries = count_queries(lambda: client.put(
        f"/carts/{big_cart}/items/1", headers=client_headers, json={"quantity": 2}
    ))

    assert big_queries == small_queries


def test_add_more_than_stock_returns_409(client, client_headers):
    cart_id = client.post("/carts", headers=client_headers).get_json()["id"]

    response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                           json={"product_id": 8, "quantity": 6})  # stock is 5

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "Not enough stock for 'Acuario de Vidrio 40L'. Available: 5"
    )


def test_add_missing_product_returns_404(client, client_headers):
    cart_id = client.post("/carts", headers=client_headers).get_json()["id"]

    response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                           json={"product_id": 999})

    assert response.status_code == 404
    assert response.get_json()["error"] == "Product not found"


def test_add_item_with_invalid_quantity_returns_400(client, client_headers):
    cart_id = client.post("/carts", headers=client_headers).get_json()["id"]

    response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                           json={"product_id": 1, "quantity": 0})

    assert response.status_code == 400
    assert response.get_json()["error"] == "quantity must be a positive integer"


def test_add_item_to_missing_cart_returns_404(client, client_headers):
    response = client.post("/carts/999/items", headers=client_headers,
                           json={"product_id": 1})

    assert response.status_code == 404
    assert response.get_json()["error"] == "Cart not found"


def test_update_item_quantity(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

    response = client.put(f"/carts/{cart_id}/items/1", headers=client_headers,
                          json={"quantity": 4})

    assert response.status_code == 200
    assert response.get_json()["items"][0]["quantity"] == 4


def test_update_item_above_stock_returns_409(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(8, 1)])

    response = client.put(f"/carts/{cart_id}/items/8", headers=client_headers,
                          json={"quantity": 50})

    assert response.status_code == 409


def test_update_product_not_in_cart_returns_404(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

    response = client.put(f"/carts/{cart_id}/items/2", headers=client_headers,
                          json={"quantity": 1})

    assert response.status_code == 404
    assert response.get_json()["error"] == "That product is not in the cart"


def test_remove_item(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1), (2, 1)])

    response = client.delete(f"/carts/{cart_id}/items/1", headers=client_headers)

    assert response.status_code == 200
    assert [item["product_id"] for item in response.get_json()["items"]] == [2]


def test_remove_product_not_in_cart_returns_404(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

    response = client.delete(f"/carts/{cart_id}/items/5", headers=client_headers)

    assert response.status_code == 404


def test_client_can_return_to_previous_open_carts(client, client_headers):
    first_cart = create_cart_with_items(client, client_headers, [(1, 1)])
    second_cart = create_cart_with_items(client, client_headers, [(2, 1)])
    buy(client, client_headers, [(3, 1)])  # a third, completed cart

    response = client.get("/carts?status=open", headers=client_headers)
    open_ids = {cart["id"] for cart in response.get_json()["carts"]}

    assert response.status_code == 200
    assert open_ids == {first_cart, second_cart}

    # The first cart can still be used.
    response = client.post(f"/carts/{first_cart}/items", headers=client_headers,
                           json={"product_id": 4})
    assert response.status_code == 200


def test_list_carts_with_invalid_status_returns_400(client, client_headers):
    response = client.get("/carts?status=lost", headers=client_headers)

    assert response.status_code == 400
    assert response.get_json()["error"] == "status must be one of: open, completed"


def test_client_only_sees_own_carts(client, client_headers, other_client_headers):
    create_cart_with_items(client, other_client_headers, [(1, 1)])

    response = client.get("/carts", headers=client_headers)

    assert response.get_json()["carts"] == []


def test_client_cannot_see_other_clients_cart(client, client_headers, other_client_headers):
    cart_id = create_cart_with_items(client, other_client_headers, [(1, 1)])

    response = client.get(f"/carts/{cart_id}", headers=client_headers)

    assert response.status_code == 404


def test_client_cannot_modify_other_clients_cart(client, client_headers, other_client_headers):
    cart_id = create_cart_with_items(client, other_client_headers, [(1, 1)])

    response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                           json={"product_id": 2})

    assert response.status_code == 404


def test_admin_can_see_but_not_modify_client_carts(client, admin_headers, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

    assert client.get(f"/carts/{cart_id}", headers=admin_headers).status_code == 200
    assert len(client.get("/carts?all=true", headers=admin_headers).get_json()["carts"]) == 1

    response = client.post(f"/carts/{cart_id}/items", headers=admin_headers,
                           json={"product_id": 2})

    assert response.status_code == 403
    assert response.get_json()["error"] == "You can only modify your own carts"


def test_delete_open_cart(client, client_headers):
    cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

    response = client.delete(f"/carts/{cart_id}", headers=client_headers)

    assert response.status_code == 200
    assert client.get(f"/carts/{cart_id}", headers=client_headers).status_code == 404


def test_completed_cart_cannot_be_modified_or_deleted(client, client_headers):
    invoice = buy(client, client_headers, [(1, 1)])
    cart_id = invoice["cart_id"]

    add_response = client.post(f"/carts/{cart_id}/items", headers=client_headers,
                               json={"product_id": 2})
    delete_response = client.delete(f"/carts/{cart_id}", headers=client_headers)

    assert add_response.status_code == 409
    assert add_response.get_json()["error"] == "This cart is already completed"
    assert delete_response.status_code == 409
