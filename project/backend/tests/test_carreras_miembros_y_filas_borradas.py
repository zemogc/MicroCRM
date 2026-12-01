"""Peticiones simultáneas sobre miembros y tareas.

- Dos altas del mismo miembro a la vez (doble clic, dos pestañas) creaban dos filas: el proyecto
  salía repetido, el dashboard contaba dos colaboraciones y al retirarlo seguía teniendo acceso.
- Asignar una tarea o agregar como miembro a alguien que borra su cuenta en ese momento daba 500
  (la clave foránea rechaza la fila) en vez del 400 de un usuario que no existe.
- Cambiar una tarea que otra persona acaba de borrar (el colaborador la mueve en el Kanban
  mientras el dueño la elimina) daba 500 en vez de 404.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlmodel import Session, select

from app.core.cascade import delete_user_tree
from app.core.database import engine
from app.main import app
from app.models.project_member import ProjectMember
from app.models.task import Task
from app.models.user import User
from tests.conftest import ApiUser


@pytest.fixture
def api():
    """Cliente que devuelve los 500 como respuesta en vez de relanzar la excepción"""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _antes_de(sentencia, accion):
    """Ejecuta `accion` (otra petición que confirma su cambio) justo antes de la sentencia indicada"""
    disparado = []

    def hook(conn, cursor, statement, params, context, executemany):
        if disparado or not statement.lstrip().upper().startswith(sentencia):
            return
        disparado.append(statement)
        accion()

    return hook, disparado


def _con_carrera(sentencia, accion, peticion):
    hook, disparado = _antes_de(sentencia, accion)
    event.listen(engine, "before_cursor_execute", hook)
    try:
        response = peticion()
    finally:
        event.remove(engine, "before_cursor_execute", hook)
    assert disparado, f"la petición no llegó a ejecutar {sentencia}"
    return response


def _borrar_cuenta(user_id):
    with Session(engine) as otra:
        delete_user_tree(otra, otra.get(User, user_id))
        otra.commit()


@pytest.fixture
def equipo(api):
    dueno, colaborador = ApiUser(api, "Dueno"), ApiUser(api, "Colaborador")
    proyecto = dueno.post("/api/projects/", json={"name": "Portal"}).json()
    roles = dueno.get(f"/api/project-roles/project/{proyecto['id']}").json()
    return dueno, colaborador, proyecto, roles[0]["id"]


# --- Alta duplicada de un miembro ---

def test_dos_altas_simultaneas_del_mismo_miembro_dejan_una_sola_fila(equipo):
    dueno, colaborador, proyecto, rol = equipo
    alta = {"project_id": proyecto["id"], "user_id": colaborador.id, "project_role_id": rol}

    def la_otra_alta_confirma_primero():
        with Session(engine) as otra:
            otra.add(ProjectMember(**alta))
            otra.commit()

    response = _con_carrera("INSERT INTO PROJECT_MEMBERS", la_otra_alta_confirma_primero,
                            lambda: dueno.post("/api/project-members/", json=alta))

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "User is already a member of this project"
    with Session(engine) as session:
        filas = session.exec(select(ProjectMember).where(ProjectMember.user_id == colaborador.id)).all()
    assert len(filas) == 1

    # Retirarlo le quita el acceso: no queda una segunda fila que lo mantenga dentro
    assert dueno.delete(f"/api/project-members/{filas[0].id}").status_code == 204
    assert colaborador.get(f"/api/projects/{proyecto['id']}").status_code == 404


def test_upgrade_agrega_el_indice_unico_a_una_tabla_antigua_sin_duplicados(tmp_path, monkeypatch):
    import app.core.database as database

    antigua = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with antigua.begin() as connection:
        connection.execute(text("CREATE TABLE project_members (id INTEGER PRIMARY KEY, project_id INTEGER, "
                                "user_id INTEGER, project_role_id INTEGER)"))
        connection.execute(text("INSERT INTO project_members VALUES (1, 1, 2, 1), (2, 1, 3, 1)"))

    monkeypatch.setattr(database, "engine", antigua)
    database.upgrade_schema()
    database.upgrade_schema()  # idempotente

    indices = {i["name"]: i for i in inspect(antigua).get_indexes("project_members")}
    assert indices["uq_project_members_project_user"]["unique"]
    with antigua.begin() as connection, pytest.raises(Exception):
        connection.execute(text("INSERT INTO project_members VALUES (3, 1, 2, 1)"))


def test_upgrade_no_borra_ni_falla_si_ya_hay_duplicados(tmp_path, monkeypatch):
    import app.core.database as database

    antigua = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with antigua.begin() as connection:
        connection.execute(text("CREATE TABLE project_members (id INTEGER PRIMARY KEY, project_id INTEGER, "
                                "user_id INTEGER, project_role_id INTEGER)"))
        connection.execute(text("INSERT INTO project_members VALUES (1, 1, 2, 1), (2, 1, 2, 1)"))

    monkeypatch.setattr(database, "engine", antigua)
    database.upgrade_schema()

    assert "uq_project_members_project_user" not in {i["name"] for i in inspect(antigua).get_indexes("project_members")}
    with antigua.connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM project_members")).scalar() == 2


# --- El usuario borra su cuenta mientras lo asignan o lo agregan ---

def test_asignar_una_tarea_a_quien_borra_su_cuenta_a_la_vez_es_400_y_no_500(equipo):
    dueno, colaborador, proyecto, rol = equipo
    dueno.post("/api/project-members/", json={"project_id": proyecto["id"], "user_id": colaborador.id,
                                              "project_role_id": rol})

    response = _con_carrera("INSERT INTO TASKS", lambda: _borrar_cuenta(colaborador.id),
                            lambda: dueno.post("/api/tasks/", json={"project_id": proyecto["id"], "title": "Login",
                                                                    "assigned_to": colaborador.id}))

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "assigned_to user does not exist"
    assert dueno.get(f"/api/tasks/project/{proyecto['id']}").json() == []


def test_reasignar_una_tarea_a_quien_borra_su_cuenta_a_la_vez_es_400_y_no_500(equipo):
    dueno, colaborador, proyecto, rol = equipo
    dueno.post("/api/project-members/", json={"project_id": proyecto["id"], "user_id": colaborador.id,
                                              "project_role_id": rol})
    tarea = dueno.post("/api/tasks/", json={"project_id": proyecto["id"], "title": "Login"}).json()

    response = _con_carrera("UPDATE TASKS", lambda: _borrar_cuenta(colaborador.id),
                            lambda: dueno.put(f"/api/tasks/{tarea['id']}", json={"assigned_to": colaborador.id}))

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "assigned_to user does not exist"
    assert dueno.get(f"/api/tasks/{tarea['id']}").json()["assigned_to"] is None


def test_agregar_como_miembro_a_quien_borra_su_cuenta_a_la_vez_es_400_y_no_500(equipo):
    dueno, colaborador, proyecto, rol = equipo

    response = _con_carrera("INSERT INTO PROJECT_MEMBERS", lambda: _borrar_cuenta(colaborador.id),
                            lambda: dueno.post("/api/project-members/", json={
                                "project_id": proyecto["id"], "user_id": colaborador.id, "project_role_id": rol}))

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "user_id does not exist"


# --- Cambiar una fila que otra petición acaba de borrar ---

def test_mover_una_tarea_que_el_dueno_acaba_de_borrar_es_404_y_no_500(equipo):
    dueno, colaborador, proyecto, rol = equipo
    dueno.post("/api/project-members/", json={"project_id": proyecto["id"], "user_id": colaborador.id,
                                              "project_role_id": rol})
    tarea = dueno.post("/api/tasks/", json={"project_id": proyecto["id"], "title": "Login",
                                            "assigned_to": colaborador.id}).json()

    def el_dueno_la_borra():
        with Session(engine) as otra:
            otra.delete(otra.get(Task, tarea["id"]))
            otra.commit()

    response = _con_carrera("UPDATE TASKS", el_dueno_la_borra,
                            lambda: colaborador.put(f"/api/tasks/{tarea['id']}", json={"status": "in_progress"}))

    assert response.status_code == 404, response.text


def test_editar_un_cliente_borrado_desde_otra_pestana_es_404_y_no_500(api):
    usuario = ApiUser(api, "Ana")
    cliente = usuario.post("/api/clients/", json={"name": "Acme"}).json()

    def otra_pestana_lo_borra():
        with engine.begin() as otra:
            otra.execute(text("DELETE FROM clients WHERE id = :id"), {"id": cliente["id"]})

    response = _con_carrera("UPDATE CLIENTS", otra_pestana_lo_borra,
                            lambda: usuario.put(f"/api/clients/{cliente['id']}", json={"name": "Acme S.A."}))

    assert response.status_code == 404, response.text
