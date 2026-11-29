from sqlmodel import SQLModel, Field, Relationship
from pydantic import field_validator
from typing import Optional, List, TYPE_CHECKING

if TYPE_CHECKING:
    from .project import Project
    from .project_member import ProjectMember

def _clean_name(v: Optional[str]) -> Optional[str]:
    if v is None:
        return v
    if len(v.strip()) == 0:
        raise ValueError("El nombre del rol no puede estar vacío")
    return v.strip()


class ProjectRoleBase(SQLModel):
    name: str = Field(max_length=50, index=True)
    description: Optional[str] = Field(default=None, max_length=150)
    project_id: int = Field(foreign_key="projects.id", ondelete="CASCADE")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        return _clean_name(v)

class ProjectRole(ProjectRoleBase, table=True):
    __tablename__ = "project_roles"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    
    # Relationships
    project: Optional["Project"] = Relationship()
    project_members: List["ProjectMember"] = Relationship(back_populates="project_role")

class ProjectRoleCreate(ProjectRoleBase):
    pass

class ProjectRoleUpdate(SQLModel):
    name: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = Field(default=None, max_length=150)

    @field_validator("name", mode="before")
    @classmethod
    def reject_null(cls, v):
        # Campo obligatorio en la tabla: null explícito es un error de entrada (422), no un 500.
        if v is None:
            raise ValueError("no puede ser nulo; omite el campo para dejarlo igual")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        return _clean_name(v)

class ProjectRoleResponse(SQLModel):
    id: int
    name: str
    description: Optional[str] = None
    project_id: int
    # Include related data
    project_name: Optional[str] = None
