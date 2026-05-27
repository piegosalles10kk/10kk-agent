import json
import subprocess
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.llm.caller import call_llm_text
from app.monitors.models import LogSource, Monitor, MonitorRun, MonitorStatus


_ANOMALY_PROMPT = """Você é um arquiteto DevOps e Engenheiro de Software especializado em análise de logs e design de software (SOLID/LSP).
Analise o trecho de log abaixo em busca de erros/anomalias. Se encontrar, responda APENAS com JSON válido no formato:
{{
  "anomalies_found": true/false,
  "title": "título curto do incidente",
  "description": "descrição detalhada do erro encontrado",
  "critical": true/false,
  "steps_to_fix": "passo a passo arquitetural claro para a equipe de Dev corrigir o código, respeitando LSP, usando RAG e MCP"
}}

LOG:
{log}
"""


def _pull_docker_logs(config: dict) -> str:
    container = config.get("container", "")
    tail = config.get("tail", 100)
    result = subprocess.run(
        ["docker", "logs", "--tail", str(tail), container],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (result.stdout + result.stderr).strip()


def _pull_shell_logs(config: dict) -> str:
    command = config.get("command", "")
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (result.stdout + result.stderr).strip()


def _pull_ssh_logs(config: dict, db: Session) -> str:
    from app.remote_ops.models import RemoteHost
    import shlex

    host_id = config.get("host_id")
    command = config.get("command", "tail -n 100 /var/log/syslog")
    host = db.query(RemoteHost).filter(RemoteHost.id == host_id).first()
    if not host:
        return "SSH host not found"

    args = [
        "ssh",
        "-p", str(host.port),
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ConnectTimeout=10",
    ]
    if host.ssh_key_path:
        args.extend(["-i", host.ssh_key_path])
    args.append(f"{host.username}@{host.host}")
    args.append(command)

    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=20)
        return (result.stdout + result.stderr).strip()
    except subprocess.TimeoutExpired:
        return "SSH connection timed out"


def _create_anomaly_pipeline(db: Session, monitor: Monitor, analysis: str, log_text: str) -> None:
    if not monitor.alert_team_id:
        return
    
    from app.pipeline.models import PipelineRun, PipelineTask, PipelineStatus, TaskStatus
    
    try:
        parsed = json.loads(analysis)
    except:
        parsed = {}
        
    title = parsed.get("title", f"[Incidente] Monitor {monitor.name} detectou falha")
    desc = parsed.get("description", "Anomalia detectada nos logs.")
    steps = parsed.get("steps_to_fix", "Favor analisar os logs e providenciar a correção.")
    
    # Create an Incident Pipeline Run
    run = PipelineRun(
        project_id=monitor.project_id if monitor.project_id else None,
        title=f"Fix: {title}",
        description=f"Log: {log_text[:500]}\n\nPassos: {steps}",
        status=PipelineStatus.running,
        current_stage="development",
    )
    db.add(run)
    db.flush()
    
    # Create the task assigned to the Dev team
    task = PipelineTask(
        run_id=run.id,
        team_id=monitor.alert_team_id,
        title="Desenvolver Correção (LSP/MCP/RAG)",
        description=f"Incidente: {desc}\n\nRequisitos de Correção:\n{steps}\n\n*Aprovação Humana é obrigatória antes de concluir. Após a correção, o pipeline avançará para QA.*",
        status=TaskStatus.pending,
        task_type="bug_fix",
        task_origin="monitor",
    )
    db.add(task)
    db.commit()


def run_monitor(db: Session, monitor: Monitor) -> MonitorRun:
    try:
        config = json.loads(monitor.connection_config)
    except json.JSONDecodeError:
        config = {}

    source = LogSource(monitor.log_source)
    log_text = ""
    try:
        if source == LogSource.docker:
            log_text = _pull_docker_logs(config)
        elif source == LogSource.shell:
            log_text = _pull_shell_logs(config)
        elif source == LogSource.ssh:
            log_text = _pull_ssh_logs(config, db)
    except Exception as exc:
        log_text = f"ERROR pulling log: {exc}"
        monitor.status = MonitorStatus.error

    analysis_text = '{"anomalies_found": false, "summary": "LLM not configured", "critical": false, "details": []}'
    anomalies_found = False

    try:
        prompt = _ANOMALY_PROMPT.format(log=log_text[:3000])
        raw, _ = call_llm_text(prompt, db=db)
        analysis_text = raw
        parsed = json.loads(raw)
        anomalies_found = bool(parsed.get("anomalies_found", False))
    except Exception:
        pass

    run = MonitorRun(
        monitor_id=monitor.id,
        log_snippet=log_text[:2000],
        anomalies_found=anomalies_found,
        analysis=analysis_text,
        alerted=False,
    )
    db.add(run)
    monitor.last_run_at = datetime.now(timezone.utc)

    if anomalies_found:
        monitor.last_anomaly = analysis_text
        _create_anomaly_pipeline(db, monitor, analysis_text, log_text)
        run.alerted = True

    db.commit()
    db.refresh(run)
    return run
