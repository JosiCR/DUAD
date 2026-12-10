from conftest import buy

NEW_PRODUCT = {
    "name": "Hueso de Nylon",
    "description": "Juguete resistente para perros.",
    "price": 3500,
    "stock": 12,
    "image_url": "../assets/images/bone.png",
    "category_id": 2,
}


class TestReadProducts:
    def test_list_products_requires_login(self, client):
        response = client.get("/products")

        assert response.status_code == 401

    def test_client_can_list_products(self, client, client_headers):
        response = client.get("/products", headers=client_headers)
        products = response.get_json()["products"]

        assert response.status_code == 200
        assert len(products) == 10
        assert products[0]["name"] == "Alimento Premium para Perro"
        assert products[0]["category"] == {"id": 1, "name": "Alimentos"}

    def test_filter_products_by_category(self, client, client_headers):
        response = client.get("/products?category_id=5", headers=client_headers)
        names = [product["name"] for product in response.get_json()["products"]]

        assert names == ["Jaula para Aves", "Acuario de Vidrio 40L"]

    def test_search_products_by_name(self, client, client_headers):
        response = client.get("/products?search=GATO", headers=client_headers)
        names = [product["name"] for product in response.get_json()["products"]]

        assert names == ["Alimento Premium para Gato", "Rascador para Gato"]

    def test_invalid_category_filter_returns_400(self, client, client_headers):
        response = client.get("/products?category_id=abc", headers=client_headers)

        assert response.status_code == 400
        assert response.get_json()["error"] == "category_id must be a positive integer"

    def test_get_product(self, client, client_headers):
        response = client.get("/products/3", headers=client_headers)

        assert response.status_code == 200
        assert response.get_json()["name"] == "Pelota de Goma para Perro"
        assert response.get_json()["price"] == 5500

    def test_get_missing_product_returns_404(self, client, client_headers):
        response = client.get("/products/999", headers=client_headers)

        assert response.status_code == 404
        assert response.get_json()["error"] == "Product not found"


class TestCreateProduct:
    def test_admin_can_create_product(self, client, admin_headers):
        response = client.post("/products", headers=admin_headers, json=NEW_PRODUCT)
        product = response.get_json()

        assert response.status_code == 201
        assert product["id"] == 11
        assert product["category"]["name"] == "Juguetes"
        assert product["stock"] == 12

    def test_client_cannot_create_product(self, client, client_headers):
        response = client.post("/products", headers=client_headers, json=NEW_PRODUCT)

        assert response.status_code == 403

    def test_create_product_missing_fields_returns_400(self, client, admin_headers):
        response = client.post("/products", headers=admin_headers, json={"name": "X"})

        assert response.status_code == 400
        assert response.get_json()["error"] == (
            "Missing required fields: price, stock, category_id"
        )

    def test_create_product_with_negative_price_returns_400(self, client, admin_headers):
        response = client.post(
            "/products", headers=admin_headers, json={**NEW_PRODUCT, "price": -10}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "price must be a positive number"

    def test_create_product_with_too_many_decimals_returns_400(self, client, admin_headers):
        response = client.post(
            "/products", headers=admin_headers, json={**NEW_PRODUCT, "price": 10.555}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "price can have at most 2 decimals"

    def test_create_product_with_boolean_stock_returns_400(self, client, admin_headers):
        response = client.post(
            "/products", headers=admin_headers, json={**NEW_PRODUCT, "stock": True}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "stock must be an integer of 0 or more"

    def test_create_product_with_missing_category_returns_400(self, client, admin_headers):
        response = client.post(
            "/products", headers=admin_headers, json={**NEW_PRODUCT, "category_id": 999}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "category_id does not exist"

    def test_create_product_with_unknown_field_returns_400(self, client, admin_headers):
        response = client.post(
            "/products", headers=admin_headers, json={**NEW_PRODUCT, "color": "red"}
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Unknown fields: color"


class TestUpdateAndDeleteProduct:
    def test_admin_can_update_some_fields(self, client, admin_headers):
        response = client.put(
            "/products/1", headers=admin_headers, json={"price": 19900.5, "stock": 3}
        )
        product = response.get_json()

        assert response.status_code == 200
        assert product["price"] == 19900.5
        assert product["stock"] == 3
        assert product["name"] == "Alimento Premium para Perro"  # unchanged

    def test_update_with_empty_body_returns_400(self, client, admin_headers):
        response = client.put("/products/1", headers=admin_headers, json={})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Send at least one field to update"

    def test_update_missing_product_returns_404(self, client, admin_headers):
        response = client.put("/products/999", headers=admin_headers, json={"stock": 1})

        assert response.status_code == 404

    def test_client_cannot_update_product(self, client, client_headers):
        response = client.put("/products/1", headers=client_headers, json={"stock": 1})

        assert response.status_code == 403

    def test_admin_can_delete_product(self, client, admin_headers):
        response = client.delete("/products/1", headers=admin_headers)

        assert response.status_code == 200
        assert client.get("/products/1", headers=admin_headers).status_code == 404

    def test_delete_missing_product_returns_404(self, client, admin_headers):
        response = client.delete("/products/999", headers=admin_headers)

        assert response.status_code == 404

    def test_client_cannot_delete_product(self, client, client_headers):
        assert client.delete("/products/1", headers=client_headers).status_code == 403

    def test_deleting_sold_product_keeps_invoice_history(
        self, client, admin_headers, client_headers
    ):
        invoice = buy(client, client_headers, [(1, 2)])

        client.delete("/products/1", headers=admin_headers)
        response = client.get(
            f"/invoices/{invoice['invoice_number']}", headers=client_headers
        )
        item = response.get_json()["items"][0]

        assert response.status_code == 200
        assert item["product_id"] is None
        assert item["product_name"] == "Alimento Premium para Perro"
        assert item["unit_price"] == 24900
