from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict
from app.rag.models import EmbeddingJobStatus, IndexingStatus, RepositoryType


class RepositoryCreate(BaseModel):
    name: str
    repo_type: RepositoryType = RepositoryType.local_folder
    path: str
    organization_id: Optional[str] = None


class RepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    repo_type: RepositoryType
    path: str
    organization_id: Optional[str]
    last_indexed_at: Optional[datetime]
    created_at: datetime


class RAGDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repository_id: str
    filename: str
    content_hash: Optional[str]
    status: IndexingStatus
    created_at: datetime


class RAGIndexCreate(BaseModel):
    repository_id: str
    collection_name: str
    embedding_model: str = "text-embedding-ada-002"
    vector_size: int = 1536


class RAGIndexResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repository_id: str
    collection_name: str
    embedding_model: str
    vector_size: int
    document_count: int
    chunk_count: int
    status: IndexingStatus
    is_active: bool
    last_synced_at: Optional[datetime]
    created_at: datetime


class EmbeddingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    repository_id: str
    rag_index_id: Optional[str]
    status: EmbeddingJobStatus
    documents_total: int
    documents_processed: int
    chunks_created: int
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime


class RAGRetrievalCreate(BaseModel):
    query: str
    repository_id: Optional[str] = None
    top_k: int = 5
    score_threshold: float = 0.0


class RAGRetrievalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    query: str
    results: List[Dict[str, Any]]
    created_at: datetime
