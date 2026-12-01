"""
Task Automation Module
=====================
Handles automatic task status updates based on business rules.
"""

from sqlmodel import Session, select, func, update
from ..models.task import Task
from .clock import utcnow

# ONLY pending and in_progress tasks can be automatically marked as overdue.
# Tasks in 'in_review', 'completed', 'cancelled', or already 'overdue' are left as they are.
AUTO_OVERDUE_STATUSES = ["pending", "in_progress"]


def _overdue_filter():
    return (
        Task.due_date.is_not(None),  # Has due date
        Task.due_date < utcnow(),  # Due date has passed
        Task.status.in_(AUTO_OVERDUE_STATUSES),
    )


def _scoped(statement, project_ids):
    """Limita la consulta a los proyectos dados (subconsulta de ids) cuando se indican."""
    return statement if project_ids is None else statement.where(Task.project_id.in_(project_ids))


def update_overdue_tasks(session: Session, project_ids=None) -> int:
    """
    Update tasks to 'overdue' status if their due_date has passed
    and they are ONLY in 'pending' or 'in_progress' status.

    project_ids: optional subquery of project ids to limit the update to
    (None updates every project, as the scheduler does).

    Returns:
        Number of tasks updated
    """
    # Un solo UPDATE condicional: leer las tareas y escribirlas después pisaba con "overdue" un
    # cambio confirmado entre medias por otra petición (p. ej. el dueño completando la tarea).
    statement = update(Task).where(*_overdue_filter()).values(status="overdue")
    result = session.exec(_scoped(statement, project_ids))
    session.commit()
    return result.rowcount


def get_overdue_tasks_count(session: Session, project_ids=None) -> int:
    """
    Get count of tasks that should be overdue but aren't marked yet.
    ONLY counts tasks in 'pending' or 'in_progress' status.
    project_ids: optional subquery of project ids to limit the count to.
    """
    statement = select(func.count()).select_from(Task).where(*_overdue_filter())
    return session.exec(_scoped(statement, project_ids)).one()
