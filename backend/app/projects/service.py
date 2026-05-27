import hashlib

from sqlalchemy.orm import Session

from app.projects.models import Project
from app.rag.models import IndexingStatus, RAGChunk, RAGDocument, RAGIndex, Repository, RepositoryType
from app.rag.service import VECTOR_SIZE, _qdrant_upsert, chunk_text, embed_text


def get_or_create_repo(db: Session, project: Project) -> Repository:
    if project.repository_id:
        repo = db.query(Repository).filter(Repository.id == project.repository_id).first()
        if repo:
            return repo
    repo = Repository(
        name=f"project-{project.name}",
        repo_type=RepositoryType.document_set,
        path=project.local_path or f"project-{project.id}",
        organization_id=project.organization_id,
    )
    db.add(repo)
    db.flush()
    project.repository_id = repo.id
    return repo


def get_or_create_index(db: Session, repo: Repository) -> RAGIndex:
    index = (
        db.query(RAGIndex)
        .filter(RAGIndex.repository_id == repo.id, RAGIndex.is_active == True)
        .first()
    )
    if not index:
        index = RAGIndex(
            repository_id=repo.id,
            collection_name=f"repo_{repo.id.replace('-', '_')}",
            embedding_model="local-hash-embedding",
            vector_size=VECTOR_SIZE,
            status=IndexingStatus.completed,
        )
        db.add(index)
        db.flush()
    return index


def save_document_to_kb(db: Session, repo: Repository, title: str, content: str) -> dict:
    index = get_or_create_index(db, repo)
    content_hash = hashlib.sha256(content.encode()).hexdigest()

    doc = RAGDocument(
        repository_id=repo.id,
        filename=title,
        content_hash=content_hash,
        status=IndexingStatus.completed,
    )
    db.add(doc)
    db.flush()

    points = []
    for i, chunk in enumerate(chunk_text(content)):
        vector = embed_text(chunk)
        vid = hashlib.sha256(f"{doc.id}:{i}".encode()).hexdigest()
        db.add(
            RAGChunk(
                document_id=doc.id,
                text_content=chunk,
                vector_id=vid,
                metadata_json={"embedding": vector, "source": title, "position": i},
            )
        )
        points.append({"id": vid, "vector": vector, "payload": {"text": chunk, "source": title}})

    index.document_count += 1
    index.chunk_count += len(points)
    _qdrant_upsert(index.collection_name, points)
    db.commit()
    return {"document_id": doc.id, "chunks": len(points)}
