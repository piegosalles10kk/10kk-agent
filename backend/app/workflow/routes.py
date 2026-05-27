from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.llm.caller import LLMCallError, call_llm_text
from app.organization.models import Agent, Organization
from app.workflow.engine import CanvasExecutor, GraphValidator
from app.workflow.models import (
    AgentRun,
    ExecutionEvent,
    Graph,
    GraphVersion,
    RunStatus,
    ToolCall,
    WorkflowEdge,
    WorkflowNode,
    WorkflowRun,
)
from app.workflow.schemas import (
    CanvasSyncRequest,
    GraphCreate,
    GraphRead,
    GraphUpdate,
    GraphValidationResult,
    GraphVersionCreate,
    GraphVersionRead,
    WorkflowRunCreate,
    WorkflowRunDetail,
    WorkflowRunRead,
)

router = APIRouter(prefix="/api", tags=["workflow"])


def require(db: Session, model, entity_id: str, name: str):
    entity = db.get(model, entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return entity


@router.post("/graphs", response_model=GraphRead, status_code=201)
def create_graph(payload: GraphCreate, db: Session = Depends(get_db)):
    require(db, Organization, payload.organization_id, "Organization")
    graph = Graph(**payload.model_dump())
    db.add(graph)
    db.commit()
    db.refresh(graph)
    return graph


@router.get("/graphs", response_model=list[GraphRead])
def list_graphs(db: Session = Depends(get_db)):
    return db.scalars(select(Graph).order_by(Graph.created_at)).all()


@router.get("/graphs/{graph_id}", response_model=GraphRead)
def read_graph(graph_id: str, db: Session = Depends(get_db)):
    return require(db, Graph, graph_id, "Graph")


@router.patch("/graphs/{graph_id}", response_model=GraphRead)
def update_graph(graph_id: str, payload: GraphUpdate, db: Session = Depends(get_db)):
    graph = require(db, Graph, graph_id, "Graph")
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    for key, value in update_data.items():
        setattr(graph, key, value)
    graph.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(graph)
    return graph


@router.post("/graphs/{graph_id}", response_model=GraphRead)
def post_update_graph(graph_id: str, payload: GraphUpdate, db: Session = Depends(get_db)):
    graph = require(db, Graph, graph_id, "Graph")
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    for key, value in update_data.items():
        setattr(graph, key, value)
    graph.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(graph)
    return graph


@router.get("/graphs/{graph_id}/versions/latest", response_model=GraphVersionRead)
def read_latest_graph_version(graph_id: str, db: Session = Depends(get_db)):
    require(db, Graph, graph_id, "Graph")
    version = db.scalar(
        select(GraphVersion)
        .where(GraphVersion.graph_id == graph_id)
        .order_by(GraphVersion.version.desc())
    )
    if not version:
        raise HTTPException(status_code=404, detail="Graph version not found")
    return version


@router.get("/graphs/{graph_id}/versions", response_model=list[GraphVersionRead])
def list_graph_versions(graph_id: str, db: Session = Depends(get_db)):
    require(db, Graph, graph_id, "Graph")
    return db.scalars(
        select(GraphVersion)
        .where(GraphVersion.graph_id == graph_id)
        .order_by(GraphVersion.version.desc())
    ).all()


@router.post("/graphs/{graph_id}/versions", response_model=GraphVersionRead, status_code=201)
def create_graph_version(graph_id: str, payload: GraphVersionCreate, db: Session = Depends(get_db)):
    require(db, Graph, graph_id, "Graph")
    version = (db.scalar(select(func.max(GraphVersion.version)).where(GraphVersion.graph_id == graph_id)) or 0) + 1
    graph_version = GraphVersion(graph_id=graph_id, version=version, snapshot=payload.snapshot)
    db.add(graph_version)
    db.flush()
    for node in payload.snapshot.get("nodes", []):
        db.add(
            WorkflowNode(
                graph_version_id=graph_version.id,
                node_key=str(node.get("id")),
                node_type=str(node.get("type", "agent")),
                config=node.get("data", {}),
                position_x=node.get("position", {}).get("x") if isinstance(node.get("position"), dict) else None,
                position_y=node.get("position", {}).get("y") if isinstance(node.get("position"), dict) else None,
            )
        )
    for edge in payload.snapshot.get("edges", []):
        db.add(
            WorkflowEdge(
                graph_version_id=graph_version.id,
                source_node_key=str(edge.get("source")),
                target_node_key=str(edge.get("target")),
                condition=edge.get("condition"),
            )
        )
    db.commit()
    db.refresh(graph_version)
    return graph_version


@router.post("/graphs/{graph_id}/validate", response_model=GraphValidationResult)
def validate_graph(graph_id: str, db: Session = Depends(get_db)):
    require(db, Graph, graph_id, "Graph")
    version = db.scalar(
        select(GraphVersion)
        .where(GraphVersion.graph_id == graph_id)
        .order_by(GraphVersion.version.desc())
    )
    if not version:
        raise HTTPException(status_code=404, detail="Graph version not found")
    result = GraphValidator.validate_graph_structure(version.snapshot)
    return GraphValidationResult(**result)


@router.post("/graphs/{graph_id}/sync", response_model=GraphVersionRead, status_code=201)
def sync_canvas(graph_id: str, payload: CanvasSyncRequest, db: Session = Depends(get_db),
                if_match: str | None = Header(None, alias="If-Match")):
    graph = require(db, Graph, graph_id, "Graph")
    latest = db.scalar(
        select(GraphVersion)
        .where(GraphVersion.graph_id == graph_id)
        .order_by(GraphVersion.version.desc())
    )

    if if_match and latest:
        current_etag = str(latest.version)
        if if_match != current_etag and payload.etag and payload.etag != current_etag:
            raise HTTPException(status_code=409, detail="Conflict: graph has been modified. Please refresh and retry.")

    current_snapshot = latest.snapshot if latest else {"nodes": [], "edges": []}

    node_map = {str(n.get("id")): n for n in current_snapshot.get("nodes", [])}
    for node_change in payload.nodes:
        if node_change.operation == "delete":
            node_map.pop(node_change.id, None)
        else:
            node_map[node_change.id] = {
                "id": node_change.id,
                "type": node_change.type,
                "data": node_change.data,
                "position": node_change.position or {},
            }

    edge_list = []
    edge_ids_seen = set()
    for e in current_snapshot.get("edges", []):
        eid = str(e.get("id", ""))
        if eid not in {ec.id for ec in payload.edges if ec.operation == "delete"}:
            edge_list.append(e)
            edge_ids_seen.add(eid)

    for edge_change in payload.edges:
        if edge_change.operation == "delete":
            edge_list = [e for e in edge_list if str(e.get("id")) != edge_change.id]
        else:
            new_edge = {
                "id": edge_change.id,
                "source": edge_change.source,
                "target": edge_change.target,
            }
            if edge_change.condition:
                new_edge["condition"] = edge_change.condition
            edge_list.append(new_edge)

    new_snapshot = {"nodes": list(node_map.values()), "edges": edge_list}

    version_num = (db.scalar(select(func.max(GraphVersion.version)).where(GraphVersion.graph_id == graph_id)) or 0) + 1
    graph_version = GraphVersion(graph_id=graph_id, version=version_num, snapshot=new_snapshot)
    db.add(graph_version)
    db.flush()

    for node in new_snapshot.get("nodes", []):
        db.add(
            WorkflowNode(
                graph_version_id=graph_version.id,
                node_key=str(node.get("id")),
                node_type=str(node.get("type", "agent")),
                config=node.get("data", {}),
                position_x=node.get("position", {}).get("x") if isinstance(node.get("position"), dict) else None,
                position_y=node.get("position", {}).get("y") if isinstance(node.get("position"), dict) else None,
            )
        )
    for edge in new_snapshot.get("edges", []):
        db.add(
            WorkflowEdge(
                graph_version_id=graph_version.id,
                source_node_key=str(edge.get("source")),
                target_node_key=str(edge.get("target")),
                condition=edge.get("condition"),
            )
        )

    graph.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(graph_version)
    return graph_version


@router.post("/workflow-runs", response_model=WorkflowRunRead, status_code=201)
def create_workflow_run(payload: WorkflowRunCreate, db: Session = Depends(get_db)):
    graph_version = require(db, GraphVersion, payload.graph_version_id, "Graph version")
    run = WorkflowRun(graph_version_id=graph_version.id, status=RunStatus.running)
    db.add(run)
    db.flush()
    db.add(ExecutionEvent(workflow_run_id=run.id, event_type="workflow_started", message="Workflow started"))

    executor = CanvasExecutor(graph_version.snapshot, {}, db)
    status, output = executor.execute(run.id, start_node_id=payload.start_node_id)

    tool_call = ToolCall(
        workflow_run_id=run.id,
        agent_run_id=executor.agent_runs[-1].id if executor.agent_runs else None,
        tool_name="llm_runtime",
        status=RunStatus.failed if status == "failed" else RunStatus.completed,
        input={"graph_version_id": graph_version.id},
        output={"ok": status != "failed"},
    )
    db.add(tool_call)
    run.status = RunStatus.failed if status == "failed" else RunStatus.completed
    run.result = output
    run.completed_at = datetime.utcnow()
    db.add(ExecutionEvent(
        workflow_run_id=run.id,
        event_type="workflow_failed" if status == "failed" else "workflow_completed",
        message="Workflow failed" if status == "failed" else "Workflow completed",
    ))
    db.commit()
    db.refresh(run)
    return run


@router.get("/workflow-runs/{run_id}", response_model=WorkflowRunDetail)
def read_workflow_run(run_id: str, db: Session = Depends(get_db)):
    run = require(db, WorkflowRun, run_id, "Workflow run")
    return WorkflowRunDetail(
        id=run.id,
        graph_version_id=run.graph_version_id,
        status=run.status,
        result=run.result,
        agent_runs=db.scalars(select(AgentRun).where(AgentRun.workflow_run_id == run.id)).all(),
        tool_calls=db.scalars(select(ToolCall).where(ToolCall.workflow_run_id == run.id)).all(),
        execution_events=db.scalars(select(ExecutionEvent).where(ExecutionEvent.workflow_run_id == run.id).order_by(ExecutionEvent.created_at)).all(),
    )


@router.post("/workflow-runs/{run_id}/cancel", response_model=WorkflowRunRead)
def cancel_workflow_run(run_id: str, db: Session = Depends(get_db)):
    run = require(db, WorkflowRun, run_id, "Workflow run")
    if run.status == RunStatus.completed:
        raise HTTPException(status_code=400, detail="Completed workflow cannot be cancelled")
    run.status = RunStatus.cancelled
    db.add(ExecutionEvent(workflow_run_id=run.id, event_type="workflow_cancelled", message="Workflow cancelled"))
    db.commit()
    db.refresh(run)
    return run


@router.post("/workflow-runs/{run_id}/execute-node/{node_id}", response_model=WorkflowRunRead)
def execute_partial_node(run_id: str, node_id: str, db: Session = Depends(get_db)):
    run = require(db, WorkflowRun, run_id, "Workflow run")
    if run.status == RunStatus.cancelled:
        raise HTTPException(status_code=400, detail="Cannot execute node on a cancelled workflow run")

    graph_version = require(db, GraphVersion, run.graph_version_id, "Graph version")

    run.status = RunStatus.running
    db.add(ExecutionEvent(workflow_run_id=run.id, event_type="node_partial_execution", message=f"Partial execution from node {node_id}"))

    executor = CanvasExecutor(graph_version.snapshot, {}, db)
    status, output = executor.execute_partial(run.id, node_id)

    tool_call = ToolCall(
        workflow_run_id=run.id,
        agent_run_id=executor.agent_runs[-1].id if executor.agent_runs else None,
        tool_name="llm_runtime",
        status=RunStatus.failed if status == "failed" else RunStatus.completed,
        input={"graph_version_id": graph_version.id, "start_node_id": node_id},
        output={"ok": status != "failed"},
    )
    db.add(tool_call)
    run.status = RunStatus.failed if status == "failed" else RunStatus.completed
    run.result = output or run.result
    run.completed_at = datetime.utcnow()
    db.add(ExecutionEvent(
        workflow_run_id=run.id,
        event_type="workflow_failed" if status == "failed" else "workflow_completed",
        message="Workflow failed" if status == "failed" else "Workflow completed",
    ))
    db.commit()
    db.refresh(run)
    return run
