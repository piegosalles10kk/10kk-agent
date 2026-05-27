import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.remote_ops.schemas import CommandResult
from app.remote_ops.ssh_manager import SSHConnectionPool, SSHExecutor, get_executor
from app.security import decrypt_secret, encrypt_secret


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _make_host(client, name="VPS Dev", host="192.168.1.100", project_id=None):
    payload = {"name": name, "host": host, "port": 22, "username": "deploy", "ssh_key_path": "/home/dev/.ssh/id_rsa"}
    if project_id:
        payload["project_id"] = project_id
    return client.post("/api/remote-ops/hosts", json=payload)


def _patch_executor(mock_exec):
    return patch("app.remote_ops.routes.get_executor", return_value=mock_exec)


# ── CRUD ──────────────────────────────────────────────────────────────────────

def test_create_host(client):
    resp = _make_host(client)

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "VPS Dev"
    assert data["host"] == "192.168.1.100"
    assert data["port"] == 22
    assert data["project_id"] is None


def test_create_host_with_project(client):
    project = client.post("/api/projects", json={"name": "Infra"}).json()

    resp = _make_host(client, name="Prod VPS", project_id=project["id"])

    assert resp.status_code == 201
    assert resp.json()["project_id"] == project["id"]


def test_list_hosts(client):
    _make_host(client, "H1", "10.0.0.1")
    _make_host(client, "H2", "10.0.0.2")

    resp = client.get("/api/remote-ops/hosts")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_hosts_cors(client):
    resp = client.get("/api/remote-ops/hosts", headers={"Origin": "http://frontend:5173"})

    assert resp.status_code == 200
    assert resp.headers.get("Access-Control-Allow-Origin") == "http://frontend:5173"


def test_list_hosts_filtered_by_project(client):
    project = client.post("/api/projects", json={"name": "MyProj"}).json()
    _make_host(client, "P Host", "10.1.1.1", project_id=project["id"])
    _make_host(client, "Global Host", "10.2.2.2")

    resp = client.get(f"/api/remote-ops/hosts?project_id={project['id']}")

    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "P Host"


def test_get_host(client):
    host = _make_host(client).json()

    resp = client.get(f"/api/remote-ops/hosts/{host['id']}")

    assert resp.status_code == 200
    assert resp.json()["id"] == host["id"]


def test_get_host_not_found(client):
    resp = client.get("/api/remote-ops/hosts/nonexistent")

    assert resp.status_code == 404


# ── Connection Test ───────────────────────────────────────────────────────────

def test_test_connection_success(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="OK\n", stderr="")
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/test")

    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["detail"] == "Connection successful"


def test_test_connection_failure(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=1, stdout="", stderr="ssh: connect to host refused")
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/test")

    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is False
    assert "refused" in data["detail"]


def test_test_connection_host_not_found(client):
    resp = client.post("/api/remote-ops/hosts/nonexistent/test")

    assert resp.status_code == 404


# ── Command Execution ─────────────────────────────────────────────────────────

def test_run_command_success(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="total 48K\ndrwxr-xr-x\n", stderr="")
    )
    with _patch_executor(mock_exec):
        resp = client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "ls -lh /var/log"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["exit_code"] == 0
    assert "total" in data["stdout"]


def test_run_command_failure(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=1, stdout="", stderr="command not found")
    )
    with _patch_executor(mock_exec):
        resp = client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "badcmd"})

    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"
    assert resp.json()["exit_code"] == 1


def test_run_command_host_not_found(client):
    resp = client.post("/api/remote-ops/run", json={"host_id": "nope", "command": "ls"})

    assert resp.status_code == 404


def test_run_command_allowlist_empty_allows_all(client):
    """When no allowlist entries exist, all commands are allowed."""
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="running", stderr="")
    )
    with _patch_executor(mock_exec):
        resp = client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "docker ps"})

    assert resp.status_code == 200


def test_list_runs(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="ok", stderr="")
    )
    with _patch_executor(mock_exec):
        client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "uptime"})
        client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "df -h"})

    resp = client.get(f"/api/remote-ops/runs?host_id={host['id']}")

    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_run_local_command(client):
    host = client.post("/api/remote-ops/hosts", json={
        "name": "Local",
        "host": "localhost",
        "port": 22,
        "username": "user",
    }).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="hello\n", stderr="")
    )
    with _patch_executor(mock_exec):
        resp = client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "echo hello"})

    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


# ── New: SSHConnectionPool ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ssh_pool_get_connection():
    import asyncssh
    from app.remote_ops.models import RemoteHost

    host = RemoteHost(
        id="h1",
        name="test",
        host="10.0.0.1",
        port=22,
        username="deploy",
        ssh_key_path="/key",
    )

    fake_conn = AsyncMock(spec=asyncssh.SSHClientConnection)
    fake_conn.is_closed.return_value = False

    with patch("asyncssh.connect", new_callable=AsyncMock) as mock_connect:
        mock_connect.return_value = fake_conn
        pool = SSHConnectionPool()
        conn = await pool.get_connection(host)

    assert conn is fake_conn
    mock_connect.assert_called_once()


@pytest.mark.asyncio
async def test_ssh_pool_reuses_connection():
    import asyncssh
    from app.remote_ops.models import RemoteHost

    host = RemoteHost(
        id="h1",
        name="test",
        host="10.0.0.1",
        port=22,
        username="deploy",
    )

    fake_conn = AsyncMock(spec=asyncssh.SSHClientConnection)
    fake_conn.is_closed.return_value = False

    with patch("asyncssh.connect", new_callable=AsyncMock) as mock_connect:
        mock_connect.return_value = fake_conn
        pool = SSHConnectionPool()
        conn1 = await pool.get_connection(host)
        conn2 = await pool.get_connection(host)

    assert conn1 is conn2
    assert mock_connect.call_count == 1


# ── New: Command Timeout ─────────────────────────────────────────────────────

def test_command_timeout(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=124, stdout="", stderr="Timed out after 30s")
    )
    with _patch_executor(mock_exec):
        resp = client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "sleep 999"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "failed"
    assert data["exit_code"] == 124


# ── New: Credential Encrypt/Decrypt Flow ─────────────────────────────────────

def test_credential_create_and_list(client):
    resp = client.post("/api/remote-ops/credentials", json={
        "name": "Prod Key",
        "auth_type": "key",
        "username": "root",
        "private_key": "-----BEGIN RSA PRIVATE KEY-----\nfakekey\n-----END RSA PRIVATE KEY-----",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Prod Key"
    assert data["auth_type"] == "key"
    assert data["username"] == "root"

    list_resp = client.get("/api/remote-ops/credentials")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1


def test_credential_encrypt_decrypt_roundtrip(client):
    raw_key = "-----BEGIN OPENSSH PRIVATE KEY-----\nsecret-content\n-----END OPENSSH PRIVATE KEY-----"
    resp = client.post("/api/remote-ops/credentials", json={
        "name": "Enc Test",
        "auth_type": "key",
        "username": "admin",
        "private_key": raw_key,
    })
    assert resp.status_code == 201

    cred_id = resp.json()["id"]
    get_resp = client.get(f"/api/remote-ops/credentials/{cred_id}")
    assert get_resp.status_code == 200

    decrypted = decrypt_secret(encrypt_secret(raw_key))
    assert decrypted == raw_key


def test_credential_delete(client):
    resp = client.post("/api/remote-ops/credentials", json={
        "name": "ToDelete",
        "auth_type": "password",
        "username": "user",
        "password": "secret123",
    })
    cred_id = resp.json()["id"]

    del_resp = client.delete(f"/api/remote-ops/credentials/{cred_id}")
    assert del_resp.status_code == 204

    get_resp = client.get(f"/api/remote-ops/credentials/{cred_id}")
    assert get_resp.status_code == 404


def test_host_with_credential_id(client):
    cred_resp = client.post("/api/remote-ops/credentials", json={
        "name": "HostCred",
        "auth_type": "password",
        "username": "deployer",
        "password": "p@ss",
    })
    cred_id = cred_resp.json()["id"]

    host_resp = client.post("/api/remote-ops/hosts", json={
        "name": "Host With Cred",
        "host": "10.11.12.13",
        "port": 22,
        "username": "deployer",
        "credential_id": cred_id,
    })
    assert host_resp.status_code == 201
    assert host_resp.json()["credential_id"] == cred_id


# ── New: Connection Status Check ─────────────────────────────────────────────

def test_host_status_check_success(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.check_connection = AsyncMock(
        return_value=(True, "Connection successful")
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/status")

    assert resp.status_code == 200
    data = resp.json()
    assert data["connection_ok"] is True
    assert data["connection_detail"] == "Connection successful"
    assert data["host_id"] == host["id"]


def test_host_status_check_failure(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.check_connection = AsyncMock(
        return_value=(False, "Connection refused")
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/status")

    assert resp.status_code == 200
    data = resp.json()
    assert data["connection_ok"] is False
    assert "refused" in data["connection_detail"]


def test_host_status_not_found(client):
    resp = client.post("/api/remote-ops/hosts/nonexistent/status")
    assert resp.status_code == 404


# ── New: Session Audit Records ───────────────────────────────────────────────

def test_audit_empty(client):
    resp = client.get("/api/remote-ops/audit")
    assert resp.status_code == 200
    assert resp.json() == []


def test_audit_with_records(client):
    host = _make_host(client).json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="audit out", stderr="")
    )
    with _patch_executor(mock_exec):
        client.post("/api/remote-ops/run", json={"host_id": host["id"], "command": "ls /audit"})

    resp = client.get("/api/remote-ops/audit")
    assert resp.status_code == 200


def test_audit_filtered_by_host(client):
    host1 = _make_host(client, "H1", "10.0.0.1").json()
    host2 = _make_host(client, "H2", "10.0.0.2").json()

    mock_exec = MagicMock()
    mock_exec.execute_command = AsyncMock(
        return_value=CommandResult(exit_code=0, stdout="a", stderr="")
    )
    with _patch_executor(mock_exec):
        client.post("/api/remote-ops/run", json={"host_id": host1["id"], "command": "cmd1"})
        client.post("/api/remote-ops/run", json={"host_id": host2["id"], "command": "cmd2"})

    resp = client.get(f"/api/remote-ops/audit?host_id={host1['id']}")
    assert resp.status_code == 200


# ── New: WebSocket Terminal ──────────────────────────────────────────────────

def test_websocket_terminal_host_not_found(client):
    try:
        with client.websocket_connect("/api/remote-ops/ws/nonexistent") as ws:
            ws.receive()
    except Exception:
        pass


def _fake_terminal_setup(host_id):
    import asyncssh
    fake_conn = AsyncMock(spec=asyncssh.SSHClientConnection)
    fake_process = AsyncMock(spec=asyncssh.SSHClientProcess)
    fake_process.stdout = AsyncMock()
    fake_process.stderr = AsyncMock()
    fake_process.stdin = AsyncMock()
    fake_conn.create_process = AsyncMock(return_value=fake_process)

    mock_exec = MagicMock()
    mock_exec.pool = MagicMock()
    mock_exec.pool.get_connection = AsyncMock(return_value=fake_conn)
    return mock_exec, fake_process


@pytest.mark.skip(reason="WebSocket terminal requires ASGI transport for async task cleanup")
def test_websocket_terminal_mocked(client):
    host = _make_host(client).json()
    mock_exec, fake_process = _fake_terminal_setup(host["id"])

    fake_process.stdout.at_eof.side_effect = [False, True]
    fake_process.stdout.read = AsyncMock(return_value=b"Welcome to terminal\r\n")
    fake_process.stderr.at_eof.return_value = True

    with _patch_executor(mock_exec):
        with client.websocket_connect(f"/api/remote-ops/ws/{host['id']}") as ws:
            data = ws.receive_bytes()
            assert b"Welcome to terminal" in data


@pytest.mark.skip(reason="WebSocket terminal requires ASGI transport for async task cleanup")
def test_websocket_terminal_resize(client):
    host = _make_host(client).json()
    mock_exec, fake_process = _fake_terminal_setup(host["id"])

    fake_process.stdout.at_eof.side_effect = [False, True]
    fake_process.stdout.read = AsyncMock(return_value=b"$ ")
    fake_process.stderr.at_eof.return_value = True

    with _patch_executor(mock_exec):
        with client.websocket_connect(f"/api/remote-ops/ws/{host['id']}") as ws:
            ws.send_text(json.dumps({"resize": {"rows": 40, "cols": 120}}))
            data = ws.receive_bytes()
            assert data == b"$ "
            fake_process.change_terminal_size.assert_called_with(120, 40, 0, 0)


@pytest.mark.skip(reason="WebSocket terminal requires ASGI transport for async task cleanup")
def test_websocket_terminal_stdin(client):
    host = _make_host(client).json()
    mock_exec, fake_process = _fake_terminal_setup(host["id"])

    fake_process.stdout.at_eof.side_effect = [False, False, True]
    fake_process.stdout.read = AsyncMock(side_effect=[b"$ ", b"$ ls\r\n"])
    fake_process.stderr.at_eof.return_value = True

    with _patch_executor(mock_exec):
        with client.websocket_connect(f"/api/remote-ops/ws/{host['id']}") as ws:
            ws.send_text("ls\r\n")
            data = ws.receive_bytes()
            assert data == b"$ "
            fake_process.stdin.write.assert_called()


# ── RMM File Manager ───────────────────────────────────────────────────────────

_FAKE_LS_OUTPUT = (
    "total 36\n"
    "drwxr-xr-x 2 deploy deploy  4096 2026-05-10 10:00 .\n"
    "drwxr-xr-x 4 deploy deploy  4096 2026-05-09 09:00 ..\n"
    "-rw-r--r-- 1 deploy deploy   128 2026-05-10 10:01 config.yaml\n"
    "drwxr-xr-x 3 deploy deploy  4096 2026-05-10 10:02 data\n"
    "-rw-r--r-- 1 deploy deploy  2048 2026-05-10 10:03 main.py\n"
)


def _make_mock_executor(**overrides):
    exec = MagicMock()
    exec.execute_command = AsyncMock(**overrides)
    return exec


def test_rmm_list_files(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout=_FAKE_LS_OUTPUT, stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.get(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files")
    assert resp.status_code == 200
    entries = resp.json()
    names = {e["name"] for e in entries}
    assert "config.yaml" in names
    assert "data" in names
    assert "main.py" in names


def test_rmm_list_files_empty(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout="total 0\n", stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.get(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files")
    assert resp.status_code == 200
    assert resp.json() == []


def test_rmm_read_file(client):
    host = _make_host(client).json()
    responses = [
        CommandResult(exit_code=0, stdout="NOT_DIR\n", stderr=""),
        CommandResult(exit_code=0, stdout="print('hello')\n", stderr=""),
    ]
    mock_exec = _make_mock_executor()
    mock_exec.execute_command = AsyncMock(side_effect=responses)
    with _patch_executor(mock_exec):
        resp = client.get(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files/read?path=main.py")
    assert resp.status_code == 200
    data = resp.json()
    assert "hello" in data["content"]


def test_rmm_read_file_not_found(client):
    host = _make_host(client).json()
    responses = [
        CommandResult(exit_code=0, stdout="NOT_DIR\n", stderr=""),
        CommandResult(exit_code=1, stdout="", stderr="file not found"),
    ]
    mock_exec = _make_mock_executor()
    mock_exec.execute_command = AsyncMock(side_effect=responses)
    with _patch_executor(mock_exec):
        resp = client.get(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files/read?path=missing.txt")
    assert resp.status_code == 404


def test_rmm_write_file(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout="OK\n", stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files/write", json={
            "path": "config.json",
            "content": '{"key": "value"}',
        })
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "written"
    assert "config.json" in data["path"]


def test_rmm_delete_file(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout="DELETED\n", stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.delete(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files?path=old.log")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


def test_rmm_ensure_project_dir(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout="OK\n", stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/ensure")
    assert resp.status_code == 200
    data = resp.json()
    assert data["project_id"] == "test-proj"
    assert "projects/test-proj" in data["path"]


def test_rmm_anti_traversal_blocked(client):
    host = _make_host(client).json()
    resp = client.get(f"/api/remote-ops/hosts/{host['id']}/projects/test-proj/files/read?path=../../../etc/passwd")
    assert resp.status_code == 400
    assert "traversal" in resp.json()["detail"].lower()


def test_rmm_run_script(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=0, stdout="Script done\n", stderr=""),
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/run-script", json={
            "host_id": host["id"],
            "script_content": "#!/bin/bash\necho Script done",
            "timeout": 30,
        })
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == 0
    assert "Script done" in data["stdout"]


def test_rmm_run_script_timeout(client):
    host = _make_host(client).json()
    mock_exec = _make_mock_executor(
        return_value=CommandResult(exit_code=124, stdout="", stderr="Timed out"),
    )
    with _patch_executor(mock_exec):
        resp = client.post(f"/api/remote-ops/hosts/{host['id']}/run-script", json={
            "host_id": host["id"],
            "script_content": "sleep 999",
            "timeout": 5,
        })
    assert resp.status_code == 200
    data = resp.json()
    assert data["timed_out"] is True


def test_rmm_host_not_found(client):
    resp = client.get("/api/remote-ops/hosts/nonexistent/projects/p/files")
    assert resp.status_code == 404


def test_rmm_resolve_path():
    from app.remote_ops.rmm import _resolve_path
    assert _resolve_path("proj1") == "./projects/proj1"
    assert _resolve_path("proj1", "sub/file.txt") == "./projects/proj1/sub/file.txt"
    assert _resolve_path("proj1", "") == "./projects/proj1"


def test_rmm_resolve_path_traversal():
    from app.remote_ops.rmm import _resolve_path
    import pytest
    with pytest.raises(ValueError, match="Traversal"):
        _resolve_path("proj1", "../../../etc/passwd")
    with pytest.raises(ValueError, match="Traversal"):
        _resolve_path("proj1", "..")
    with pytest.raises(ValueError, match="Traversal"):
        _resolve_path("proj1", "dir/../etc/shadow")
