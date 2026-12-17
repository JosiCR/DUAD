from conftest import auth_header, register


class TestRegister:
    def test_register_creates_client_and_returns_tokens(self, client):
        response = client.post(
            "/auth/register",
            json={"name": "Ana", "email": "ANA@example.com", "password": "password123"},
        )
        data = response.get_json()

        assert response.status_code == 201
        assert data["user"]["role"] == "client"
        assert data["user"]["email"] == "ana@example.com"  # stored in lowercase
        assert "password" not in data["user"]
        assert data["access_token"] and data["refresh_token"]

    def test_register_with_existing_email_returns_409(self, client):
        register(client, "Ana", "ana@example.com")

        response = client.post(
            "/auth/register",
            json={"name": "Other", "email": "ana@example.com", "password": "password123"},
        )

        assert response.status_code == 409
        assert response.get_json()["error"] == "A user with that email already exists"

    def test_register_missing_fields_returns_400(self, client):
        response = client.post("/auth/register", json={"name": "Ana"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Missing required fields: email, password"

    def test_register_invalid_email_returns_400(self, client):
        response = client.post(
            "/auth/register",
            json={"name": "Ana", "email": "not-an-email", "password": "password123"},
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "email must be a valid email"

    def test_register_short_password_returns_400(self, client):
        response = client.post(
            "/auth/register",
            json={"name": "Ana", "email": "ana@example.com", "password": "123"},
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "password must have at least 8 characters"

    def test_register_cannot_choose_admin_role(self, client):
        response = client.post(
            "/auth/register",
            json={
                "name": "Hacker",
                "email": "hacker@example.com",
                "password": "password123",
                "role": "admin",
            },
        )

        assert response.status_code == 400
        assert response.get_json()["error"] == "Unknown fields: role"

    def test_register_without_json_body_returns_400(self, client):
        response = client.post("/auth/register", data="hello")

        assert response.status_code == 400
        assert response.get_json()["error"] == "A JSON body is required"


class TestLogin:
    def test_login_with_valid_credentials_returns_tokens(self, client):
        register(client, "Ana", "ana@example.com")

        response = client.post(
            "/auth/login",
            json={"email": "ana@example.com", "password": "password123"},
        )

        assert response.status_code == 200
        assert response.get_json()["user"]["name"] == "Ana"
        assert response.get_json()["access_token"]

    def test_login_with_wrong_password_returns_401(self, client):
        register(client, "Ana", "ana@example.com")

        response = client.post(
            "/auth/login",
            json={"email": "ana@example.com", "password": "wrong-password"},
        )

        assert response.status_code == 401
        assert response.get_json()["error"] == "Invalid email or password"

    def test_login_with_unknown_email_returns_401(self, client):
        response = client.post(
            "/auth/login",
            json={"email": "nobody@example.com", "password": "password123"},
        )

        assert response.status_code == 401

    def test_login_missing_password_returns_400(self, client):
        response = client.post("/auth/login", json={"email": "ana@example.com"})

        assert response.status_code == 400
        assert response.get_json()["error"] == "Missing required fields: password"


class TestTokens:
    def test_me_returns_current_user(self, client, client_headers):
        response = client.get("/auth/me", headers=client_headers)

        assert response.status_code == 200
        assert response.get_json()["email"] == "ana@example.com"

    def test_me_without_token_returns_401(self, client):
        response = client.get("/auth/me")

        assert response.status_code == 401
        assert response.get_json()["error"] == "Authentication required"

    def test_me_with_invalid_token_returns_401(self, client):
        response = client.get("/auth/me", headers=auth_header("not-a-real-token"))

        assert response.status_code == 401
        assert response.get_json()["error"] == "Invalid or expired access token"

    def test_refresh_token_returns_new_tokens(self, client):
        data = register(client, "Ana", "ana@example.com")

        response = client.post(
            "/auth/refresh", json={"refresh_token": data["refresh_token"]}
        )

        assert response.status_code == 200
        new_access_token = response.get_json()["access_token"]
        assert client.get("/auth/me", headers=auth_header(new_access_token)).status_code == 200

    def test_refresh_with_access_token_returns_401(self, client):
        data = register(client, "Ana", "ana@example.com")

        response = client.post(
            "/auth/refresh", json={"refresh_token": data["access_token"]}
        )

        assert response.status_code == 401
        assert response.get_json()["error"] == "Invalid or expired refresh token"

    def test_refresh_token_cannot_be_used_as_access_token(self, client):
        data = register(client, "Ana", "ana@example.com")

        response = client.get("/auth/me", headers=auth_header(data["refresh_token"]))

        assert response.status_code == 401

    def test_refresh_token_of_deleted_user_returns_401(self, client, admin_headers):
        data = register(client, "Ana", "ana@example.com")
        client.delete(f"/users/{data['user']['id']}", headers=admin_headers)

        response = client.post(
            "/auth/refresh", json={"refresh_token": data["refresh_token"]}
        )

        assert response.status_code == 401
        assert response.get_json()["error"] == "The user of this token no longer exists"

    def test_refresh_without_token_returns_400(self, client):
        response = client.post("/auth/refresh", json={})

        assert response.status_code == 400

    def test_token_of_deleted_user_is_rejected(self, client, admin_headers):
        data = register(client, "Ana", "ana@example.com")
        client.delete(f"/users/{data['user']['id']}", headers=admin_headers)

        response = client.get("/auth/me", headers=auth_header(data["access_token"]))

        assert response.status_code == 401
        assert response.get_json()["error"] == "The user of this token no longer exists"
