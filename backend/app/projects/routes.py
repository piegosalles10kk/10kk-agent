from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.llm.caller import call_llm_text
from app.projects.models import Project
from app.projects.schemas import FileNode, KBDocumentCreate, KBQueryRequest, ProjectCreate, ProjectRead
from app.projects.service import get_or_create_repo, save_document_to_kb
from app.rag.service import index_repository, query_repository

router = APIRouter(prefix="/api/projects", tags=["projects"])

_SKIP_DIRS = {"node_modules", "__pycache__", "dist", ".git", ".venv", "venv", ".next", "build"}

_PATH_TRANSLATIONS = [
    # Windows user home → container mount
    ("c:\\users\\dev-inboxai", "/host/users/dev"),
    ("c:/users/dev-inboxai", "/host/users/dev"),
]


def _translate_path(path: str) -> str:
    """Translate Windows paths to Docker container paths."""
    if not path:
        return path
    normalized = path.replace("\\", "/")
    for win_prefix, container_prefix in _PATH_TRANSLATIONS:
        if normalized.lower().startswith(win_prefix.lower()):
            return container_prefix + normalized[len(win_prefix):]
    return path


def _require(db: Session, project_id: str) -> Project:
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return p


def _build_tree(path: Path) -> list[FileNode]:
    nodes = []
    try:
        entries = sorted(path.iterdir(), key=lambda e: (e.is_file(), e.name.lower()))
    except PermissionError:
        return nodes
    for entry in entries:
        if entry.name in _SKIP_DIRS or entry.name.startswith("."):
            continue
        if entry.is_dir():
            nodes.append(FileNode(name=entry.name, path=str(entry), type="dir", children=_build_tree(entry)))
        else:
            nodes.append(FileNode(name=entry.name, path=str(entry), type="file", size=entry.stat().st_size))
    return nodes


@router.get("", response_model=list[ProjectRead])
def list_projects(organization_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Project)
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)
    return q.all()


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    dump = data.model_dump()
    if dump.get("local_path"):
        dump["local_path"] = _translate_path(dump["local_path"])
    project = Project(**dump)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, db: Session = Depends(get_db)):
    return _require(db, project_id)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    project = _require(db, project_id)
    db.delete(project)
    db.commit()


@router.get("/{project_id}/files", response_model=list[FileNode])
def list_files(project_id: str, db: Session = Depends(get_db)):
    project = _require(db, project_id)
    if not project.local_path:
        raise HTTPException(status_code=400, detail="Project has no local_path configured")
    root = Path(_translate_path(project.local_path))
    if not root.exists():
        raise HTTPException(status_code=404, detail=f"local_path does not exist on disk: {root}")
    return _build_tree(root)


_TEXT_EXTENSIONS = {
    ".md", ".txt", ".py", ".ts", ".tsx", ".js", ".jsx", ".json",
    ".yaml", ".yml", ".toml", ".sh", ".css", ".html", ".sql",
    ".go", ".rs", ".java", ".c", ".cpp", ".h", ".cs", ".rb",
    ".dockerfile", ".cfg", ".ini", ".conf", ".r", ".scala", ".kt",
}


@router.get("/{project_id}/files/content")
def read_file_content(
    project_id: str,
    path: str = Query(..., description="Relative path from project root"),
    db: Session = Depends(get_db),
):
    project = _require(db, project_id)
    if not project.local_path:
        raise HTTPException(status_code=400, detail="Project has no local_path configured")
    root = Path(_translate_path(project.local_path)).resolve()
    target = (root / path).resolve()
    # Path traversal protection — resolved path must stay inside project root
    if not str(target).startswith(str(root)):
        raise HTTPException(status_code=403, detail="Path traversal not allowed")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    if target.suffix.lower() not in _TEXT_EXTENSIONS and target.name not in {
        "Dockerfile", "Makefile", ".gitignore", ".dockerignore", "requirements.txt",
    }:
        raise HTTPException(status_code=400, detail=f"File type not supported: {target.suffix or target.name}")
    try:
        content = target.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not read file: {exc}")
    return {"path": path, "content": content, "size": len(content), "lines": content.count("\n") + 1}


@router.post("/{project_id}/ingest", response_model=dict)
def ingest_project(project_id: str, db: Session = Depends(get_db)):
    project = _require(db, project_id)
    if not project.local_path:
        raise HTTPException(status_code=400, detail="Project has no local_path configured")
    translated = _translate_path(project.local_path)
    repo = get_or_create_repo(db, project)
    repo.path = translated
    db.commit()
    result = index_repository(db, repo)
    db.commit()
    return result


@router.post("/{project_id}/kb/query", response_model=list[dict])
def query_kb(project_id: str, payload: KBQueryRequest, db: Session = Depends(get_db)):
    project = _require(db, project_id)
    return query_repository(db, payload.query, project.repository_id, payload.top_k, payload.score_threshold)


@router.post("/{project_id}/kb/documents", response_model=dict, status_code=201)
def add_kb_document(project_id: str, payload: KBDocumentCreate, db: Session = Depends(get_db)):
    project = _require(db, project_id)
    repo = get_or_create_repo(db, project)
    return save_document_to_kb(db, repo, payload.title, payload.content)


@router.post("/{project_id}/kb/autodoc", response_model=dict)
def autodoc(project_id: str, db: Session = Depends(get_db)):
    project = _require(db, project_id)

    # Auto-ingest the repo if it has a local_path but hasn't been indexed yet
    if project.local_path:
        repo = get_or_create_repo(db, project)
        translated = _translate_path(project.local_path)
        repo.path = translated
        db.commit()
        try:
            index_repository(db, repo)
            db.commit()
        except Exception:
            pass

    context_hits = (
        query_repository(db, "overview architecture stack", project.repository_id, 5, 0.0)
        if project.repository_id
        else []
    )
    context_text = "\n\n".join(h["text"] for h in context_hits) or "No documents indexed yet."

    prompt = f"""Você é um arquiteto de software. Com base no conteúdo do projeto abaixo, gere documentação em português cobrindo:
1. Visão geral do projeto
2. Arquitetura e stack tecnológica
3. Boas práticas identificadas no código
4. Como verificar logs e monitorar
5. Como contribuir e principais conexões

CONTEÚDO:
{context_text[:4000]}

Gere a documentação completa em Markdown."""

    try:
        doc_content, _ = call_llm_text(db, prompt)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {exc}")

    repo = get_or_create_repo(db, project)
    result = save_document_to_kb(db, repo, "autodoc.md", doc_content)
    result["content"] = doc_content
    result["preview"] = doc_content[:400]
    return result
