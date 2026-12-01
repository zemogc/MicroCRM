"""Contraseñas con caracteres no codificables, tareas cerradas por el dueño y la automatización de vencidas."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session

from app.core.clock import utcnow
from app.core.database import engine
from app.core.task_automation import update_overdue_tasks
from app.main import app
from app.models.task import Task
from app.models.user import User
from tests.conftest import PASSWORD, ApiUser

JSON = {"Content-Type": "application/json"}


@pytest.fixture
def api():
    """Cliente que devuelve los 500 como respuesta en vez de relanzar la excepción"""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# --- Un sustituto UTF-16 suelto ("\ud800") es JSON válido pero no se puede codificar en UTF-8 ---

def test_login_con_contrasena_no_codificable_es_422_y_no_500(api):
    usuario = ApiUser(api, "Ana")
    body = '{"email": "%s", "password": "Secreta\\ud800"}' % usuario.email
    response = api.post("/api/auth/login", content=body, headers=JSON)
    assert response.status_code == 422, response.text


def test_cambiar_contrasena_con_actual_no_codificable_es_422_y_no_500(api):
    usuario = ApiUser(api, "Ana")
    body = '{"current_password": "\\udc80", "new_password": "Nueva12345"}'
    response = api.post("/api/auth/change-password", content=body, headers={**usuario.headers, **JSON})
    assert response.status_code == 422, response.text
    # La contraseña sigue siendo la de antes
    assert api.post("/api/auth/login", json={"email": usuario.email, "password": PASSWORD}).status_code == 200


# --- Una tarea completada o cancelada por el dueño no la reabre el asignado ---

@pytest.mark.parametrize("cerrada", ["completed", "cancelled"])
@pytest.mark.parametrize("destino", ["pending", "in_progress", "in_review"])
def test_el_asignado_no_reabre_una_tarea_cerrada_por_el_dueno(owner, collaborator, project, membership, cerrada, destino):
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Login",
                                           "assigned_to": collaborator.id}).json()
    assert owner.put(f"/api/tasks/{task['id']}", json={"status": cerrada}).status_code == 200

    response = collaborator.put(f"/api/tasks/{task['id']}", json={"status": destino})

    assert response.status_code == 403, response.text
    assert owner.get(f"/api/tasks/{task['id']}").json()["status"] == cerrada


def test_el_asignado_sigue_moviendo_su_tarea_abierta(owner, collaborator, project, membership):
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Login",
                                           "assigned_to": collaborator.id}).json()
    for status in ("in_progress", "in_review", "in_progress"):
        response = collaborator.put(f"/api/tasks/{task['id']}", json={"status": status})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status


# --- La automatización de vencidas no pisa un cambio hecho mientras corre ---

def test_marcar_vencidas_no_pisa_una_tarea_completada_mientras_corre(owner, project):
    ayer = (utcnow() - timedelta(days=1)).isoformat()
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Informe", "due_date": ayer}).json()
    assert task["status"] == "pending"

    disparado = []

    def el_dueno_la_completa_justo_antes(conn, cursor, statement, params, context, executemany):
        # Otra petición (el dueño aprobando la tarea) confirma su cambio justo antes de que
        # la automatización escriba: el resultado debe ser "completed", no "overdue".
        if disparado or not statement.lstrip().upper().startswith("UPDATE TASKS"):
            return
        disparado.append(statement)
        with Session(engine) as otra:
            otra.get(Task, task["id"]).status = "completed"
            otra.commit()

    event.listen(engine, "before_cursor_execute", el_dueno_la_completa_justo_antes)
    try:
        with Session(engine) as session:
            update_overdue_tasks(session)
    finally:
        event.remove(engine, "before_cursor_execute", el_dueno_la_completa_justo_antes)

    assert disparado, "la automatización no llegó a escribir"
    assert owner.get(f"/api/tasks/{task['id']}").json()["status"] == "completed"


def test_marcar_vencidas_sigue_marcando_solo_pendientes_y_en_progreso(owner, project):
    ayer = (utcnow() - timedelta(days=1)).isoformat()
    ids = {}
    for status in ("pending", "in_progress", "in_review", "completed"):
        ids[status] = owner.post("/api/tasks/", json={"project_id": project["id"], "title": status,
                                                      "status": status, "due_date": ayer}).json()["id"]

    with Session(engine) as session:
        assert update_overdue_tasks(session) == 2

    estados = {s: owner.get(f"/api/tasks/{i}").json()["status"] for s, i in ids.items()}
    assert estados == {"pending": "overdue", "in_progress": "overdue",
                       "in_review": "in_review", "completed": "completed"}


# --- Dos peticiones que toman el mismo correo a la vez: la segunda es 400, no 500 ---

def _otra_peticion_toma_el_correo_justo_antes(sentencia, correo):
    """Antes de la sentencia indicada, otra petición confirma un usuario con ese correo.

    Las rutas de usuarios son síncronas (corren en paralelo en el pool de hilos) y entre la
    comprobación de "Email already exists" y el commit hay una ventana (el hash, en el alta).
    """
    disparado = []

    def hook(conn, cursor, statement, params, context, executemany):
        if disparado or not statement.lstrip().upper().startswith(sentencia):
            return
        disparado.append(statement)
        with Session(engine) as otra:
            otra.add(User(name="Rival", email=correo, password="x"))
            otra.commit()

    return hook, disparado


@pytest.mark.parametrize("accion", ["crear", "cambiar"])
def test_correo_tomado_entre_la_comprobacion_y_el_commit_es_400_y_no_500(api, accion):
    usuario = ApiUser(api, "Ana")
    correo = "disputado@example.com"
    if accion == "crear":
        sentencia, hacer = "INSERT INTO USERS", lambda: usuario.post(
            "/api/users/", json={"name": "Beto", "email": correo, "password": PASSWORD})
    else:
        sentencia, hacer = "UPDATE USERS", lambda: usuario.put(f"/api/users/{usuario.id}", json={"email": correo})

    hook, disparado = _otra_peticion_toma_el_correo_justo_antes(sentencia, correo)
    event.listen(engine, "before_cursor_execute", hook)
    try:
        response = hacer()
    finally:
        event.remove(engine, "before_cursor_execute", hook)

    assert disparado
    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Email already exists"
    # La petición fallida no dejó la sesión rota: el usuario sigue operando con su correo
    assert usuario.get("/api/auth/me").json()["email"] == usuario.email
