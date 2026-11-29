"""Acceso a tareas después de retirar a un colaborador y alcance de los endpoints de vencidas."""

from datetime import timedelta

from app.core.clock import utcnow


def _task(owner, project, **fields):
    response = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Secreto", **fields})
    assert response.status_code == 201, response.text
    return response.json()


def test_removed_collaborator_loses_access_to_project_tasks(owner, collaborator, project, membership):
    soon = (utcnow() + timedelta(days=1)).isoformat()
    task = _task(owner, project, assigned_to=collaborator.id, due_date=soon)

    assert owner.delete(f"/api/project-members/{membership['id']}").status_code == 204

    mine = collaborator.get(f"/api/tasks/user/{collaborator.id}")
    assert mine.status_code == 200
    assert mine.json() == []

    summary = collaborator.get("/api/dashboard/summary").json()
    assert summary["due_soon"] == []

    # La tarea queda sin asignar: ya no pertenece a alguien de fuera del proyecto.
    assert owner.get(f"/api/tasks/{task['id']}").json()["assigned_to"] is None


def test_removing_a_member_keeps_their_tasks_in_other_projects(owner, collaborator, project, membership):
    other = owner.post("/api/projects/", json={"name": "Otro"}).json()
    roles = owner.get(f"/api/project-roles/project/{other['id']}").json()
    owner.post("/api/project-members/", json={
        "project_id": other["id"], "user_id": collaborator.id, "project_role_id": roles[0]["id"],
    })
    kept = _task(owner, other, assigned_to=collaborator.id)
    _task(owner, project, assigned_to=collaborator.id)

    owner.delete(f"/api/project-members/{membership['id']}")

    titles = [t["id"] for t in collaborator.get(f"/api/tasks/user/{collaborator.id}").json()]
    assert titles == [kept["id"]]


def test_overdue_endpoints_only_touch_accessible_projects(owner, outsider, project):
    past = (utcnow() - timedelta(days=2)).isoformat()
    _task(owner, project, due_date=past)

    # Alguien sin proyectos no ve ni modifica tareas ajenas.
    assert outsider.get("/api/tasks/overdue-count").json()["overdue_count"] == 0
    assert outsider.post("/api/tasks/update-overdue").json()["updated_count"] == 0

    assert owner.get("/api/tasks/overdue-count").json()["overdue_count"] == 1
    assert owner.post("/api/tasks/update-overdue").json()["updated_count"] == 1
