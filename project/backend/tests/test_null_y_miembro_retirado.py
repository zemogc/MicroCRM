"""Null en campos obligatorios y tareas de un colaborador retirado del proyecto."""

from datetime import timedelta

from app.core.clock import utcnow


def _task(owner, project, **fields):
    r = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Diseñar landing", **fields})
    assert r.status_code == 201, r.text
    return r.json()


# --- null explícito en un campo obligatorio: «sin cambios», no un 500 ----------------------------
def test_task_title_null_is_not_500(owner, project):
    task = _task(owner, project)
    r = owner.put(f"/api/tasks/{task['id']}", json={"title": None, "description": "x"})
    assert r.status_code == 200, r.text


def test_collaborator_status_null_is_not_500(owner, collaborator, project, membership):
    task = _task(owner, project, assigned_to=collaborator.id)
    r = collaborator.put(f"/api/tasks/{task['id']}", json={"status": None})
    assert r.status_code == 200, r.text


def test_user_name_null_is_not_500(owner):
    r = owner.put(f"/api/users/{owner.id}", json={"name": None})
    assert r.status_code == 200, r.text


def test_role_name_null_is_not_500(owner, project):
    role = owner.get(f"/api/project-roles/project/{project['id']}").json()[0]
    r = owner.put(f"/api/project-roles/{role['id']}", json={"name": None, "description": "d"})
    assert r.status_code == 200, r.text


# --- un colaborador retirado ya no ve las tareas del proyecto -----------------------------------
def test_removed_member_no_longer_sees_project_tasks(owner, collaborator, project, membership):
    soon = (utcnow() + timedelta(days=2)).isoformat()
    _task(owner, project, title="Contrato confidencial", description="Precio: 40M",
          assigned_to=collaborator.id, due_date=soon)
    assert owner.delete(f"/api/project-members/{membership['id']}").status_code == 204
    # access to the project itself is revoked...
    assert collaborator.get(f"/api/projects/{project['id']}").status_code == 404
    # ...y tampoco sus tareas (título, descripción, proyecto) en «Mis tareas» ni en el dashboard
    mine = collaborator.get(f"/api/tasks/user/{collaborator.id}").json()
    summary = collaborator.get("/api/dashboard/summary").json()
    assert mine == [], mine
    assert summary["due_soon"] == [], summary["due_soon"]
    assert summary["tasks"]["assigned"] == 0
    # la tarea sigue en el proyecto, sin asignar
    tareas = owner.get(f"/api/tasks/project/{project['id']}").json()
    assert [t["assigned_to"] for t in tareas] == [None]
