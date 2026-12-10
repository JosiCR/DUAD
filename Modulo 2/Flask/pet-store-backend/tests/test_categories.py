def test_list_categories_requires_login(client):
    assert client.get("/categories").status_code == 401


def test_client_can_list_categories(client, client_headers):
    response = client.get("/categories", headers=client_headers)

    assert response.status_code == 200
    names = [category["name"] for category in response.get_json()["categories"]]
    assert names[:2] == ["Alimentos", "Juguetes"]
    assert len(names) == 6


def test_get_category(client, client_headers):
    response = client.get("/categories/1", headers=client_headers)

    assert response.status_code == 200
    assert response.get_json() == {"id": 1, "name": "Alimentos"}


def test_get_missing_category_returns_404(client, client_headers):
    response = client.get("/categories/999", headers=client_headers)

    assert response.status_code == 404
    assert response.get_json()["error"] == "Category not found"


def test_admin_can_create_category(client, admin_headers):
    response = client.post("/categories", headers=admin_headers, json={"name": "Peces"})

    assert response.status_code == 201
    assert response.get_json()["name"] == "Peces"


def test_client_cannot_create_category(client, client_headers):
    response = client.post("/categories", headers=client_headers, json={"name": "Peces"})

    assert response.status_code == 403


def test_duplicate_category_name_returns_409(client, admin_headers):
    response = client.post(
        "/categories", headers=admin_headers, json={"name": "alimentos"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "A category with that name already exists"


def test_create_category_with_empty_name_returns_400(client, admin_headers):
    response = client.post("/categories", headers=admin_headers, json={"name": "  "})

    assert response.status_code == 400
    assert response.get_json()["error"] == "name must be a non-empty text"


def test_admin_can_rename_category(client, admin_headers):
    response = client.put(
        "/categories/1", headers=admin_headers, json={"name": "Comida"}
    )

    assert response.status_code == 200
    assert response.get_json()["name"] == "Comida"


def test_rename_missing_category_returns_404(client, admin_headers):
    response = client.put("/categories/999", headers=admin_headers, json={"name": "X"})

    assert response.status_code == 404


def test_category_with_products_cannot_be_deleted(client, admin_headers):
    response = client.delete("/categories/1", headers=admin_headers)

    assert response.status_code == 409
    assert response.get_json()["error"] == (
        "This category has products and cannot be deleted"
    )


def test_admin_can_delete_empty_category(client, admin_headers):
    category_id = client.post(
        "/categories", headers=admin_headers, json={"name": "Peces"}
    ).get_json()["id"]

    response = client.delete(f"/categories/{category_id}", headers=admin_headers)

    assert response.status_code == 200
    assert client.get(f"/categories/{category_id}", headers=admin_headers).status_code == 404
