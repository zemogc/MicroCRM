"""null explícito en un campo obligatorio debe responder 422, no 500."""

import pytest


@pytest.fixture
def task(owner, collaborator, project, membership):
    response = owner.post("/api/tasks/", json={
        "project_id": project["id"], "title": "Diseñar landing", "assigned_to": collaborator.id,
    })
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("field", ["title", "status"])
def test_task_rejects_null_required_fields(owner, task, field):
    assert owner.put(f"/api/tasks/{task['id']}", json={field: None}).status_code == 422


def test_assignee_sending_null_status_gets_422(collaborator, task):
    assert collaborator.put(f"/api/tasks/{task['id']}", json={"status": None}).status_code == 422


def test_task_nullable_fields_can_still_be_cleared(owner, task):
    response = owner.put(f"/api/tasks/{task['id']}", json={"assigned_to": None, "description": None})
    assert response.status_code == 200
    assert response.json()["assigned_to"] is None


@pytest.mark.parametrize("field", ["name", "email", "active"])
def test_user_rejects_null_required_fields(owner, field):
    assert owner.put(f"/api/users/{owner.id}", json={field: None}).status_code == 422


def test_client_rejects_null_status(owner):
    client = owner.post("/api/clients/", json={"name": "Acme"}).json()
    assert owner.put(f"/api/clients/{client['id']}", json={"status": None}).status_code == 422
    # name null sigue significando "sin cambios", como antes
    assert owner.put(f"/api/clients/{client['id']}", json={"name": None}).status_code == 200


def test_project_role_rejects_null_name(owner, project):
    roles = owner.get(f"/api/project-roles/project/{project['id']}").json()
    assert owner.put(f"/api/project-roles/{roles[0]['id']}", json={"name": None}).status_code == 422
