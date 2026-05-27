from pydantic import BaseModel, ConfigDict, Field

from app.chat.models import ChatMessageSender, ChatThreadType, TrainingMessageSender


class ChatThreadCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    thread_type: ChatThreadType = ChatThreadType.operational
    target_agent_id: str | None = None
    target_team_id: str | None = None


class ChatThreadRead(ChatThreadCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class ChatMessageCreate(BaseModel):
    sender_type: ChatMessageSender = ChatMessageSender.user
    sender_agent_id: str | None = None
    content: str = Field(min_length=1)


class ChatMessageRead(ChatMessageCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    thread_id: str
    tokens_used: int | None = None


class TrainingSessionCreate(BaseModel):
    created_by_agent_id: str | None = None


class TrainingSessionRead(TrainingSessionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    status: str


class TrainingMessageCreate(BaseModel):
    sender_type: TrainingMessageSender = TrainingMessageSender.user
    content: str = Field(min_length=1)


class TrainingMessageRead(TrainingMessageCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str


class PromptVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    version: int
    content: str
    source_session_id: str


class InstructionMemoryUpdate(BaseModel):
    content: str = Field(min_length=1)
