"""Colaborador que completa su tarea, usuarios inactivos como miembros o asignados y null en cliente."""


def _task(owner, project, **extra):
    r = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Login", **extra})
    assert r.status_code == 201, r.text
    return r.json()


# El asignado no puede aprobar (completar), cancelar ni marcar vencida su propia tarea.
# README: "in_review --> completed: Aprobar (propietario)".
def test_assignee_cannot_complete_own_task(owner, collaborator, project, membership):
    task = _task(owner, project, assigned_to=collaborator.id)
    collaborator.put(f"/api/tasks/{task['id']}", json={"status": "in_review"})
    r = collaborator.put(f"/api/tasks/{task['id']}", json={"status": "completed"})
    assert r.status_code == 403, (r.status_code, r.json().get("status"))
    assert owner.get(f"/api/tasks/{task['id']}").json()["status"] == "in_review"


def test_assignee_cannot_cancel_own_task(owner, collaborator, project, membership):
    task = _task(owner, project, assigned_to=collaborator.id)
    r = collaborator.put(f"/api/tasks/{task['id']}", json={"status": "cancelled"})
    assert r.status_code == 403, (r.status_code, r.json().get("status"))


# Un usuario inactivo no se agrega como miembro ni recibe tareas.
def test_task_cannot_be_assigned_to_inactive_user(owner, collaborator, project, membership):
    assert collaborator.put(f"/api/users/{collaborator.id}", json={"active": False}).status_code == 200
    login = owner._client.post("/api/auth/login", json={"email": collaborator.email, "password": "Secreta123"})
    assert login.status_code == 401  # la cuenta ya no se puede usar
    r = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "X", "assigned_to": collaborator.id})
    assert r.status_code == 400, (r.status_code, r.json().get("assigned_to_email"))


def test_inactive_user_cannot_be_added_as_member(owner, make_user, project):
    ghost = make_user("Ghost")
    assert ghost.put(f"/api/users/{ghost.id}", json={"active": False}).status_code == 200
    roles = owner.get(f"/api/project-roles/project/{project['id']}").json()
    r = owner.post("/api/project-members/", json={
        "project_id": project["id"], "user_id": ghost.id, "project_role_id": roles[0]["id"]})
    assert r.status_code == 400, r.status_code


# PUT /clients/{id} {"status": null} daba 500 (columna NOT NULL).
def test_client_status_null_is_not_500(owner):
    c = owner.post("/api/clients/", json={"name": "Acme"}).json()
    r = owner.put(f"/api/clients/{c['id']}", json={"status": None})
    assert r.status_code < 500, r.text
    assert owner.get(f"/api/clients/{c['id']}").json()["status"] == "lead"
