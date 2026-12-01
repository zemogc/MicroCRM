"""
- El dueño puede editar una tarea cuyo asignado se desactivó: el formulario reenvía el mismo
  assigned_to y eso no es asignarle trabajo nuevo.
- Borrar un rol mientras otra petición se lo asigna a un miembro da 400, no 500.
- Dos registros simultáneos con el mismo correo: el segundo da 400, no 500.
"""

from sqlalchemy import event
from sqlmodel import Session

from app.core.database import engine
from app.models.project_member import ProjectMember
from app.models.user import User
from tests.conftest import PASSWORD


# --- Tarea de un asignado que desactivó su cuenta ---

def test_el_dueno_edita_una_tarea_cuyo_asignado_se_desactivo(owner, collaborator, project, membership):
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Login",
                                           "assigned_to": collaborator.id}).json()
    assert collaborator.put(f"/api/users/{collaborator.id}", json={"active": False}).status_code == 200

    # Lo que envía el formulario de edición del dueño: todos los campos, con el mismo asignado
    response = owner.put(f"/api/tasks/{task['id']}", json={
        "project_id": project["id"], "title": "Login con SSO", "description": "",
        "status": task["status"], "assigned_to": collaborator.id, "due_date": None,
    })
    assert response.status_code == 200, response.text
    assert response.json()["title"] == "Login con SSO"
    assert response.json()["assigned_to"] == collaborator.id


def test_sigue_sin_poder_asignarse_trabajo_nuevo_a_un_inactivo(owner, collaborator, project, membership):
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Login"}).json()
    assert collaborator.put(f"/api/users/{collaborator.id}", json={"active": False}).status_code == 200

    response = owner.put(f"/api/tasks/{task['id']}", json={"assigned_to": collaborator.id})
    assert response.status_code == 400
    assert response.json()["detail"] == "assigned_to user is inactive"


# --- Borrar un rol que otra petición asigna a la vez ---

def test_borrar_un_rol_que_se_asigna_a_la_vez_es_400_y_no_500(owner, collaborator, project):
    role = owner.post("/api/project-roles/", json={"project_id": project["id"], "name": "QA"}).json()
    disparado = []

    def otra_peticion_asigna_el_rol(conn, cursor, statement, params, context, executemany):
        # Entre la comprobación de "rol en uso" y el DELETE, el dueño (otra pestaña) agrega un
        # miembro con ese rol: la clave foránea RESTRICT rechazaba el DELETE con un 500.
        if disparado or not statement.lstrip().upper().startswith("DELETE FROM PROJECT_ROLES"):
            return
        disparado.append(statement)
        with Session(engine) as otra:
            otra.add(ProjectMember(project_id=project["id"], user_id=collaborator.id, project_role_id=role["id"]))
            otra.commit()

    event.listen(engine, "before_cursor_execute", otra_peticion_asigna_el_rol)
    try:
        response = owner.delete(f"/api/project-roles/{role['id']}")
    finally:
        event.remove(engine, "before_cursor_execute", otra_peticion_asigna_el_rol)

    assert disparado, "la petición no llegó a borrar el rol"
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "The role is assigned to project members"
    # El rol y el miembro siguen ahí, y la sesión fallida no dejó nada a medias
    assert owner.get(f"/api/project-roles/{role['id']}").status_code == 200
    miembros = owner.get(f"/api/project-members/project/{project['id']}").json()
    assert [m["role_name"] for m in miembros] == ["QA"]


# --- Registro simultáneo con el mismo correo ---

def test_registro_simultaneo_con_el_mismo_correo_es_400_y_no_500(client):
    correo = "disputado@example.com"
    disparado = []

    def otra_peticion_registra_el_correo(conn, cursor, statement, params, context, executemany):
        # Doble envío del formulario de registro: la otra petición confirma su usuario entre
        # la comprobación de "Email already exists" y el INSERT (el hash tarda); el índice único
        # rechazaba el INSERT con un 500.
        if disparado or not statement.lstrip().upper().startswith("INSERT INTO USERS"):
            return
        disparado.append(statement)
        with Session(engine) as otra:
            otra.add(User(name="Ana", email=correo, password="x"))
            otra.commit()

    event.listen(engine, "before_cursor_execute", otra_peticion_registra_el_correo)
    try:
        response = client.post("/api/auth/register", json={"name": "Ana", "email": correo, "password": PASSWORD})
    finally:
        event.remove(engine, "before_cursor_execute", otra_peticion_registra_el_correo)

    assert disparado, "el registro no llegó a insertar"
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Email already exists"
    # La API sigue respondiendo con normalidad tras el rollback
    otro = client.post("/api/auth/register", json={"name": "Beto", "email": "beto@example.com", "password": PASSWORD})
    assert otro.status_code == 201, otro.text
