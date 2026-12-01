from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, TYPE_CHECKING
from datetime import datetime
from ..core.clock import utcnow

if TYPE_CHECKING:
    from .user import User
    from .project_role import ProjectRole
    from .project import Project

class ProjectMemberBase(SQLModel):
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE")
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE")
    project_role_id: int = Field(foreign_key="project_roles.id", ondelete="RESTRICT")

class ProjectMember(ProjectMemberBase, table=True):
    __tablename__ = "project_members"
    # Un usuario es miembro de un proyecto una sola vez: dos altas simultáneas pasaban la
    # comprobación de la ruta y dejaban filas repetidas (ver core.database.upgrade_schema)
    __table_args__ = (UniqueConstraint("project_id", "user_id", name="uq_project_members_project_user"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime)
    
    # Relationships
    project: Optional["Project"] = Relationship()
    user: Optional["User"] = Relationship()
    project_role: Optional["ProjectRole"] = Relationship(back_populates="project_members")

class ProjectMemberCreate(ProjectMemberBase):
    pass

class ProjectMemberUpdate(SQLModel):
    project_role_id: int

class ProjectMemberResponse(SQLModel):
    id: int
    project_id: int
    user_id: int
    project_role_id: int
    created_at: datetime
    # Include related data
    project_name: Optional[str] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    role_name: Optional[str] = None
    role_description: Optional[str] = None
