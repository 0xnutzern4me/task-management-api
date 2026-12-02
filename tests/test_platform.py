import pytest
from django.core.management import call_command

from accounts.models import User
from tasks.models import Task

pytestmark = pytest.mark.django_db


def test_health_endpoint(api_client):
    response = api_client.get("/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_schema_generates_and_lists_endpoints(api_client):
    response = api_client.get("/api/schema/?format=json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    for expected in ("/api/tasks/", "/api/tasks/{id}/", "/api/auth/token/", "/api/auth/register/", "/api/users/"):
        assert expected in paths


def test_swagger_ui_is_served(api_client):
    assert api_client.get("/api/docs/").status_code == 200


def test_seed_demo_is_idempotent():
    call_command("seed_demo")
    call_command("seed_demo")
    assert User.objects.filter(username__startswith="demo_").count() == 3
    assert Task.objects.count() == 4
