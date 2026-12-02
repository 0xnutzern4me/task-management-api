from datetime import timedelta

import pytest
from django.utils import timezone

from tasks.models import Task

pytestmark = pytest.mark.django_db


def make_task(owner, title="A task", **extra):
    return Task.objects.create(owner=owner, title=title, **extra)


class TestAuthentication:
    def test_requires_jwt(self, api_client):
        assert api_client.get("/api/tasks/").status_code == 401
        assert api_client.post("/api/tasks/", {"title": "x"}, format="json").status_code == 401


class TestCreateAndValidation:
    def test_create_sets_owner_from_token(self, auth_client, alice):
        response = auth_client(alice).post(
            "/api/tasks/", {"title": "  Write tests  ", "priority": "high"}, format="json"
        )
        assert response.status_code == 201
        assert response.data["owner"] == alice.id
        assert response.data["title"] == "Write tests"  # trimmed
        assert response.data["status"] == "todo"

    def test_client_cannot_set_owner(self, auth_client, alice, bob):
        response = auth_client(alice).post("/api/tasks/", {"title": "Mine", "owner": bob.id}, format="json")
        assert response.status_code == 201
        assert response.data["owner"] == alice.id

    @pytest.mark.parametrize("title", ["", "  ", "ab"])
    def test_short_or_blank_title_is_rejected(self, auth_client, alice, title):
        response = auth_client(alice).post("/api/tasks/", {"title": title}, format="json")
        assert response.status_code == 400
        assert "title" in response.data

    def test_past_due_date_rejected_on_create(self, auth_client, alice):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        response = auth_client(alice).post("/api/tasks/", {"title": "Late", "due_date": yesterday}, format="json")
        assert response.status_code == 400
        assert "due_date" in response.data

    def test_unchanged_past_due_date_allowed_on_update(self, auth_client, alice):
        task = make_task(alice, due_date=timezone.localdate() - timedelta(days=3))
        response = auth_client(alice).patch(
            f"/api/tasks/{task.id}/", {"status": "done", "due_date": task.due_date.isoformat()}, format="json"
        )
        assert response.status_code == 200

    @pytest.mark.parametrize("field,value", [("status", "finished"), ("priority", "urgent")])
    def test_invalid_choice_is_rejected(self, auth_client, alice, field, value):
        response = auth_client(alice).post("/api/tasks/", {"title": "Valid", field: value}, format="json")
        assert response.status_code == 400
        assert field in response.data

    def test_malformed_due_date_is_rejected(self, auth_client, alice):
        response = auth_client(alice).post("/api/tasks/", {"title": "Valid", "due_date": "31/12/2030"}, format="json")
        assert response.status_code == 400

    def test_inactive_assignee_is_rejected(self, auth_client, manager, bob):
        bob.is_active = False
        bob.save()
        response = auth_client(manager).post("/api/tasks/", {"title": "Valid", "assignee": bob.id}, format="json")
        assert response.status_code == 400
        assert "assignee" in response.data


class TestVisibility:
    def test_member_sees_only_owned_or_assigned_tasks(self, auth_client, alice, bob, manager):
        mine = make_task(alice, "Mine")
        assigned = make_task(manager, "Assigned to alice", assignee=alice)
        make_task(bob, "Bobs private task")

        response = auth_client(alice).get("/api/tasks/")
        assert response.status_code == 200
        assert {t["id"] for t in response.data["results"]} == {mine.id, assigned.id}

    def test_manager_and_admin_see_everything(self, auth_client, alice, bob, manager, admin):
        make_task(alice)
        make_task(bob)
        assert auth_client(manager).get("/api/tasks/").data["count"] == 2
        assert auth_client(admin).get("/api/tasks/").data["count"] == 2

    def test_member_gets_404_for_someone_elses_task(self, auth_client, alice, bob):
        task = make_task(bob)
        client = auth_client(alice)
        assert client.get(f"/api/tasks/{task.id}/").status_code == 404
        assert client.patch(f"/api/tasks/{task.id}/", {"title": "Hacked"}, format="json").status_code == 404
        assert client.delete(f"/api/tasks/{task.id}/").status_code == 404
        task.refresh_from_db()
        assert task.title != "Hacked"


class TestRolePermissions:
    def test_assignee_can_update_status(self, auth_client, alice, manager):
        task = make_task(manager, assignee=alice)
        response = auth_client(alice).patch(f"/api/tasks/{task.id}/", {"status": "done"}, format="json")
        assert response.status_code == 200
        assert response.data["status"] == "done"

    def test_assignee_cannot_delete_task_they_do_not_own(self, auth_client, alice, manager):
        task = make_task(manager, assignee=alice)
        assert auth_client(alice).delete(f"/api/tasks/{task.id}/").status_code == 403
        assert Task.objects.filter(pk=task.pk).exists()

    def test_owner_can_delete_own_task(self, auth_client, alice):
        task = make_task(alice)
        assert auth_client(alice).delete(f"/api/tasks/{task.id}/").status_code == 204
        assert not Task.objects.filter(pk=task.pk).exists()

    def test_manager_can_update_and_delete_any_task(self, auth_client, alice, manager):
        task = make_task(alice)
        client = auth_client(manager)
        assert client.patch(f"/api/tasks/{task.id}/", {"priority": "high"}, format="json").status_code == 200
        assert client.delete(f"/api/tasks/{task.id}/").status_code == 204

    def test_member_can_only_assign_to_self(self, auth_client, alice, bob):
        client = auth_client(alice)
        denied = client.post("/api/tasks/", {"title": "For bob", "assignee": bob.id}, format="json")
        assert denied.status_code == 400
        assert "assignee" in denied.data
        allowed = client.post("/api/tasks/", {"title": "For me", "assignee": alice.id}, format="json")
        assert allowed.status_code == 201

    def test_manager_can_assign_to_any_active_user(self, auth_client, manager, bob):
        response = auth_client(manager).post("/api/tasks/", {"title": "For bob", "assignee": bob.id}, format="json")
        assert response.status_code == 201
        assert response.data["assignee"] == bob.id
        assert response.data["assignee_username"] == "bob"

    def test_deleting_assignee_keeps_task(self, manager, bob):
        task = make_task(manager, assignee=bob)
        bob.delete()
        task.refresh_from_db()
        assert task.assignee is None


class TestPaginationFilteringSearch:
    @pytest.fixture
    def many(self, manager):
        for i in range(25):
            make_task(
                manager,
                f"Task {i:02d}",
                status="done" if i % 5 == 0 else "todo",
                priority="high" if i % 2 else "low",
                description="needle" if i == 7 else "",
            )

    def test_default_page_size_and_envelope(self, auth_client, manager, many):
        data = auth_client(manager).get("/api/tasks/").data
        assert data["count"] == 25
        assert len(data["results"]) == 10
        assert data["next"] and data["previous"] is None

    def test_custom_page_size_is_capped(self, auth_client, manager, many):
        client = auth_client(manager)
        assert len(client.get("/api/tasks/?page_size=5").data["results"]) == 5
        assert len(client.get("/api/tasks/?page_size=1000").data["results"]) == 25  # <= max 100

    def test_last_page_and_out_of_range(self, auth_client, manager, many):
        client = auth_client(manager)
        assert len(client.get("/api/tasks/?page=3").data["results"]) == 5
        assert client.get("/api/tasks/?page=99").status_code == 404

    def test_filter_by_status_and_priority(self, auth_client, manager, many):
        client = auth_client(manager)
        assert client.get("/api/tasks/?status=done").data["count"] == 5
        assert client.get("/api/tasks/?status=todo&priority=high").data["count"] == 10

    def test_filter_by_due_date_range(self, auth_client, manager):
        today = timezone.localdate()
        make_task(manager, "soon", due_date=today + timedelta(days=1))
        make_task(manager, "later", due_date=today + timedelta(days=30))
        client = auth_client(manager)
        cutoff = (today + timedelta(days=7)).isoformat()
        assert [t["title"] for t in client.get(f"/api/tasks/?due_before={cutoff}").data["results"]] == ["soon"]
        assert [t["title"] for t in client.get(f"/api/tasks/?due_after={cutoff}").data["results"]] == ["later"]

    def test_search(self, auth_client, manager, many):
        data = auth_client(manager).get("/api/tasks/?search=needle").data
        assert data["count"] == 1
        assert data["results"][0]["title"] == "Task 07"

    def test_ordering(self, auth_client, manager, many):
        results = auth_client(manager).get("/api/tasks/?ordering=title&page_size=3").data["results"]
        assert [t["title"] for t in results] == ["Task 00", "Task 01", "Task 02"]


class TestFullUpdate:
    def test_owner_can_put_full_task(self, auth_client, alice):
        task = make_task(alice)
        response = auth_client(alice).put(
            f"/api/tasks/{task.id}/",
            {"title": "Renamed task", "status": "in_progress", "priority": "low"},
            format="json",
        )
        assert response.status_code == 200
        assert response.data["title"] == "Renamed task"
        assert str(task) == "A task"
