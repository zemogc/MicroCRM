"""Programador de tareas vencidas: arranque idempotente, parada y tolerancia a errores."""
import asyncio
import threading
from datetime import timedelta

from app.core import scheduler as scheduler_mod
from app.core.clock import utcnow
from app.core.scheduler import TaskScheduler


def _fake_update(monkeypatch, fail_first=0, wanted=3):
    """Sustituye la actualización real; avisa cuando se ha llamado `wanted` veces."""
    calls = []
    done = threading.Event()

    def update():
        calls.append(1)
        if len(calls) >= wanted:
            done.set()
        if len(calls) <= fail_first:
            raise RuntimeError("base de datos caída")
        return 1

    monkeypatch.setattr(scheduler_mod, "_run_overdue_update", update)
    monkeypatch.setattr(scheduler_mod, "CHECK_INTERVAL_SECONDS", 0.001)
    return calls, done


def _run_until(done):
    async def main():
        s = TaskScheduler()
        await s.start()
        first = s.task
        await s.start()  # un segundo arranque no crea otro bucle
        assert s.task is first
        reached = await asyncio.to_thread(done.wait, 5)
        await s.stop()
        await s.stop()  # parar dos veces no falla
        return s, first, reached

    return asyncio.run(main())


def test_start_is_idempotent_and_stop_cancels_the_loop(monkeypatch):
    calls, done = _fake_update(monkeypatch)
    s, task, reached = _run_until(done)
    assert reached and len(calls) >= 3
    assert not s.running
    assert task.done()


def test_a_failing_update_does_not_stop_the_scheduler(monkeypatch):
    # Una caída puntual de la base no debe matar el bucle: la siguiente vuelta vuelve a intentar
    calls, done = _fake_update(monkeypatch, fail_first=2, wanted=3)
    _, _, reached = _run_until(done)
    assert reached


def test_the_real_update_marks_overdue_tasks(owner, project):
    ayer = (utcnow() - timedelta(days=1)).isoformat()
    task = owner.post("/api/tasks/", json={"project_id": project["id"], "title": "Informe", "due_date": ayer})
    assert scheduler_mod._run_overdue_update() == 1
    assert owner.get(f"/api/tasks/{task.json()['id']}").json()["status"] == "overdue"
