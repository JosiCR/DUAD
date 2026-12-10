from conftest import (
    VALID_BILLING_ADDRESS,
    VALID_CARD_PAYMENT,
    VALID_SINPE_PAYMENT,
    buy,
    checkout,
    create_cart_with_items,
    get_stock,
)


class TestCheckout:
    def test_checkout_with_card_creates_invoice(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 2), (3, 1)])

        response = checkout(client, client_headers, cart_id)
        invoice = response.get_json()

        assert response.status_code == 201
        assert invoice["invoice_number"] == "INV-000001"
        assert invoice["status"] == "paid"
        assert invoice["total"] == 2 * 24900 + 5500
        assert [item["quantity"] for item in invoice["items"]] == [2, 1]
        assert invoice["billing_address"]["city"] == "Heredia"
        assert invoice["payment"]["amount"] == invoice["total"]

    def test_checkout_only_stores_last_four_card_digits(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        payment = checkout(client, client_headers, cart_id).get_json()["payment"]

        assert payment["card_last_four"] == "1111"
        assert "card_number" not in payment
        assert "cvv" not in payment

    def test_checkout_reduces_stock(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 2), (3, 5)])

        checkout(client, client_headers, cart_id)

        assert get_stock(client, client_headers, 1) == 28
        assert get_stock(client, client_headers, 3) == 45

    def test_checkout_completes_the_cart(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        checkout(client, client_headers, cart_id)
        cart = client.get(f"/carts/{cart_id}", headers=client_headers).get_json()

        assert cart["status"] == "completed"
        assert cart["completed_at"] is not None

    def test_checkout_with_sinpe(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(2, 1)])

        response = checkout(client, client_headers, cart_id, payment=VALID_SINPE_PAYMENT)

        assert response.status_code == 201
        assert response.get_json()["payment"]["method"] == "sinpe"
        assert response.get_json()["payment"]["sinpe_reference"] == "SINPE-123456"

    def test_checkout_empty_cart_returns_400(self, client, client_headers):
        cart_id = client.post("/carts", headers=client_headers).get_json()["id"]

        response = checkout(client, client_headers, cart_id)

        assert response.status_code == 400
        assert response.get_json()["error"] == "The cart is empty"

    def test_checkout_twice_returns_409(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])
        checkout(client, client_headers, cart_id)

        response = checkout(client, client_headers, cart_id)

        assert response.status_code == 409

    def test_checkout_fails_if_stock_changed_and_changes_nothing(
        self, client, client_headers, admin_headers
    ):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1), (8, 3)])
        # Someone else bought aquariums: only 2 are left now.
        client.put("/products/8", headers=admin_headers, json={"stock": 2})

        response = checkout(client, client_headers, cart_id)

        assert response.status_code == 409
        assert response.get_json()["error"] == (
            "Not enough stock for 'Acuario de Vidrio 40L'. Available: 2"
        )
        assert get_stock(client, client_headers, 1) == 30  # not reduced
        assert client.get("/invoices", headers=client_headers).get_json()["invoices"] == []

    def test_checkout_other_clients_cart_returns_404(
        self, client, client_headers, other_client_headers
    ):
        cart_id = create_cart_with_items(client, other_client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id)

        assert response.status_code == 404

    def test_checkout_without_billing_address_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = client.post(f"/carts/{cart_id}/checkout", headers=client_headers,
                               json={"payment": VALID_CARD_PAYMENT})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Missing required fields: billing_address"

    def test_checkout_with_incomplete_address_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])
        address = {**VALID_BILLING_ADDRESS}
        del address["city"]

        response = checkout(client, client_headers, cart_id, billing_address=address)

        assert response.status_code == 400
        assert response.get_json()["error"] == "Missing required fields: city"

    def test_checkout_with_invalid_billing_email_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id,
                            billing_address={**VALID_BILLING_ADDRESS, "email": "nope"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "billing_address.email must be a valid email"

    def test_checkout_with_invalid_card_number_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id,
                            payment={**VALID_CARD_PAYMENT, "card_number": "4111111111111112"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "payment.card_number is not a valid card number"

    def test_checkout_with_expired_card_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id,
                            payment={**VALID_CARD_PAYMENT, "expiration": "01/20"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "The card is expired"

    def test_checkout_with_invalid_cvv_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id,
                            payment={**VALID_CARD_PAYMENT, "cvv": "12"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "payment.cvv must have 3 or 4 digits"

    def test_checkout_with_unknown_payment_method_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id, payment={"method": "cash"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "payment.method must be 'card' or 'sinpe'"

    def test_checkout_with_invalid_sinpe_phone_returns_400(self, client, client_headers):
        cart_id = create_cart_with_items(client, client_headers, [(1, 1)])

        response = checkout(client, client_headers, cart_id,
                            payment={**VALID_SINPE_PAYMENT, "sinpe_phone": "123"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "payment.sinpe_phone must have 8 digits"


class TestInvoices:
    def test_client_lists_only_own_invoices(self, client, client_headers, other_client_headers):
        buy(client, client_headers, [(1, 1)])
        buy(client, other_client_headers, [(2, 1)])

        invoices = client.get("/invoices", headers=client_headers).get_json()["invoices"]

        assert [invoice["invoice_number"] for invoice in invoices] == ["INV-000001"]

    def test_admin_lists_all_invoices(self, client, admin_headers, client_headers,
                                      other_client_headers):
        buy(client, client_headers, [(1, 1)])
        buy(client, other_client_headers, [(2, 1)])

        invoices = client.get("/invoices", headers=admin_headers).get_json()["invoices"]

        assert {invoice["invoice_number"] for invoice in invoices} == {
            "INV-000001", "INV-000002",
        }

    def test_get_invoice_by_number(self, client, client_headers):
        buy(client, client_headers, [(5, 1)])

        response = client.get("/invoices/INV-000001", headers=client_headers)

        assert response.status_code == 200
        assert response.get_json()["items"][0]["product_name"] == "Cama Ortopédica para Perro"

    def test_client_cannot_see_other_clients_invoice(
        self, client, client_headers, other_client_headers
    ):
        buy(client, other_client_headers, [(1, 1)])

        response = client.get("/invoices/INV-000001", headers=client_headers)

        assert response.status_code == 404

    def test_get_missing_invoice_returns_404(self, client, client_headers):
        response = client.get("/invoices/INV-999999", headers=client_headers)

        assert response.status_code == 404
        assert response.get_json()["error"] == "Invoice not found"

    def test_admin_can_update_billing_address(self, client, admin_headers, client_headers):
        buy(client, client_headers, [(1, 1)])

        response = client.put("/invoices/INV-000001", headers=admin_headers,
                              json={"billing_address": {"city": "Alajuela"}})

        assert response.status_code == 200
        assert response.get_json()["billing_address"]["city"] == "Alajuela"
        assert response.get_json()["billing_address"]["province"] == "Heredia"

    def test_update_invoice_with_unknown_field_returns_400(self, client, admin_headers,
                                                           client_headers):
        buy(client, client_headers, [(1, 1)])

        response = client.put("/invoices/INV-000001", headers=admin_headers,
                              json={"total": 1})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Unknown fields: total"

    def test_client_cannot_update_invoice(self, client, client_headers):
        buy(client, client_headers, [(1, 1)])

        response = client.put("/invoices/INV-000001", headers=client_headers,
                              json={"billing_address": {"city": "Alajuela"}})

        assert response.status_code == 403

    def test_deleting_invoice_restores_stock(self, client, admin_headers, client_headers):
        buy(client, client_headers, [(1, 3)])
        assert get_stock(client, admin_headers, 1) == 27

        response = client.delete("/invoices/INV-000001", headers=admin_headers)

        assert response.status_code == 200
        assert get_stock(client, admin_headers, 1) == 30
        assert client.get("/invoices/INV-000001", headers=admin_headers).status_code == 404

    def test_client_cannot_delete_invoice(self, client, client_headers):
        buy(client, client_headers, [(1, 1)])

        assert client.delete("/invoices/INV-000001", headers=client_headers).status_code == 403


class TestReturns:
    def test_partial_return_restores_stock(self, client, admin_headers, client_headers):
        invoice = buy(client, client_headers, [(1, 3), (3, 2)])
        item_id = invoice["items"][0]["id"]

        response = client.post(
            "/invoices/INV-000001/returns",
            headers=admin_headers,
            json={"items": [{"invoice_item_id": item_id, "quantity": 2}],
                  "reason": "Bolsa dañada"},
        )
        updated = response.get_json()

        assert response.status_code == 201
        assert updated["status"] == "partially_returned"
        assert updated["refunded_total"] == 2 * 24900
        assert updated["items"][0]["returned_quantity"] == 2
        assert updated["returns"][0]["reason"] == "Bolsa dañada"
        assert get_stock(client, admin_headers, 1) == 29  # 30 - 3 + 2

    def test_returning_everything_marks_invoice_as_returned(
        self, client, admin_headers, client_headers
    ):
        invoice = buy(client, client_headers, [(1, 1), (2, 1)])
        items = [{"invoice_item_id": item["id"], "quantity": 1} for item in invoice["items"]]

        response = client.post("/invoices/INV-000001/returns", headers=admin_headers,
                               json={"items": items, "reason": "Pedido equivocado"})

        assert response.get_json()["status"] == "returned"

    def test_cannot_return_more_than_bought(self, client, admin_headers, client_headers):
        invoice = buy(client, client_headers, [(1, 2)])
        item_id = invoice["items"][0]["id"]
        client.post("/invoices/INV-000001/returns", headers=admin_headers,
                    json={"items": [{"invoice_item_id": item_id, "quantity": 1}],
                          "reason": "Primera devolución"})

        response = client.post("/invoices/INV-000001/returns", headers=admin_headers,
                               json={"items": [{"invoice_item_id": item_id, "quantity": 2}],
                                     "reason": "Segunda devolución"})

        assert response.status_code == 409
        assert response.get_json()["error"] == (
            "Only 1 unit(s) of 'Alimento Premium para Perro' can still be returned"
        )

    def test_return_item_from_other_invoice_returns_404(
        self, client, admin_headers, client_headers
    ):
        buy(client, client_headers, [(1, 1)])

        response = client.post("/invoices/INV-000001/returns", headers=admin_headers,
                               json={"items": [{"invoice_item_id": 999, "quantity": 1}],
                                     "reason": "Error"})

        assert response.status_code == 404
        assert response.get_json()["error"] == (
            "Invoice item 999 does not belong to this invoice"
        )

    def test_return_with_repeated_item_returns_400(self, client, admin_headers, client_headers):
        invoice = buy(client, client_headers, [(1, 3)])
        item = {"invoice_item_id": invoice["items"][0]["id"], "quantity": 1}

        response = client.post("/invoices/INV-000001/returns", headers=admin_headers,
                               json={"items": [item, item], "reason": "Error"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Each invoice item can appear only once"

    def test_return_with_empty_items_returns_400(self, client, admin_headers, client_headers):
        buy(client, client_headers, [(1, 1)])

        response = client.post("/invoices/INV-000001/returns", headers=admin_headers,
                               json={"items": [], "reason": "Error"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "items must be a non-empty list"

    def test_return_without_reason_returns_400(self, client, admin_headers, client_headers):
        invoice = buy(client, client_headers, [(1, 1)])

        response = client.post(
            "/invoices/INV-000001/returns", headers=admin_headers,
            json={"items": [{"invoice_item_id": invoice["items"][0]["id"], "quantity": 1}]},
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Missing required fields: reason"

    def test_client_cannot_create_returns(self, client, client_headers):
        invoice = buy(client, client_headers, [(1, 1)])

        response = client.post(
            "/invoices/INV-000001/returns", headers=client_headers,
            json={"items": [{"invoice_item_id": invoice["items"][0]["id"], "quantity": 1}],
                  "reason": "Error"},
        )

        assert response.status_code == 403

    def test_client_can_list_returns_of_own_invoice(self, client, admin_headers, client_headers):
        invoice = buy(client, client_headers, [(1, 2)])
        client.post("/invoices/INV-000001/returns", headers=admin_headers,
                    json={"items": [{"invoice_item_id": invoice["items"][0]["id"],
                                     "quantity": 1}],
                          "reason": "No le gustó"})

        response = client.get("/invoices/INV-000001/returns", headers=client_headers)

        assert response.status_code == 200
        assert len(response.get_json()["returns"]) == 1
        assert response.get_json()["returns"][0]["refund_amount"] == 24900
