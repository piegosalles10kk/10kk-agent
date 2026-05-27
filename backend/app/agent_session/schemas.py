from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class AgentSessionCreate(BaseModel):
    topic: str
    goal: str
    context: Optional[str] = None
    agent_ids: list[str]
    organization_id: Optional[str] = None
    pipeline_stage_id: Optional[str] = None
    max_rounds: int = 5


class AgentSessionMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    sender_agent_id: Optional[str]
    sender_label: str
    content: str
    round_number: int
    created_at: datetime


class AgentSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    topic: str
    goal: str
    context: Optional[str]
    status: str
    consensus_summary: Optional[str]
    organization_id: Optional[str]
    pipeline_stage_id: Optional[str]
    max_rounds: int
    created_at: datetime
    updated_at: datetime
    messages: list[AgentSessionMessageRead] = []


class AgentSessionRunRequest(BaseModel):
    session_id: str
