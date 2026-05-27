from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.organization.models import AgentStatus, TeamType


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    mission: str = ""


class OrganizationRead(OrganizationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class DepartmentCreate(BaseModel):
    organization_id: str
    name: str = Field(min_length=1, max_length=160)
    mission: str = ""
    description: str = ""


class DepartmentRead(DepartmentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class TeamCreate(BaseModel):
    department_id: str
    name: str = Field(min_length=1, max_length=160)
    objective: str = ""
    team_type: TeamType


class TeamRead(TeamCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class RoleCreate(BaseModel):
    organization_id: str
    name: str = Field(min_length=1, max_length=160)
    description: str = ""


class RoleRead(RoleCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class AgentCreate(BaseModel):
    team_id: str
    role_id: str
    model_id: Optional[str] = None
    name: str = Field(min_length=1, max_length=160)
    initial_prompt: str = ""


class AgentModelUpdate(BaseModel):
    model_id: Optional[str] = None


class AgentRead(AgentCreate):
    id: str
    status: AgentStatus
    role_name: str
    model_name: str


class SupervisorEdgeCreate(BaseModel):
    supervisor_agent_id: str
    subordinate_agent_id: str


class SupervisorEdgeRead(SupervisorEdgeCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class OrganizationTree(BaseModel):
    organization: OrganizationRead
    departments: list[dict]
    supervisor_edges: list[SupervisorEdgeRead]
