"""El % de avance del dashboard no llega a 100 mientras quede una tarea sin completar."""
from sqlmodel import Session

from app.core.database import engine
from app.models.task import Task


def assign_tasks(project_id, user_id, completed, pending):
    with Session(engine) as session:
        for i in range(completed + pending):
            session.add(Task(
                project_id=project_id, title=f"Tarea {i}", assigned_to=user_id,
                status="completed" if i < completed else "pending",
            ))
        session.commit()


def test_avance_no_muestra_100_con_una_tarea_abierta(owner, project):
    assign_tasks(project["id"], owner.id, completed=199, pending=1)

    tasks = owner.get("/api/dashboard/summary").json()["tasks"]
    assert tasks["assigned"] == 200
    assert tasks["open"] == 1
    assert tasks["completion_rate"] == 99


def test_avance_llega_a_100_solo_con_todas_completadas(owner, project):
    assign_tasks(project["id"], owner.id, completed=3, pending=0)
    assert owner.get("/api/dashboard/summary").json()["tasks"]["completion_rate"] == 100
