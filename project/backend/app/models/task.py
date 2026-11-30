from sqlalchemy import DateTime
from sqlmodel import SQLModel, Field
from pydantic import field_validator
from typing import Optional
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo
import re
from ..core.clock import utcnow
from ..core.settings import get_settings

# Kanban flow: pending -> in_progress -> in_review -> completed
# 'overdue' is set automatically when due_date passes; 'cancelled' closes the task
TASK_STATUSES = ["pending", "in_progress", "overdue", "in_review", "completed", "cancelled"]


def _validate_status(v: Optional[str]) -> Optional[str]:
    if v is not None and v not in TASK_STATUSES:
        raise ValueError(f"El estado debe ser uno de: {', '.join(TASK_STATUSES)}")
    return v


def _clean_title(v: Optional[str]) -> Optional[str]:
    if v is None:
        return v
    if len(v.strip()) == 0:
        raise ValueError("El título de la tarea no puede estar vacío")
    return v.strip()


_DATE_ONLY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _date_only_to_end_of_day(v):
    """Una fecha sin hora ("2026-12-01") vence al terminar ese día en la zona de la app.

    Pydantic la tomaba como medianoche UTC: en Bogotá la tarea pasaba a atrasada a las 19:00
    del día anterior, antes de empezar el día en que vence (y la web la mostraba un día antes).
    """
    if isinstance(v, str) and _DATE_ONLY.fullmatch(v.strip()):
        v = date.fromisoformat(v.strip())  # "2026-02-30" -> ValueError -> 422
    if isinstance(v, date) and not isinstance(v, datetime):
        return datetime.combine(v, time(23, 59, 59), tzinfo=ZoneInfo(get_settings().app_timezone))
    return v


def _to_utc_naive(v: Optional[datetime]) -> Optional[datetime]:
    """Fechas con zona horaria se pasan a UTC sin zona, como se guardan (ver core.clock).

    Sin esto, "10:00-05:00" quedaba guardado como 10:00 UTC y la tarea vencía 5 horas antes.
    Las fracciones de segundo se descartan: la columna DATETIME de MySQL no las guarda y las
    redondea, así que 23:59:59.999 quedaba en las 00:00:00 del día siguiente (y en el último
    segundo del año 9999 pasaba al año 10000, que MySQL rechaza con un 500).
    """
    if v is None:
        return v
    v = v.replace(microsecond=0)
    if v.tzinfo is not None:
        try:
            return v.astimezone(timezone.utc).replace(tzinfo=None)
        except OverflowError:
            # p. ej. 9999-12-31T23:59:59-05:00: en UTC pasa del año 9999. Pydantic solo
            # convierte ValueError en 422; un OverflowError llegaba como 500.
            raise ValueError("La fecha de vencimiento está fuera de rango") from None
    return v


class TaskBase(SQLModel):
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE")
    title: str = Field(max_length=150)
    description: Optional[str] = Field(default=None, max_length=150)
    status: str = Field(default="pending", max_length=50)
    assigned_to: Optional[int] = Field(default=None, foreign_key="users.id", ondelete="SET NULL")
    due_date: Optional[datetime] = Field(default=None, sa_type=DateTime)

    @field_validator("title")
    @classmethod
    def validate_title(cls, v):
        return _clean_title(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        return _validate_status(v)

    @field_validator("due_date", mode="before")
    @classmethod
    def date_only_due_date(cls, v):
        return _date_only_to_end_of_day(v)

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v):
        return _to_utc_naive(v)

class Task(TaskBase, table=True):
    __tablename__ = "tasks"

    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime)


class TaskCreate(TaskBase):
    pass

class TaskUpdate(SQLModel):
    title: Optional[str] = Field(default=None, max_length=150)
    description: Optional[str] = Field(default=None, max_length=150)
    status: Optional[str] = Field(default=None, max_length=50)
    assigned_to: Optional[int] = None
    due_date: Optional[datetime] = None

    @field_validator("title", "status", mode="before")
    @classmethod
    def reject_null(cls, v):
        # Campo obligatorio en la tabla: null explícito es un error de entrada (422), no un 500.
        if v is None:
            raise ValueError("no puede ser nulo; omite el campo para dejarlo igual")
        return v

    @field_validator("title")
    @classmethod
    def validate_title(cls, v):
        return _clean_title(v)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        return _validate_status(v)

    @field_validator("due_date", mode="before")
    @classmethod
    def date_only_due_date(cls, v):
        return _date_only_to_end_of_day(v)

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, v):
        return _to_utc_naive(v)

class TaskResponse(SQLModel):
    id: int
    project_id: int
    title: str
    description: Optional[str] = None
    status: str
    assigned_to: Optional[int] = None
    created_at: datetime
    due_date: Optional[datetime] = None
    # Include related information
    project_name: Optional[str] = None
    project_description: Optional[str] = None
    assigned_to_name: Optional[str] = None
    assigned_to_email: Optional[str] = None
