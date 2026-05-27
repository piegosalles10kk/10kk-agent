import operator
from collections import deque
from datetime import datetime

import networkx as nx
from sqlalchemy.orm import Session

from app.llm.caller import LLMCallError, call_llm_text
from app.organization.models import Agent
from app.workflow.models import (
    AgentRun,
    ExecutionEvent,
    RunStatus,
    ToolCall,
    WorkflowRun,
)

CONDITION_OPS = {
    "eq": operator.eq,
    "neq": operator.ne,
    "contains": lambda a, b: b in str(a),
    "gt": operator.gt,
    "lt": operator.lt,
    "gte": operator.ge,
    "lte": operator.le,
    "exists": lambda a, b: a is not None,
    "not_exists": lambda a, b: a is None,
}

START_TYPES = {"start", "input"}
END_TYPES = {"end", "output"}
AGENT_TYPES = {"agent"}
DECISION_TYPES = {"decision"}
ACTION_TYPES = {"action"}


class GraphValidator:
    @staticmethod
    def validate_graph_structure(snapshot: dict) -> dict:
        errors: list[str] = []
        warnings: list[str] = []
        orphan_nodes: list[str] = []
        has_cycles = False
        has_start = False
        has_end = False

        nodes = snapshot.get("nodes", [])
        edges = snapshot.get("edges", [])

        node_ids = {str(n.get("id")) for n in nodes}
        source_ids = set()
        target_ids = set()

        g = nx.DiGraph()
        for n in nodes:
            nid = str(n.get("id"))
            ntype = str(n.get("type", ""))
            g.add_node(nid, type=ntype)
            if ntype in START_TYPES:
                has_start = True
            if ntype in END_TYPES:
                has_end = True

        for e in edges:
            src = str(e.get("source"))
            tgt = str(e.get("target"))
            if src not in node_ids:
                errors.append(f"Edge references unknown source node: {src}")
                continue
            if tgt not in node_ids:
                errors.append(f"Edge references unknown target node: {tgt}")
                continue
            g.add_edge(src, tgt)
            source_ids.add(src)
            target_ids.add(tgt)

        if not has_start:
            warnings.append("No start node found (type 'start' or 'input')")
        if not has_end:
            warnings.append("No end node found (type 'end' or 'output')")

        if node_ids:
            try:
                if not nx.is_directed_acyclic_graph(g):
                    has_cycles = True
                    errors.append("Graph contains cycles")
            except Exception:
                pass

            for nid in node_ids:
                in_degree = g.in_degree(nid) if nid in g else 0
                out_degree = g.out_degree(nid) if nid in g else 0
                ntype = g.nodes[nid].get("type", "") if nid in g else ""
                if in_degree == 0 and out_degree == 0 and ntype not in (*START_TYPES, *END_TYPES):
                    orphan_nodes.append(nid)

            connected = set()
            for nid in node_ids:
                if nid in g and (g.in_degree(nid) == 0 or g.nodes[nid].get("type", "") in START_TYPES):
                    connected.update(nx.descendants(g, nid))
                    connected.add(nid)
            for nid in node_ids:
                if nid not in connected:
                    orphan_nodes.append(nid)
                    if nid not in orphan_nodes:
                        orphan_nodes.append(nid)

            seen = set()
            unique_orphaned = []
            for o in orphan_nodes:
                if o not in seen:
                    seen.add(o)
                    unique_orphaned.append(o)
            orphan_nodes = unique_orphaned

        is_valid = len(errors) == 0

        return {
            "is_valid": is_valid,
            "errors": errors,
            "warnings": warnings,
            "orphan_nodes": orphan_nodes,
            "has_cycles": has_cycles,
            "has_start_node": has_start,
            "has_end_node": has_end,
        }


class CanvasExecutor:
    def __init__(self, graph_snapshot: dict, context: dict | None, db_session: Session):
        self.graph_snapshot = graph_snapshot
        self.context = context or {}
        self.db = db_session
        self.g = self._build_nx()
        self.outputs: dict[str, str] = {}
        self.agent_runs: list[AgentRun] = []
        self.tool_calls: list[ToolCall] = []
        self.events: list[ExecutionEvent] = []

    def _build_nx(self) -> nx.DiGraph:
        g = nx.DiGraph()
        for node in self.graph_snapshot.get("nodes", []):
            nid = str(node.get("id"))
            ntype = str(node.get("type", "agent"))
            data = node.get("data", {})
            g.add_node(nid, type=ntype, data=data)
        for edge in self.graph_snapshot.get("edges", []):
            src = str(edge.get("source"))
            tgt = str(edge.get("target"))
            condition = edge.get("condition")
            if src in g and tgt in g:
                g.add_edge(src, tgt, condition=condition)
        return g

    def validate(self):
        return GraphValidator.validate_graph_structure(self.graph_snapshot)

    def _find_start_nodes(self, start_node_id: str | None = None) -> list[str]:
        if start_node_id and start_node_id in self.g:
            return [start_node_id]
        start_nodes = []
        for nid in self.g.nodes():
            ntype = self.g.nodes[nid].get("type", "")
            if ntype in START_TYPES:
                start_nodes.append(nid)
        if not start_nodes:
            for nid in self.g.nodes():
                if self.g.in_degree(nid) == 0:
                    start_nodes.append(nid)
        if not start_nodes and len(self.g.nodes()) > 0:
            start_nodes = [list(self.g.nodes())[0]]
        return start_nodes

    def _execute_node(self, node_id: str, workflow_run_id: str):
        ntype = self.g.nodes[node_id].get("type", "agent")
        data = self.g.nodes[node_id].get("data", {})
        prior_context = "\n".join(f"{k}: {v}" for k, v in self.outputs.items() if v)

        if ntype in START_TYPES:
            self.outputs[node_id] = str(data.get("prompt") or data.get("value") or "")
            return

        if ntype in END_TYPES:
            result_text = "\n".join(v for v in self.outputs.values() if v)
            self.outputs[node_id] = result_text
            return

        if ntype in AGENT_TYPES:
            agent_id = data.get("agent_id")
            prompt_input = str(data.get("input_data") or data.get("prompt") or prior_context)
            if not agent_id:
                agent_run = AgentRun(
                    workflow_run_id=workflow_run_id,
                    agent_id=None,
                    status=RunStatus.completed,
                    input=prompt_input,
                    output="",
                )
                self.db.add(agent_run)
                self.db.flush()
                self.agent_runs.append(agent_run)
                self.outputs[node_id] = ""
                return

            agent = self.db.get(Agent, agent_id)
            if not agent:
                agent_run = AgentRun(
                    workflow_run_id=workflow_run_id,
                    agent_id=agent_id,
                    status=RunStatus.failed,
                    input=prompt_input,
                    output=f"Agent {agent_id} not found",
                )
                self.db.add(agent_run)
                self.db.flush()
                self.agent_runs.append(agent_run)
                self.outputs[node_id] = ""
                return

            role_name = agent.role.name if agent.role else "Agente"
            org_name = agent.team.department.organization.name if agent.team and agent.team.department and agent.team.department.organization else "Unknown Org"
            llm_prompt = f"""Voce e {agent.name}, agente com papel {role_name}, na organizacao {org_name}.
Execute o no de workflow com foco na sua responsabilidade.

Contexto anterior:
{prior_context or "Sem contexto anterior."}

Entrada do no:
{prompt_input}

Retorne apenas a saida operacional do no."""
            try:
                llm_output, _ = call_llm_text(self.db, llm_prompt)
                agent_run = AgentRun(
                    workflow_run_id=workflow_run_id,
                    agent_id=agent_id,
                    status=RunStatus.completed,
                    input=prompt_input,
                    output=llm_output,
                )
                event = ExecutionEvent(
                    workflow_run_id=workflow_run_id,
                    agent_run_id=agent_run.id if agent_run else None,
                    event_type="agent_completed",
                    message="AgentRun completed",
                )
            except LLMCallError as exc:
                llm_output = str(exc)
                agent_run = AgentRun(
                    workflow_run_id=workflow_run_id,
                    agent_id=agent_id,
                    status=RunStatus.failed,
                    input=prompt_input,
                    output=llm_output,
                )
                event = ExecutionEvent(
                    workflow_run_id=workflow_run_id,
                    agent_run_id=None,
                    event_type="agent_failed",
                    message=llm_output,
                )
            self.db.add(agent_run)
            self.db.flush()
            self.agent_runs.append(agent_run)
            if agent_run.id:
                event.agent_run_id = agent_run.id
            self.db.add(event)
            self.events.append(event)
            self.outputs[node_id] = llm_output
            return

        if ntype in DECISION_TYPES:
            self.outputs[node_id] = str(data.get("prompt") or data.get("value") or "")
            return

        if ntype in ACTION_TYPES:
            tool_name = data.get("tool_name", "")
            tool_input = data.get("input", {})
            tool_call = ToolCall(
                workflow_run_id=workflow_run_id,
                tool_name=tool_name,
                status=RunStatus.completed,
                input=tool_input,
                output={"executed": True},
            )
            self.db.add(tool_call)
            self.db.flush()
            self.tool_calls.append(tool_call)
            self.outputs[node_id] = str(data.get("prompt") or data.get("value") or f"Action {tool_name} executed")
            return

        self.outputs[node_id] = str(data.get("prompt") or data.get("value") or "")

    @staticmethod
    def _evaluate_condition(condition: dict | None, context: dict) -> bool:
        if not condition:
            return True
        path = condition.get("path", "")
        op = condition.get("op", "eq")
        value = condition.get("value")
        actual = context.get(path)
        fn = CONDITION_OPS.get(op)
        if fn is None:
            return False
        try:
            if op in ("exists", "not_exists"):
                return fn(actual, None)
            return bool(fn(actual, value))
        except Exception:
            return False

    def execute(self, workflow_run_id: str, start_node_id: str | None = None) -> tuple[str, dict[str, str]]:
        validation = self.validate()
        if validation["errors"]:
            return "failed", {}

        start_nodes = self._find_start_nodes(start_node_id)

        visited: set[str] = set()
        queue: deque = deque(start_nodes)

        failed = False
        last_output = ""

        while queue:
            node_id = queue.popleft()
            if node_id in visited:
                continue
            visited.add(node_id)

            self._execute_node(node_id, workflow_run_id)

            ntype = self.g.nodes[node_id].get("type", "agent")

            for successor in self.g.successors(node_id):
                if successor in visited:
                    continue
                if ntype in DECISION_TYPES:
                    condition = self.g.edges[node_id, successor].get("condition")
                    if self._evaluate_condition(condition, self.outputs):
                        queue.appendleft(successor)
                else:
                    queue.append(successor)

        if self.outputs:
            last_key = list(self.outputs.keys())[-1]
            last_output = self.outputs.get(last_key, "")

        status = "completed" if not failed else "failed"
        return status, last_output

    def execute_partial(self, workflow_run_id: str, start_node_id: str) -> tuple[str, dict[str, str]]:
        validation = self.validate()
        if validation["errors"]:
            return "failed", {}

        start_nodes = self._find_start_nodes(start_node_id)

        visited: set[str] = set()
        queue: deque = deque(start_nodes)

        for node_id in self._find_nodes_before(start_node_id):
            visited.add(node_id)

        failed = False
        last_output = ""

        while queue:
            node_id = queue.popleft()
            if node_id in visited:
                continue
            visited.add(node_id)

            self._execute_node(node_id, workflow_run_id)

            ntype = self.g.nodes[node_id].get("type", "agent")

            for successor in self.g.successors(node_id):
                if successor in visited:
                    continue
                if ntype in DECISION_TYPES:
                    condition = self.g.edges[node_id, successor].get("condition")
                    if self._evaluate_condition(condition, self.outputs):
                        queue.appendleft(successor)
                else:
                    queue.append(successor)

        if self.outputs:
            last_key = list(self.outputs.keys())[-1]
            last_output = self.outputs.get(last_key, "")

        status = "completed" if not failed else "failed"
        return status, last_output

    def _find_nodes_before(self, target_node_id: str) -> list[str]:
        before: list[str] = []
        if target_node_id not in self.g:
            return before
        for nid in self.g.nodes():
            if nid == target_node_id:
                continue
            if nx.has_path(self.g, nid, target_node_id):
                before.append(nid)
        return before
