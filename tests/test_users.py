import pytest

from accounts.models import User

pytestmark = pytest.mark.django_db


class TestUserEndpoints:
    def test_member_cannot_list_users(self, auth_client, alice):
        assert auth_client(alice).get("/api/users/").status_code == 403

    def test_anonymous_cannot_list_users(self, api_client):
        assert api_client.get("/api/users/").status_code == 401

    def test_manager_can_list_and_filter_users(self, auth_client, manager, alice, bob):
        client = auth_client(manager)
        assert client.get("/api/users/").data["count"] == 3
        assert client.get("/api/users/?search=ali").data["count"] == 1
        assert client.get("/api/users/?role=manager").data["count"] == 1

    def test_manager_cannot_change_roles(self, auth_client, manager, alice):
        response = auth_client(manager).patch(f"/api/users/{alice.id}/", {"role": "admin"}, format="json")
        assert response.status_code == 403
        alice.refresh_from_db()
        assert alice.role == User.Role.MEMBER

    def test_admin_can_promote_user(self, auth_client, admin, alice):
        response = auth_client(admin).patch(f"/api/users/{alice.id}/", {"role": "manager"}, format="json")
        assert response.status_code == 200
        alice.refresh_from_db()
        assert alice.role == User.Role.MANAGER

    def test_admin_can_deactivate_user(self, auth_client, admin, alice):
        response = auth_client(admin).patch(f"/api/users/{alice.id}/", {"is_active": False}, format="json")
        assert response.status_code == 200
        alice.refresh_from_db()
        assert alice.is_active is False

    def test_admin_cannot_change_own_role_or_deactivate_self(self, auth_client, admin):
        client = auth_client(admin)
        assert client.patch(f"/api/users/{admin.id}/", {"role": "member"}, format="json").status_code == 400
        assert client.patch(f"/api/users/{admin.id}/", {"is_active": False}, format="json").status_code == 400

    def test_invalid_role_is_rejected(self, auth_client, admin, alice):
        response = auth_client(admin).patch(f"/api/users/{alice.id}/", {"role": "superhero"}, format="json")
        assert response.status_code == 400

    def test_identity_fields_are_read_only(self, auth_client, admin, alice):
        auth_client(admin).patch(f"/api/users/{alice.id}/", {"username": "renamed"}, format="json")
        alice.refresh_from_db()
        assert alice.username == "alice"

    def test_users_endpoint_does_not_allow_delete_or_create(self, auth_client, admin, alice):
        client = auth_client(admin)
        assert client.delete(f"/api/users/{alice.id}/").status_code == 405
        assert client.post("/api/users/", {"username": "x"}, format="json").status_code == 405
