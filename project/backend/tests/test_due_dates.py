"""Fechas de vencimiento: reprogramar una tarea atrasada y fechas en el borde del rango."""
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.clock import utcnow
from app.main import app


def _overdue_task(owner, project, **extra):
    past = (utcnow() - timedelta(days=1)).isoformat()
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Informe",
                                           "due_date": past, **extra}).json()
    owner.get(f"/api/tasks/project/{project['id']}")  # la automatización corre al leer
    assert owner.get(f"/api/tasks/{task['id']}").json()["status"] == "overdue"
    return task


def test_rescheduling_an_overdue_task_takes_it_out_of_overdue(owner, collaborator, project, membership):
    task = _overdue_task(owner, project, assigned_to=collaborator.id)

    future = (utcnow() + timedelta(days=10)).isoformat()
    updated = owner.put(f"/api/tasks/{task['id']}", json={"due_date": future}).json()

    assert updated["status"] == "pending"
    assert collaborator.get("/api/dashboard/summary").json()["tasks"]["by_status"]["overdue"] == 0


def test_rescheduling_from_the_edit_form_takes_it_out_of_overdue(owner, project):
    task = _overdue_task(owner, project)
    # El formulario del dueño (ProyectoDetalle.jsx) reenvía todo, status="overdue" incluido.
    form = {"title": "Informe", "description": None, "status": "overdue", "assigned_to": None,
            "due_date": (utcnow() + timedelta(days=10)).date().isoformat()}

    assert owner.put(f"/api/tasks/{task['id']}", json=form).json()["status"] == "pending"


def test_clearing_the_due_date_takes_it_out_of_overdue(owner, project):
    task = _overdue_task(owner, project)

    assert owner.put(f"/api/tasks/{task['id']}", json={"due_date": None}).json()["status"] == "pending"


def test_a_task_still_in_the_past_stays_overdue(owner, project):
    task = _overdue_task(owner, project)
    other_past = (utcnow() - timedelta(days=3)).isoformat()

    assert owner.put(f"/api/tasks/{task['id']}", json={"due_date": other_past}).json()["status"] == "overdue"


def test_due_dates_at_the_edge_of_the_range_are_422_not_500(owner, project):
    raw = TestClient(app, raise_server_exceptions=False)
    created = raw.post("/api/tasks/", headers=owner.headers, json={
        "project_id": project["id"], "title": "Sin fecha real", "due_date": "9999-12-31T23:59:59-05:00"})
    assert created.status_code == 422, created.text

    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Otra"}).json()
    updated = raw.put(f"/api/tasks/{task['id']}", headers=owner.headers,
                      json={"due_date": "0001-01-01T00:00:00+01:00"})
    assert updated.status_code == 422, updated.text
