import pytest
from rest_framework.test import APIClient

from accounts.models import User

PASSWORD = "Str0ng-Pass-9981"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user(db):
    """Factory: make_user("alice", role=User.Role.MANAGER)."""

    def _make(username, role=User.Role.MEMBER, **extra):
        return User.objects.create_user(
            username=username,
            email=extra.pop("email", f"{username}@example.com"),
            password=PASSWORD,
            role=role,
            **extra,
        )

    return _make


@pytest.fixture
def auth_client(api_client):
    """Factory returning an APIClient authenticated as `user` via a real JWT."""

    def _auth(user):
        response = api_client.post("/api/auth/token/", {"username": user.username, "password": PASSWORD}, format="json")
        assert response.status_code == 200, response.content
        client = type(api_client)()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return client

    return _auth


@pytest.fixture
def admin(make_user):
    return make_user("admin1", role=User.Role.ADMIN)


@pytest.fixture
def manager(make_user):
    return make_user("manager1", role=User.Role.MANAGER)


@pytest.fixture
def alice(make_user):
    return make_user("alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob")
