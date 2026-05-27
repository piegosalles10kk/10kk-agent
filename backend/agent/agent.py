"""
10KK Agent — Instalável em qualquer servidor Linux/Windows.
Conecta via WebSocket ao backend, recebe comandos e executa localmente.

Inspirado no Nexus Go Agent (Nexus-Deployment-Plataform).

Uso:
    python agent.py --master wss://backend:8000/ws/agent --token <TOKEN>
    python agent.py --install  # instala como serviço
    python agent.py --uninstall
"""

import asyncio
import json
import os
import platform
import signal
import sys
import time
from pathlib import Path

try:
    import websockets
except ImportError:
    print("Instale websockets: pip install websockets")
    sys.exit(1)

try:
    import urllib.request
    import urllib.error
except ImportError:
    pass

try:
    import psutil
except ImportError:
    psutil = None


PROJECTS_DIR = Path("./projects")
AGENT_VERSION = "v1.0.0"


def enroll(master_url: str, enroll_token: str) -> str:
    """Chama POST /api/v1/agent/enroll e retorna o nodeToken permanente."""
    base_url = master_url.replace("ws://", "http://").replace("wss://", "https://")
    if "/ws/agent" in base_url:
        base_url = base_url.replace("/ws/agent", "")
    url = f"{base_url}/api/v1/agent/enroll"

    req = urllib.request.Request(url, method="POST")
    req.add_header("Authorization", f"Bearer {enroll_token}")
    req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
            node_token = data.get("data", {}).get("nodeToken")
            if node_token:
                print(f"[agent] Enrollment OK. Token permanente obtido.")
                return node_token
    except Exception as e:
        print(f"[agent] Enrollment falhou: {e}")

    print("[agent] Usando enroll token como fallback.")
    return enroll_token


class Agent:
    def __init__(self, master_url: str, token: str):
        self.master_url = master_url
        self.token = token
        self.running = True
        self.ws = None

    async def connect(self):
        os_info = f"{platform.system()}-{platform.release()}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-Agent-OS": os_info,
            "X-Agent-Version": AGENT_VERSION,
        }
        backoff = 1
        while self.running:
            try:
                self.ws = await websockets.connect(
                    self.master_url,
                    extra_headers=headers,
                    ping_interval=15,
                    ping_timeout=10,
                )
                print(f"[agent] Conectado a {self.master_url}")
                backoff = 1
                return
            except Exception as e:
                print(f"[agent] Falha ao conectar: {e}. Retentando em {backoff}s...")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def send(self, msg: dict):
        if self.ws:
            try:
                await self.ws.send(json.dumps(msg))
            except Exception:
                pass

    async def run(self):
        await self.connect()
        read_task = asyncio.create_task(self._read_loop())
        metrics_task = asyncio.create_task(self._metrics_loop())
        try:
            await asyncio.gather(read_task, metrics_task)
        except asyncio.CancelledError:
            pass
        finally:
            if self.ws:
                await self.ws.close()

    async def _read_loop(self):
        while self.running and self.ws:
            try:
                raw = await self.ws.recv()
                msg = json.loads(raw)
                await self._handle(msg)
            except websockets.ConnectionClosed:
                print("[agent] Conexao fechada, reconectando...")
                await self.connect()
            except Exception as e:
                print(f"[agent] Erro read loop: {e}")

    async def _handle(self, msg: dict):
        action = msg.get("action", "")
        request_id = msg.get("requestId", "")
        command = msg.get("command", "")
        session_id = msg.get("sessionId", "")
        path = msg.get("path", "")
        content = msg.get("content", "")
        project_id = msg.get("projectId", "")

        if action == "ping":
            await self.send({"type": "pong", "requestId": request_id})

        elif action == "shell":
            await self._exec_shell(command, session_id, request_id)

        elif action == "list_files":
            await self._list_files(project_id, path, request_id)

        elif action == "read_file":
            await self._read_file(project_id, path, request_id)

        elif action == "write_file":
            await self._write_file(project_id, path, content, request_id)

        elif action == "delete_file":
            await self._delete_file(project_id, path, request_id)

        elif action == "ensure_project_dir":
            await self._ensure_dir(project_id, request_id)

        elif action == "metrics":
            await self._send_metrics(request_id)

        else:
            await self.send({
                "type": "error",
                "requestId": request_id,
                "message": f"Acao desconhecida: {action}",
            })

    async def _exec_shell(self, command: str, session_id: str, request_id: str):
        if not command:
            return
        try:
            shell = "cmd" if platform.system() == "Windows" else "sh"
            shell_arg = "/C" if platform.system() == "Windows" else "-c"
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            await self.send({
                "type": "shell_output",
                "sessionId": session_id,
                "requestId": request_id,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
                "exitCode": proc.returncode or 0,
            })
        except asyncio.TimeoutError:
            await self.send({
                "type": "shell_output",
                "sessionId": session_id,
                "requestId": request_id,
                "error": "Timeout (60s)",
                "exitCode": 124,
            })
        except Exception as e:
            await self.send({
                "type": "shell_output",
                "sessionId": session_id,
                "requestId": request_id,
                "error": str(e),
                "exitCode": 1,
            })

    def _safe_path(self, project_id: str, path: str = "") -> Path:
        if project_id == "host":
            return Path(path or ".").resolve()
        base = PROJECTS_DIR / project_id
        target = (base / path).resolve() if path else base
        if not str(target).startswith(str(base.resolve())):
            raise ValueError("Path traversal detectado")
        return target

    async def _list_files(self, project_id: str, path: str, request_id: str):
        try:
            target = self._safe_path(project_id, path)
            target.mkdir(parents=True, exist_ok=True)
            files = []
            for entry in target.iterdir():
                if entry.name.startswith("."):
                    continue
                stat = entry.stat()
                files.append({
                    "name": entry.name,
                    "path": str(entry.relative_to(PROJECTS_DIR / project_id)),
                    "isDir": entry.is_dir(),
                    "size": stat.st_size,
                })
            await self.send({"type": "file_list", "requestId": request_id, "files": files})
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _read_file(self, project_id: str, path: str, request_id: str):
        try:
            target = self._safe_path(project_id, path)
            if target.stat().st_size > 10 * 1024 * 1024:  # 10MB cap
                await self.send({"type": "error", "requestId": request_id, "message": "Arquivo muito grande"})
                return
            data = target.read_bytes()
            await self.send({"type": "file_content", "requestId": request_id, "content": data.decode("utf-8", errors="replace")})
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _write_file(self, project_id: str, path: str, content: str, request_id: str):
        try:
            target = self._safe_path(project_id, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            await self.send({"type": "file_written", "requestId": request_id, "path": str(target)})
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _delete_file(self, project_id: str, path: str, request_id: str):
        try:
            target = self._safe_path(project_id, path)
            import shutil
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
            await self.send({"type": "file_deleted", "requestId": request_id, "path": str(target)})
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _ensure_dir(self, project_id: str, request_id: str):
        try:
            target = PROJECTS_DIR / project_id
            target.mkdir(parents=True, exist_ok=True)
            await self.send({"type": "dir_ensured", "requestId": request_id, "path": str(target)})
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _send_metrics(self, request_id: str):
        if not psutil:
            await self.send({"type": "error", "requestId": request_id, "message": "psutil nao instalado"})
            return
        try:
            cpu = psutil.cpu_percent(interval=0.5)
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("/" if platform.system() != "Windows" else "C:\\")
            await self.send({
                "type": "metrics",
                "requestId": request_id,
                "cpuPercent": cpu,
                "memPercent": mem.percent,
                "memUsed": mem.used,
                "memTotal": mem.total,
                "diskPercent": disk.percent,
                "diskUsed": disk.used,
                "diskTotal": disk.total,
            })
        except Exception as e:
            await self.send({"type": "error", "requestId": request_id, "message": str(e)})

    async def _metrics_loop(self):
        while self.running:
            await asyncio.sleep(30)
            await self._send_metrics("auto")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="10KK Agent")
    parser.add_argument("--master", default=os.environ.get("AGENT_MASTER_URL", "ws://localhost:8000/ws/agent"))
    parser.add_argument("--token", default=os.environ.get("AGENT_TOKEN", ""))
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()

    if args.install:
        print("Instalacao via install.sh / install.ps1")
        return

    if not args.token:
        print("Token obrigatorio. Use --token ou AGENT_TOKEN env.")
        sys.exit(1)

    # Enrollment: troca token de enrollment por token permanente
    print(f"[agent] Enrolando com o master {args.master}...")
    permanent_token = enroll(args.master, args.token)

    agent = Agent(args.master, permanent_token)

    def _shutdown(sig, frame):
        agent.running = False
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    asyncio.run(agent.run())


if __name__ == "__main__":
    main()
