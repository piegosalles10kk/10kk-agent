from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.rag.models import (
    EmbeddingJob, EmbeddingJobStatus, RAGDocument, RAGIndex,
    RAGRetrieval, Repository,
)
from app.rag.service import index_repository, query_repository
from app.rag.schemas import (
    EmbeddingJobResponse, RAGDocumentResponse, RAGIndexCreate, RAGIndexResponse,
    RAGRetrievalCreate, RAGRetrievalResponse,
    RepositoryCreate, RepositoryResponse,
)

router = APIRouter(prefix="/api/rag", tags=["rag"])


# Repositories
@router.get("/repositories", response_model=list[RepositoryResponse])
def list_repositories(db: Session = Depends(get_db)):
    return db.query(Repository).order_by(Repository.created_at.desc()).all()


@router.post("/repositories", response_model=RepositoryResponse, status_code=201)
def create_repository(data: RepositoryCreate, db: Session = Depends(get_db)):
    repo = Repository(**data.model_dump())
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return repo


@router.get("/repositories/{repo_id}", response_model=RepositoryResponse)
def get_repository(repo_id: str, db: Session = Depends(get_db)):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return repo


@router.get("/repositories/{repo_id}/documents", response_model=list[RAGDocumentResponse])
def list_documents(repo_id: str, db: Session = Depends(get_db)):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return db.query(RAGDocument).filter(RAGDocument.repository_id == repo_id).all()


@router.post("/repositories/{repo_id}/index", response_model=dict)
def trigger_indexing(repo_id: str, db: Session = Depends(get_db)):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    job = EmbeddingJob(repository_id=repo_id, status=EmbeddingJobStatus.running, started_at=datetime.utcnow())
    db.add(job)
    db.flush()
    try:
        result = index_repository(db, repo)
        job.status = EmbeddingJobStatus.completed
        job.documents_total = result["documents"]
        job.documents_processed = result["documents"]
        job.chunks_created = result["chunks"]
        job.rag_index_id = result["index_id"]
        repo.last_indexed_at = datetime.utcnow()
    except Exception as exc:
        job.status = EmbeddingJobStatus.failed
        job.error_message = str(exc)
    job.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    return {"message": f"Indexing completed for {repo.name}", "status": job.status.value, "job_id": job.id}


@router.post("/documents/{document_id}/index", response_model=dict)
def index_document(document_id: str, db: Session = Depends(get_db)):
    document = db.query(RAGDocument).filter(RAGDocument.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    repo = db.query(Repository).filter(Repository.id == document.repository_id).first()
    result = index_repository(db, repo)
    db.commit()
    return {"status": "completed", **result}


# RAG Indexes
@router.get("/indexes", response_model=list[RAGIndexResponse])
def list_rag_indexes(db: Session = Depends(get_db)):
    return db.query(RAGIndex).order_by(RAGIndex.created_at.desc()).all()


@router.post("/indexes", response_model=RAGIndexResponse, status_code=201)
def create_rag_index(data: RAGIndexCreate, db: Session = Depends(get_db)):
    repo = db.query(Repository).filter(Repository.id == data.repository_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    index = RAGIndex(**data.model_dump())
    db.add(index)
    db.commit()
    db.refresh(index)
    return index


@router.get("/indexes/{index_id}", response_model=RAGIndexResponse)
def get_rag_index(index_id: str, db: Session = Depends(get_db)):
    index = db.query(RAGIndex).filter(RAGIndex.id == index_id).first()
    if not index:
        raise HTTPException(status_code=404, detail="RAG index not found")
    return index


# Embedding Jobs
@router.get("/embedding-jobs", response_model=list[EmbeddingJobResponse])
def list_embedding_jobs(repository_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(EmbeddingJob)
    if repository_id:
        q = q.filter(EmbeddingJob.repository_id == repository_id)
    return q.order_by(EmbeddingJob.created_at.desc()).all()


@router.get("/embedding-jobs/{job_id}", response_model=EmbeddingJobResponse)
def get_embedding_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(EmbeddingJob).filter(EmbeddingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Embedding job not found")
    return job


# Query / Retrieval
@router.post("/query", response_model=RAGRetrievalResponse)
def query_rag(data: RAGRetrievalCreate, db: Session = Depends(get_db)):
    results = query_repository(db, data.query, data.repository_id, data.top_k, data.score_threshold)
    retrieval = RAGRetrieval(
        query=data.query,
        top_k=data.top_k,
        score_threshold=data.score_threshold,
        results_json={"results": results},
    )
    db.add(retrieval)
    db.commit()
    db.refresh(retrieval)
    return RAGRetrievalResponse(
        id=retrieval.id,
        query=retrieval.query,
        results=retrieval.results_json["results"],
        created_at=retrieval.created_at,
    )
