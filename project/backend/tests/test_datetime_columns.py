"""Las fechas se guardan en UTC *sin zona horaria* (ver app/core/clock.py).

SQLModel 0.0.50 mapea `datetime` a un tipo con zona por defecto y SQLAlchemy 2.1 rechaza entonces las
fechas sin zona ("Datetime values must have timezone information"): el registro daba 500. Esta prueba
fija el tipo de columna para que no dependa de la versión de las librerías.
"""
from sqlalchemy import DateTime

from app.models.client import Client
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.task import Task
from app.models.user import User

COLUMNAS_DE_FECHA = [
    (User, ["created_at", "updated_at"]),
    (Client, ["created_at", "updated_at"]),
    (Project, ["created_at", "updated_at"]),
    (ProjectMember, ["created_at"]),
    (Task, ["created_at", "due_date"]),
]


def test_las_columnas_de_fecha_son_datetime_sin_zona():
    for modelo, columnas in COLUMNAS_DE_FECHA:
        for nombre in columnas:
            tipo = modelo.__table__.c[nombre].type
            assert isinstance(tipo, DateTime), f"{modelo.__name__}.{nombre}"
            assert tipo.timezone is False, f"{modelo.__name__}.{nombre} no debe llevar zona"
