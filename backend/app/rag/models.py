import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RepositoryType(str, enum.Enum):
    local_folder = "local_folder"
    git_repo = "git_repo"
    document_set = "document_set"


class IndexingStatus(str, enum.Enum):
    pending = "pending"
    indexing = "indexing"
    completed = "completed"
    failed = "failed"


class EmbeddingJobStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"

class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String, nullable=False)
    repo_type: Mapped[RepositoryType] = mapped_column(Enum(RepositoryType), default=RepositoryType.local_folder)
    path: Mapped[str] = mapped_column(String, nullable=False)
    
    organization_id: Mapped[str] = mapped_column(String, ForeignKey("organizations.id"), nullable=True)
    
    last_indexed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    documents = relationship("RAGDocument", back_populates="repository")

class RAGDocument(Base):
    __tablename__ = "rag_documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id: Mapped[str] = mapped_column(String, ForeignKey("repositories.id"))
    
    filename: Mapped[str] = mapped_column(String, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=True)
    
    status: Mapped[IndexingStatus] = mapped_column(Enum(IndexingStatus), default=IndexingStatus.pending)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    repository = relationship("Repository", back_populates="documents")
    chunks = relationship("RAGChunk", back_populates="document")

class RAGChunk(Base):
    __tablename__ = "rag_chunks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    document_id: Mapped[str] = mapped_column(String, ForeignKey("rag_documents.id"))
    
    text_content: Mapped[str] = mapped_column(Text, nullable=False)
    vector_id: Mapped[str] = mapped_column(String, nullable=True) # Reference to Qdrant UUID
    
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=True)
    
    document = relationship("RAGDocument", back_populates="chunks")

class RAGRetrieval(Base):
    __tablename__ = "rag_retrievals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("agent_runs.id"), nullable=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    results_json: Mapped[dict] = mapped_column(JSON, nullable=True)
    top_k: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    score_threshold: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class RAGIndex(Base):
    __tablename__ = "rag_indexes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id: Mapped[str] = mapped_column(String(36), ForeignKey("repositories.id"), nullable=False)
    collection_name: Mapped[str] = mapped_column(String(160), nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(160), default="text-embedding-ada-002", nullable=False)
    vector_size: Mapped[int] = mapped_column(Integer, default=1536, nullable=False)
    document_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[IndexingStatus] = mapped_column(Enum(IndexingStatus), default=IndexingStatus.pending, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_synced_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class EmbeddingJob(Base):
    __tablename__ = "embedding_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id: Mapped[str] = mapped_column(String(36), ForeignKey("repositories.id"), nullable=False)
    rag_index_id: Mapped[str] = mapped_column(String(36), ForeignKey("rag_indexes.id"), nullable=True)
    status: Mapped[EmbeddingJobStatus] = mapped_column(Enum(EmbeddingJobStatus), default=EmbeddingJobStatus.queued, nullable=False)
    documents_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    documents_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunks_created: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
