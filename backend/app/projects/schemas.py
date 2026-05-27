from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    local_path: Optional[str] = None
    organization_id: Optional[str] = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str]
    local_path: Optional[str]
    organization_id: Optional[str]
    repository_id: Optional[str]
    created_at: datetime
    updated_at: datetime


class FileNode(BaseModel):
    name: str
    path: str
    type: str  # "file" or "dir"
    size: Optional[int] = None
    children: list["FileNode"] = []


class KBQueryRequest(BaseModel):
    query: str
    top_k: int = 5
    score_threshold: float = 0.0


class KBDocumentCreate(BaseModel):
    title: str
    content: str
