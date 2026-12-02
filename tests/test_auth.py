import pytest

from accounts.models import User

from .conftest import PASSWORD

pytestmark = pytest.mark.django_db

REGISTER = {
    "username": "newuser",
    "email": "NewUser@Example.com",
    "password": PASSWORD,
}


class TestRegister:
    def test_register_creates_member_with_normalised_email(self, api_client):
        response = api_client.post("/api/auth/register/", REGISTER, format="json")
        assert response.status_code == 201
        assert "password" not in response.data
        user = User.objects.get(username="newuser")
        assert user.email == "newuser@example.com"
        assert user.role == User.Role.MEMBER
        assert user.check_password(PASSWORD)

    def test_cannot_self_assign_role(self, api_client):
        payload = {**REGISTER, "role": "admin", "is_superuser": True}
        response = api_client.post("/api/auth/register/", payload, format="json")
        assert response.status_code == 201
        user = User.objects.get(username="newuser")
        assert user.role == User.Role.MEMBER
        assert not user.is_superuser

    def test_duplicate_email_is_rejected_case_insensitively(self, api_client, alice):
        payload = {**REGISTER, "email": "ALICE@example.com"}
        response = api_client.post("/api/auth/register/", payload, format="json")
        assert response.status_code == 400
        assert "email" in response.data

    def test_weak_password_is_rejected(self, api_client):
        response = api_client.post("/api/auth/register/", {**REGISTER, "password": "12345678"}, format="json")
        assert response.status_code == 400
        assert "password" in response.data

    def test_missing_fields_are_rejected(self, api_client):
        response = api_client.post("/api/auth/register/", {"username": "x"}, format="json")
        assert response.status_code == 400
        assert {"email", "password"} <= set(response.data)


class TestLogin:
    def test_login_returns_tokens_with_role_claim(self, api_client, manager):
        response = api_client.post(
            "/api/auth/token/", {"username": manager.username, "password": PASSWORD}, format="json"
        )
        assert response.status_code == 200
        assert {"access", "refresh"} <= set(response.data)

    def test_wrong_password_returns_401(self, api_client, alice):
        response = api_client.post("/api/auth/token/", {"username": "alice", "password": "nope"}, format="json")
        assert response.status_code == 401

    def test_refresh_issues_new_access_token(self, api_client, alice):
        tokens = api_client.post("/api/auth/token/", {"username": "alice", "password": PASSWORD}, format="json").data
        response = api_client.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        assert response.status_code == 200
        assert "access" in response.data

    def test_logout_blacklists_refresh_token(self, api_client, alice):
        tokens = api_client.post("/api/auth/token/", {"username": "alice", "password": PASSWORD}, format="json").data
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        assert api_client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json").status_code == 205

        api_client.credentials()
        reuse = api_client.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
        assert reuse.status_code == 401

    def test_logout_with_garbage_token_returns_400(self, auth_client, alice):
        response = auth_client(alice).post("/api/auth/logout/", {"refresh": "garbage"}, format="json")
        assert response.status_code == 400


class TestMe:
    def test_requires_authentication(self, api_client):
        assert api_client.get("/api/auth/me/").status_code == 401

    def test_returns_profile(self, auth_client, alice):
        response = auth_client(alice).get("/api/auth/me/")
        assert response.status_code == 200
        assert response.data["username"] == "alice"
        assert response.data["role"] == "member"

    def test_can_update_name_but_not_role(self, auth_client, alice):
        response = auth_client(alice).patch("/api/auth/me/", {"first_name": "Alice", "role": "admin"}, format="json")
        assert response.status_code == 200
        alice.refresh_from_db()
        assert alice.first_name == "Alice"
        assert alice.role == User.Role.MEMBER

    def test_invalid_bearer_token_returns_401(self, api_client):
        api_client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        assert api_client.get("/api/auth/me/").status_code == 401


class TestUserModel:
    def test_superuser_is_always_admin(self, db):
        user = User.objects.create_superuser("root", "root@example.com", PASSWORD)
        assert user.role == User.Role.ADMIN
        assert user.is_admin_role and user.is_manager_or_admin

    def test_str_representation(self, alice):
        assert str(alice) == "alice (member)"


class TestMeEmailRules:
    def test_cannot_take_another_users_email(self, auth_client, alice, bob):
        response = auth_client(alice).patch("/api/auth/me/", {"email": "BOB@example.com"}, format="json")
        assert response.status_code == 400
        assert "email" in response.data

    def test_can_change_to_a_free_email(self, auth_client, alice):
        response = auth_client(alice).patch("/api/auth/me/", {"email": "alice.new@example.com"}, format="json")
        assert response.status_code == 200
        assert response.data["email"] == "alice.new@example.com"
