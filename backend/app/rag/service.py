import hashlib
import math
from pathlib import Path
from typing import Iterable

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.rag.models import IndexingStatus, RAGChunk, RAGDocument, RAGIndex, Repository, RepositoryType


VECTOR_SIZE = 64


def embed_text(text: str, size: int = VECTOR_SIZE) -> list[float]:
    vector = [0.0] * size
    for token in text.lower().split():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % size
        vector[idx] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def chunk_text(text: str, max_chars: int = 1200) -> Iterable[str]:
    paragraphs = [part.strip() for part in text.splitlines() if part.strip()]
    current = ""
    for paragraph in paragraphs or [text]:
        if len(current) + len(paragraph) + 1 > max_chars and current:
            yield current
            current = paragraph
        else:
            current = f"{current}\n{paragraph}".strip()
    if current:
        yield current


def _safe_text_files(path: Path) -> Iterable[Path]:
    extensions = {".md", ".txt", ".py", ".ts", ".tsx", ".js", ".json", ".yaml", ".yml"}
    if path.is_file() and path.suffix.lower() in extensions:
        yield path
        return
    if path.is_dir():
        for file_path in path.rglob("*"):
            if any(part in {"node_modules", "__pycache__", "dist", ".git"} for part in file_path.parts):
                continue
            if file_path.is_file() and file_path.suffix.lower() in extensions:
                yield file_path


def _qdrant_upsert(collection: str, points: list[dict]) -> None:
    settings = get_settings()
    try:
        httpx.put(
            f"{settings.qdrant_url.rstrip('/')}/collections/{collection}",
            json={"vectors": {"size": VECTOR_SIZE, "distance": "Cosine"}},
            timeout=5,
        )
        httpx.put(
            f"{settings.qdrant_url.rstrip('/')}/collections/{collection}/points",
            json={"points": points},
            timeout=10,
        )
    except httpx.HTTPError:
        return


def index_repository(db: Session, repo: Repository) -> dict:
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
            status=IndexingStatus.indexing,
        )
        db.add(index)
        db.flush()
    index.status = IndexingStatus.indexing

    files = list(_safe_text_files(Path(repo.path)))
    chunks_created = 0
    points: list[dict] = []
    for file_path in files:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        document = (
            db.query(RAGDocument)
            .filter(RAGDocument.repository_id == repo.id, RAGDocument.filename == str(file_path))
            .first()
        )
        if not document:
            document = RAGDocument(repository_id=repo.id, filename=str(file_path), content_hash=content_hash)
            db.add(document)
            db.flush()
        document.content_hash = content_hash
        document.status = IndexingStatus.indexing
        db.query(RAGChunk).filter(RAGChunk.document_id == document.id).delete()
        for position, chunk in enumerate(chunk_text(text)):
            vector = embed_text(chunk)
            vector_id = hashlib.sha256(f"{document.id}:{position}".encode("utf-8")).hexdigest()
            db.add(
                RAGChunk(
                    document_id=document.id,
                    text_content=chunk,
                    vector_id=vector_id,
                    metadata_json={"embedding": vector, "source": str(file_path), "position": position},
                )
            )
            points.append({"id": vector_id, "vector": vector, "payload": {"text": chunk, "source": str(file_path)}})
            chunks_created += 1
        document.status = IndexingStatus.completed

    index.document_count = len(files)
    index.chunk_count = chunks_created
    index.status = IndexingStatus.completed
    _qdrant_upsert(index.collection_name, points)
    return {"documents": len(files), "chunks": chunks_created, "index_id": index.id}


def query_repository(db: Session, query: str, repository_id: str | None, top_k: int, score_threshold: float) -> list[dict]:
    query_vector = embed_text(query)
    chunks_query = db.query(RAGChunk).join(RAGDocument)
    if repository_id:
        chunks_query = chunks_query.filter(RAGDocument.repository_id == repository_id)

    results = []
    for chunk in chunks_query.all():
        metadata = chunk.metadata_json or {}
        vector = metadata.get("embedding") or embed_text(chunk.text_content)
        score = cosine(query_vector, vector)
        if score >= score_threshold:
            results.append(
                {
                    "text": chunk.text_content,
                    "score": round(score, 6),
                    "source": metadata.get("source", "rag"),
                    "document_id": chunk.document_id,
                }
            )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def upsert_chat_memory(db: Session, *, namespace: str, text: str, metadata: dict) -> None:
    repo = db.query(Repository).filter(Repository.name == "chat-memory").first()
    if not repo:
        repo = Repository(name="chat-memory", repo_type=RepositoryType.document_set, path="chat-memory")
        db.add(repo)
        db.flush()

    index = (
        db.query(RAGIndex)
        .filter(RAGIndex.repository_id == repo.id, RAGIndex.is_active == True)
        .first()
    )
    if not index:
        index = RAGIndex(
            repository_id=repo.id,
            collection_name="chat_memory",
            embedding_model="local-hash-embedding",
            vector_size=VECTOR_SIZE,
            status=IndexingStatus.completed,
        )
        db.add(index)
        db.flush()

    content_hash = hashlib.sha256(f"{namespace}:{text}".encode("utf-8")).hexdigest()
    document = db.query(RAGDocument).filter(RAGDocument.repository_id == repo.id, RAGDocument.content_hash == content_hash).first()
    if document:
        return

    document = RAGDocument(
        repository_id=repo.id,
        filename=f"{namespace}:{content_hash[:12]}",
        content_hash=content_hash,
        status=IndexingStatus.completed,
    )
    db.add(document)
    db.flush()

    points: list[dict] = []
    for position, chunk in enumerate(chunk_text(text, max_chars=1800)):
        vector = embed_text(chunk)
        vector_id = hashlib.sha256(f"{document.id}:{position}".encode("utf-8")).hexdigest()
        payload = {"source": "chat-memory", "namespace": namespace, "position": position, **metadata}
        db.add(
            RAGChunk(
                document_id=document.id,
                text_content=chunk,
                vector_id=vector_id,
                metadata_json={**payload, "embedding": vector},
            )
        )
        points.append({"id": vector_id, "vector": vector, "payload": {"text": chunk, **payload}})

    index.document_count += 1
    index.chunk_count += len(points)
    _qdrant_upsert(index.collection_name, points)
