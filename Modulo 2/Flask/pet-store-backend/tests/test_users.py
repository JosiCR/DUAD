from conftest import auth_header, buy, register


def test_admin_can_list_users(client, admin_headers, client_headers):
    response = client.get("/users", headers=admin_headers)

    assert response.status_code == 200
    emails = [user["email"] for user in response.get_json()["users"]]
    assert emails == ["admin@petstore.com", "ana@example.com"]


def test_client_cannot_list_users(client, client_headers):
    response = client.get("/users", headers=client_headers)

    assert response.status_code == 403
    assert response.get_json()["error"] == "Only administrators can do this"


def test_client_can_see_own_profile(client, client_session):
    user_id = client_session["user"]["id"]

    response = client.get(f"/users/{user_id}", headers=client_session["headers"])

    assert response.status_code == 200
    assert response.get_json()["id"] == user_id


def test_client_cannot_see_other_profiles(client, client_headers, admin_headers):
    admin_id = client.get("/auth/me", headers=admin_headers).get_json()["id"]

    response = client.get(f"/users/{admin_id}", headers=client_headers)

    assert response.status_code == 404


def test_get_missing_user_returns_404(client, admin_headers):
    response = client.get("/users/999", headers=admin_headers)

    assert response.status_code == 404
    assert response.get_json()["error"] == "User not found"


def test_admin_can_create_another_admin(client, admin_headers):
    response = client.post(
        "/users",
        headers=admin_headers,
        json={
            "name": "Second Admin",
            "email": "admin2@petstore.com",
            "password": "password123",
            "role": "admin",
        },
    )

    assert response.status_code == 201
    assert response.get_json()["role"] == "admin"


def test_create_user_with_invalid_role_returns_400(client, admin_headers):
    response = client.post(
        "/users",
        headers=admin_headers,
        json={
            "name": "Bad",
            "email": "bad@example.com",
            "password": "password123",
            "role": "superuser",
        },
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "role must be one of: admin, client"


def test_client_cannot_create_users(client, client_headers):
    response = client.post(
        "/users",
        headers=client_headers,
        json={"name": "X", "email": "x@example.com", "password": "password123"},
    )

    assert response.status_code == 403


def test_admin_can_promote_client_to_admin(client, admin_headers, client_session):
    user_id = client_session["user"]["id"]

    response = client.put(
        f"/users/{user_id}", headers=admin_headers, json={"role": "admin"}
    )

    assert response.status_code == 200
    assert response.get_json()["role"] == "admin"
    # The same token now has admin access, because the role is read from the DB.
    assert client.get("/users", headers=client_session["headers"]).status_code == 200


def test_update_user_with_existing_email_returns_409(client, admin_headers, client_session):
    response = client.put(
        f"/users/{client_session['user']['id']}",
        headers=admin_headers,
        json={"email": "admin@petstore.com"},
    )

    assert response.status_code == 409


def test_update_user_with_empty_body_returns_400(client, admin_headers, client_session):
    response = client.put(
        f"/users/{client_session['user']['id']}", headers=admin_headers, json={}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Send at least one field to update"


def test_update_missing_user_returns_404(client, admin_headers):
    response = client.put("/users/999", headers=admin_headers, json={"name": "X"})

    assert response.status_code == 404


def test_admin_can_change_user_password(client, admin_headers, client_session):
    client.put(
        f"/users/{client_session['user']['id']}",
        headers=admin_headers,
        json={"password": "brand-new-password"},
    )

    response = client.post(
        "/auth/login",
        json={"email": "ana@example.com", "password": "brand-new-password"},
    )

    assert response.status_code == 200


def test_admin_can_delete_user(client, admin_headers):
    user = register(client, "Temp", "temp@example.com")["user"]

    response = client.delete(f"/users/{user['id']}", headers=admin_headers)

    assert response.status_code == 200
    assert client.get(f"/users/{user['id']}", headers=admin_headers).status_code == 404


def test_admin_cannot_change_own_role(client, admin_headers):
    admin_id = client.get("/auth/me", headers=admin_headers).get_json()["id"]

    response = client.put(
        f"/users/{admin_id}", headers=admin_headers, json={"role": "client"}
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "You cannot change your own role"
    # The admin keeps their permissions.
    assert client.get("/users", headers=admin_headers).status_code == 200


def test_admin_can_update_own_name(client, admin_headers):
    admin_id = client.get("/auth/me", headers=admin_headers).get_json()["id"]

    response = client.put(
        f"/users/{admin_id}",
        headers=admin_headers,
        json={"name": "Main Admin", "role": "admin"},  # same role is allowed
    )

    assert response.status_code == 200
    assert response.get_json()["name"] == "Main Admin"
    assert response.get_json()["role"] == "admin"


def test_admin_can_change_role_of_another_admin(client, admin_headers):
    other_admin = client.post(
        "/users",
        headers=admin_headers,
        json={
            "name": "Second Admin",
            "email": "admin2@petstore.com",
            "password": "password123",
            "role": "admin",
        },
    ).get_json()

    response = client.put(
        f"/users/{other_admin['id']}", headers=admin_headers, json={"role": "client"}
    )

    assert response.status_code == 200
    assert response.get_json()["role"] == "client"


def test_admin_cannot_delete_own_account(client, admin_headers):
    admin_id = client.get("/auth/me", headers=admin_headers).get_json()["id"]

    response = client.delete(f"/users/{admin_id}", headers=admin_headers)

    assert response.status_code == 409
    assert response.get_json()["error"] == "You cannot delete your own account"


def test_user_with_invoices_cannot_be_deleted(client, admin_headers):
    data = register(client, "Buyer", "buyer@example.com")
    buy(client, auth_header(data["access_token"]), [(1, 1)])

    response = client.delete(f"/users/{data['user']['id']}", headers=admin_headers)

    assert response.status_code == 409
    assert response.get_json()["error"] == "This user has invoices and cannot be deleted"


def test_client_cannot_delete_users(client, client_headers, admin_headers):
    response = client.delete("/users/1", headers=client_headers)

    assert response.status_code == 403


def test_admin_can_list_roles(client, admin_headers):
    response = client.get("/roles", headers=admin_headers)

    assert response.status_code == 200
    assert [role["name"] for role in response.get_json()["roles"]] == ["admin", "client"]
