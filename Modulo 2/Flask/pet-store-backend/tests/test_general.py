from datetime import date

from checkout_validators import is_card_expired, passes_luhn_check


def test_unknown_route_returns_json_404(client):
    response = client.get("/this-does-not-exist")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_wrong_method_returns_json_405(client):
    response = client.patch("/products")

    assert response.status_code == 405
    assert "error" in response.get_json()


def test_luhn_check():
    assert passes_luhn_check("4111111111111111")
    assert passes_luhn_check("5555555555554444")
    assert not passes_luhn_check("4111111111111112")


def test_card_expiration():
    today = date.today()

    assert not is_card_expired(today.month, today.year)  # valid until month end
    assert is_card_expired(1, 2020)
    assert not is_card_expired(12, today.year + 1)
