"""Tareas creadas como atrasadas, fechas de vencimiento sin hora y fracciones de segundo."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.core.clock import utcnow

BOGOTA = ZoneInfo("America/Bogota")


def _create(owner, project, **extra):
    r = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Informe", **extra})
    assert r.status_code == 201, r.text
    return r.json()


# --- "Atrasado" lo asigna la automatización: una tarea nueva sin vencer no nace atrasada ---

@pytest.mark.parametrize("due", [None, "future"])
def test_crear_atrasada_sin_fecha_o_con_fecha_futura_queda_por_hacer(owner, project, due):
    # El formulario del dueño (ProyectoDetalle.jsx) ofrece "Atrasado" al crear una tarea
    due_date = (utcnow() + timedelta(days=7)).isoformat() if due else None
    task = _create(owner, project, status="overdue", due_date=due_date)

    assert task["status"] == "pending"
    assert owner.get("/api/tasks/", params={"status": "overdue"}).json()["total"] == 0


def test_crear_atrasada_con_fecha_vencida_sigue_atrasada(owner, project):
    task = _create(owner, project, status="overdue", due_date=(utcnow() - timedelta(days=1)).isoformat())
    assert task["status"] == "overdue"


# --- Una fecha sin hora vence al final de ese día en la zona del negocio (America/Bogota) ---

def test_fecha_sin_hora_vence_al_final_del_dia_en_bogota(owner, project):
    task = _create(owner, project, due_date="2026-12-01")
    # 2026-12-01 23:59:59 en Bogotá (UTC-5) es 2026-12-02 04:59:59 UTC
    assert task["due_date"] == "2026-12-02T04:59:59"

    moved = owner.put(f"/api/tasks/{task['id']}", json={"due_date": "2027-01-15"})
    assert moved.status_code == 200, moved.text
    assert moved.json()["due_date"] == "2027-01-16T04:59:59"


def test_una_tarea_que_vence_hoy_no_esta_atrasada_antes_de_que_termine_el_dia(owner, collaborator, project, membership):
    hoy_en_bogota = datetime.now(timezone.utc).astimezone(BOGOTA).date().isoformat()
    task = _create(owner, project, due_date=hoy_en_bogota, assigned_to=collaborator.id)

    collaborator.get(f"/api/tasks/user/{collaborator.id}")  # la automatización corre al leer
    assert owner.get(f"/api/tasks/{task['id']}").json()["status"] == "pending"
    assert collaborator.get("/api/dashboard/summary").json()["tasks"]["by_status"]["overdue"] == 0


def test_fecha_sin_hora_invalida_es_422(owner, project):
    r = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "X", "due_date": "2026-02-30"})
    assert r.status_code == 422, r.text


def test_fecha_con_hora_sin_zona_sigue_siendo_utc(owner, project):
    # Sin cambios para quien manda fecha y hora: sin zona se toma como UTC (como lo guarda la API)
    assert _create(owner, project, due_date="2026-12-01T10:00:00")["due_date"] == "2026-12-01T10:00:00"


# --- Las fracciones de segundo se descartan: DATETIME de MySQL las redondea ---

def test_fracciones_de_segundo_no_pasan_al_dia_siguiente(owner, project):
    # Fin de día con milisegundos (idioma común en JS): en MySQL se redondeaba a las 00:00:00
    # del día siguiente y la web mostraba la tarea con un día más.
    task = _create(owner, project, due_date="2026-12-01T23:59:59.999-05:00")
    assert task["due_date"] == "2026-12-02T04:59:59"

    moved = owner.put(f"/api/tasks/{task['id']}", json={"due_date": "9999-12-31T23:59:59.999999"})
    assert moved.status_code == 200, moved.text
    assert moved.json()["due_date"] == "9999-12-31T23:59:59"
