from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.llm.models import LLMModel
from app.organization.models import (
    Agent,
    AgentProfile,
    AgentSupervisorEdge,
    Department,
    Organization,
    Role,
    Team,
)
from app.organization.schemas import (
    AgentCreate,
    AgentModelUpdate,
    AgentRead,
    DepartmentCreate,
    DepartmentRead,
    OrganizationCreate,
    OrganizationRead,
    OrganizationTree,
    RoleCreate,
    RoleRead,
    SupervisorEdgeCreate,
    SupervisorEdgeRead,
    TeamCreate,
    TeamRead,
)

router = APIRouter(prefix="/api", tags=["organization"])


def require(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


def agent_to_read(agent: Agent) -> AgentRead:
    return AgentRead(
        id=agent.id,
        team_id=agent.team_id,
        role_id=agent.role_id,
        model_id=agent.model_id,
        name=agent.name,
        initial_prompt=agent.initial_prompt,
        status=agent.status,
        role_name=agent.role.name,
        model_name=agent.profile.summary if agent.profile and agent.profile.summary else (agent.model_id or ""),
    )


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(db: Session = Depends(get_db)):
    return db.scalars(select(Organization).order_by(Organization.created_at)).all()


@router.post("/organizations", response_model=OrganizationRead, status_code=201)
def create_organization(payload: OrganizationCreate, db: Session = Depends(get_db)):
    organization = Organization(name=payload.name, mission=payload.mission)
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization


@router.get("/departments", response_model=list[DepartmentRead])
def list_departments(db: Session = Depends(get_db)):
    return db.scalars(select(Department).order_by(Department.created_at)).all()


@router.post("/departments", response_model=DepartmentRead, status_code=201)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    department = Department(**payload.model_dump())
    db.add(department)
    db.commit()
    db.refresh(department)
    return department


@router.get("/teams", response_model=list[TeamRead])
def list_teams(db: Session = Depends(get_db)):
    return db.scalars(select(Team).order_by(Team.created_at)).all()


@router.post("/teams", response_model=TeamRead, status_code=201)
def create_team(payload: TeamCreate, db: Session = Depends(get_db)):
    require(db, Department, payload.department_id, "Department")
    team = Team(**payload.model_dump())
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.get("/roles", response_model=list[RoleRead])
def list_roles(db: Session = Depends(get_db)):
    return db.scalars(select(Role).order_by(Role.created_at)).all()


@router.post("/roles", response_model=RoleRead, status_code=201)
def create_role(payload: RoleCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    role = Role(**payload.model_dump())
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


@router.get("/agents", response_model=list[AgentRead])
def list_agents(db: Session = Depends(get_db)):
    agents = db.scalars(select(Agent).order_by(Agent.created_at)).all()
    return [agent_to_read(agent) for agent in agents]


@router.post("/agents", response_model=AgentRead, status_code=201)
def create_agent(payload: AgentCreate, db: Session = Depends(get_db)):
    team = require(db, Team, payload.team_id, "Team")
    role = require(db, Role, payload.role_id, "Role")
    model = require(db, LLMModel, payload.model_id, "LLM Model") if payload.model_id else None
    if role.organization_id != team.department.organization_id:
        raise HTTPException(status_code=400, detail="Role must belong to the same organization")
    if model and (not model.is_available or not model.is_enabled):
        raise HTTPException(status_code=400, detail="Agent requires an enabled available model")
    agent = Agent(**payload.model_dump())
    db.add(agent)
    db.flush()
    db.add(AgentProfile(agent_id=agent.id, summary=model.model_name if model else ""))
    db.commit()
    db.refresh(agent)
    return agent_to_read(agent)


@router.patch("/agents/{agent_id}/model", response_model=AgentRead)
def update_agent_model(agent_id: str, payload: AgentModelUpdate, db: Session = Depends(get_db)):
    agent = require(db, Agent, agent_id, "Agent")
    if payload.model_id:
        model = require(db, LLMModel, payload.model_id, "LLM Model")
        if not model.is_available or not model.is_enabled:
            raise HTTPException(status_code=400, detail="Agent requires an enabled available model")
    agent.model_id = payload.model_id
    db.commit()
    db.refresh(agent)
    return agent_to_read(agent)


@router.post("/agents/supervisor-edges", response_model=SupervisorEdgeRead, status_code=201)
def create_supervisor_edge(payload: SupervisorEdgeCreate, db: Session = Depends(get_db)):
    if payload.supervisor_agent_id == payload.subordinate_agent_id:
        raise HTTPException(status_code=400, detail="Agent cannot supervise itself")
    require(db, Agent, payload.supervisor_agent_id, "Supervisor agent")
    require(db, Agent, payload.subordinate_agent_id, "Subordinate agent")
    edge = AgentSupervisorEdge(**payload.model_dump())
    db.add(edge)
    db.commit()
    db.refresh(edge)
    return edge


@router.get("/organizations/{organization_id}/tree", response_model=OrganizationTree)
def get_organization_tree(organization_id: str, db: Session = Depends(get_db)):
    organization = require(db, Organization, organization_id, "Organization")
    departments = []
    for department in organization.departments:
        departments.append(
            {
                "id": department.id,
                "name": department.name,
                "mission": department.mission,
                "teams": [
                    {
                        "id": team.id,
                        "name": team.name,
                        "team_type": team.team_type,
                        "agents": [
                            {
                                "id": agent.id,
                                "name": agent.name,
                                "role": agent.role.name,
                                "status": agent.status,
                            }
                            for agent in team.agents
                        ],
                    }
                    for team in department.teams
                ],
            }
        )
    organization_agent_ids = {
        agent.id
        for department in organization.departments
        for team in department.teams
        for agent in team.agents
    }
    edges = [
        edge
        for edge in db.scalars(select(AgentSupervisorEdge)).all()
        if edge.supervisor_agent_id in organization_agent_ids and edge.subordinate_agent_id in organization_agent_ids
    ]
    return OrganizationTree(
        organization=organization,
        departments=departments,
        supervisor_edges=edges,
    )
