import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.mcp.models import PatchStatus

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_mcp.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


# --- helpers ---

def make_server(name="Test Server", command="npx"):
    return client.post("/api/mcp/servers", json={"name": name, "command": command}).json()


def make_tool(server_id, name="list_files"):
    return client.post(
        f"/api/mcp/servers/{server_id}/tools",
        json={"server_id": server_id, "name": name, "description": "Lists files"},
    ).json()


def make_agent_run(db_session=None):
    # We need a valid agent_run_id; create a stub via a direct insert or use a fake UUID
    # For tests we'll use a fixed UUID that won't violate FK since SQLite doesn't enforce FK by default
    return "00000000-0000-0000-0000-000000000001"


# --- Servers ---

def test_create_mcp_server():
    response = client.post(
        "/api/mcp/servers",
        json={
            "name": "Local Filesystem",
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", "/users/test"],
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Local Filesystem"
    assert data["command"] == "npx"
    assert data["is_active"] is True


def test_list_servers():
    make_server("Server A")
    make_server("Server B")
    resp = client.get("/api/mcp/servers")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_toggle_server():
    server = make_server()
    assert server["is_active"] is True
    resp = client.post(f"/api/mcp/servers/{server['id']}/toggle")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False
    # toggle back
    resp2 = client.post(f"/api/mcp/servers/{server['id']}/toggle")
    assert resp2.json()["is_active"] is True


def test_toggle_server_not_found():
    resp = client.post("/api/mcp/servers/nonexistent/toggle")
    assert resp.status_code == 404


# --- Tools ---

def test_create_tool():
    server = make_server()
    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "read_file",
            "description": "Reads a file",
            "is_sensitive": True,
            "requires_approval": True,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "read_file"
    assert data["is_sensitive"] is True
    assert data["requires_approval"] is True
    assert data["server_id"] == server["id"]


def test_list_tools():
    server = make_server()
    make_tool(server["id"], "tool_a")
    make_tool(server["id"], "tool_b")
    resp = client.get(f"/api/mcp/servers/{server['id']}/tools")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_tools_server_not_found():
    resp = client.get("/api/mcp/servers/nonexistent/tools")
    assert resp.status_code == 404


def test_get_tool():
    server = make_server()
    tool = make_tool(server["id"])
    resp = client.get(f"/api/mcp/tools/{tool['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == tool["id"]


def test_get_tool_not_found():
    resp = client.get("/api/mcp/tools/nonexistent")
    assert resp.status_code == 404


# --- Permissions ---

def test_grant_permission():
    server = make_server()
    tool = make_tool(server["id"])
    resp = client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={"permission_level": "read_write", "granted_by": "admin"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["permission_level"] == "read_write"
    assert data["is_active"] is True
    assert data["tool_id"] == tool["id"]


def test_list_permissions():
    server = make_server()
    tool = make_tool(server["id"])
    client.post(f"/api/mcp/tools/{tool['id']}/permissions", json={"permission_level": "read_only"})
    client.post(f"/api/mcp/tools/{tool['id']}/permissions", json={"permission_level": "execute"})
    resp = client.get(f"/api/mcp/tools/{tool['id']}/permissions")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_revoke_permission():
    server = make_server()
    tool = make_tool(server["id"])
    perm = client.post(
        f"/api/mcp/tools/{tool['id']}/permissions", json={"permission_level": "admin"}
    ).json()
    resp = client.patch(f"/api/mcp/permissions/{perm['id']}/revoke")
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


def test_revoke_permission_not_found():
    resp = client.patch("/api/mcp/permissions/nonexistent/revoke")
    assert resp.status_code == 404


# --- Patches ---

def test_list_patches_empty():
    response = client.get("/api/mcp/patches")
    assert response.status_code == 200
    assert response.json() == []


def test_create_patch():
    run_id = make_agent_run()
    resp = client.post(
        "/api/mcp/patches",
        json={"agent_run_id": run_id, "file_path": "/src/main.py", "diff_content": "@@ -1 +1 @@\n-old\n+new"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["file_path"] == "/src/main.py"
    assert data["status"] == "pending"


def test_review_patch_approved():
    run_id = make_agent_run()
    patch = client.post(
        "/api/mcp/patches",
        json={"agent_run_id": run_id, "file_path": "/src/utils.py", "diff_content": "diff"},
    ).json()
    resp = client.post(f"/api/mcp/patches/{patch['id']}/review", json={"decision": "approved"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


def test_review_patch_rejected():
    run_id = make_agent_run()
    patch = client.post(
        "/api/mcp/patches",
        json={"agent_run_id": run_id, "file_path": "/src/config.py", "diff_content": "diff"},
    ).json()
    resp = client.post(
        f"/api/mcp/patches/{patch['id']}/review", json={"decision": "rejected", "comment": "Bad change"}
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_review_patch_not_found():
    response = client.post("/api/mcp/patches/invalid-id/review", json={"decision": "approved"})
    assert response.status_code == 404


def test_filter_patches_by_status():
    run_id = make_agent_run()
    patch = client.post(
        "/api/mcp/patches",
        json={"agent_run_id": run_id, "file_path": "/a.py", "diff_content": "d"},
    ).json()
    client.post(f"/api/mcp/patches/{patch['id']}/review", json={"decision": "approved"})
    resp = client.get("/api/mcp/patches?status=approved")
    assert resp.status_code == 200
    assert all(p["status"] == "approved" for p in resp.json())


# --- File Logs ---

def test_file_logs_list():
    response = client.get("/api/mcp/file-logs")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


# --- MCP Executor Tests ---

def test_executor_command_not_found():
    """Test that executor handles command-not-found gracefully."""
    server_resp = client.post(
        "/api/mcp/servers",
        json={
            "name": "Bad Server",
            "command": "nonexistent_command_xyz",
            "args": [],
        },
    )
    assert server_resp.status_code == 201
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "bad_tool",
            "description": "Tool with bad command",
        },
    )
    assert tool_resp.status_code == 201
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "bad_tool", "input_params": {}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == -1
    assert "not found" in data["stderr"].lower() or "command not found" in data["stderr"].lower()


def test_executor_with_echo_command():
    """Test execution of a real echo command via subprocess."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "echo Hello MCP"]
    else:
        command = "echo"
        args = ["Hello MCP"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={
            "name": "Echo Server",
            "command": command,
            "args": args,
        },
    )
    assert server_resp.status_code == 201
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "echo_tool",
            "description": "Echoes input",
        },
    )
    assert tool_resp.status_code == 201
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "echo_tool", "input_params": {"text": "hello"}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["exit_code"] == 0
    assert "Hello MCP" in data["stdout"] or "hello" in data["stdout"].lower()
    assert data["execution_time_ms"] >= 0
    assert data["timed_out"] is False


def test_execute_endpoint_server_not_found():
    resp = client.post(
        "/api/mcp/servers/nonexistent/tools/any-tool/execute",
        json={"tool_name": "test", "input_params": {}},
    )
    assert resp.status_code == 404


def test_execute_endpoint_tool_not_found():
    server = make_server("PermissionServer", "cmd")
    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/nonexistent/execute",
        json={"tool_name": "test", "input_params": {}},
    )
    assert resp.status_code == 404


def test_execute_endpoint_server_inactive():
    server = make_server("InactiveServer", "cmd")
    tool = make_tool(server["id"], "some_tool")

    client.post(f"/api/mcp/servers/{server['id']}/toggle")

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "some_tool", "input_params": {}},
    )
    assert resp.status_code == 400


def test_execute_endpoint_tool_inactive():
    server = make_server("ActiveServer", "cmd")
    tool = make_tool(server["id"], "inactive_tool")

    # Reactivate server, deactivate tool by creating a new inactive one
    tool2_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "disabled_tool",
            "description": "Inactive tool",
            "is_active": False,
        },
    )
    assert tool2_resp.status_code == 201
    tool2 = tool2_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool2['id']}/execute",
        json={"tool_name": "disabled_tool", "input_params": {}},
    )
    assert resp.status_code == 400


def test_permission_check_denied():
    """Test that execution is denied when permission level is insufficient."""
    server = make_server("PermServer", "cmd")
    tool = make_tool(server["id"], "restricted_tool")

    perm_resp = client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={
            "permission_level": "read_only",
            "agent_id": "test-agent-1",
        },
    )
    assert perm_resp.status_code == 201

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "restricted_tool",
            "input_params": {},
            "agent_id": "test-agent-1",
        },
    )
    assert resp.status_code == 403


def test_permission_check_allowed_execute():
    """Test that execution is allowed with execute permission level."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "echo allowed"]
    else:
        command = "echo"
        args = ["allowed"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "PermServer2", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={"server_id": server["id"], "name": "allowed_tool", "description": "Allowed"},
    )
    tool = tool_resp.json()

    client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={"permission_level": "execute", "agent_id": "test-agent-2"},
    )

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "allowed_tool",
            "input_params": {},
            "agent_id": "test-agent-2",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "allowed" in data["stdout"].lower()


def test_permission_check_allowed_admin():
    """Test that execution is allowed with admin permission level."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "echo admin_ok"]
    else:
        command = "echo"
        args = ["admin_ok"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "PermServer3", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={"server_id": server["id"], "name": "admin_tool", "description": "Admin"},
    )
    tool = tool_resp.json()

    client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={"permission_level": "admin", "agent_id": "test-agent-3"},
    )

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "admin_tool",
            "input_params": {},
            "agent_id": "test-agent-3",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "admin_ok" in data["stdout"].lower()


def test_permission_check_revoked():
    """Test that a revoked permission denies execution."""
    server = make_server("RevokeServer", "cmd")
    tool = make_tool(server["id"], "revoked_tool")

    perm_resp = client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={"permission_level": "execute", "agent_id": "test-agent-revoked"},
    )
    perm = perm_resp.json()

    client.patch(f"/api/mcp/permissions/{perm['id']}/revoke")

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "revoked_tool",
            "input_params": {},
            "agent_id": "test-agent-revoked",
        },
    )
    assert resp.status_code == 403


def test_executor_stdin_json_input():
    """Test that the executor passes input_params as JSON via stdin."""
    import sys
    python_exe = sys.executable
    command = python_exe
    args = ["-c", "import sys; print(sys.stdin.read())"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "StdinServer", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "stdin_tool",
            "description": "Reads stdin",
            "input_schema": {
                "type": "object",
                "properties": {"msg": {"type": "string"}},
            },
        },
    )
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "stdin_tool",
            "input_params": {"msg": "test_value_abc"},
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    combined = (data["stdout"] + " " + data["stderr"]).lower()
    assert "test_value_abc" in combined


def test_executor_output_structure():
    """Test that execution result has all required fields."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "echo structured"]
    else:
        command = "echo"
        args = ["structured"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "StructServer", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={"server_id": server["id"], "name": "struct_tool", "description": "Struct"},
    )
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "struct_tool", "input_params": {}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "stdout" in data
    assert "stderr" in data
    assert "exit_code" in data
    assert "execution_time_ms" in data
    assert "timed_out" in data
    assert isinstance(data["exit_code"], int)
    assert isinstance(data["execution_time_ms"], (int, float))
    assert isinstance(data["timed_out"], bool)


def test_executor_timeout_handling():
    """Test that timeout is handled when a command hangs."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "ping", "-n", "30", "127.0.0.1"]
    else:
        command = "sleep"
        args = ["10"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "TimeoutServer", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={
            "server_id": server["id"],
            "name": "slow_tool",
            "description": "Very slow tool",
        },
    )
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "slow_tool",
            "input_params": {},
            "timeout": 2.0,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["timed_out"] is True or data["exit_code"] != 0


def test_executor_tool_name_mismatch():
    """Test that tool_name in body must match the tool_id."""
    server = make_server("MismatchServer", "cmd")
    tool = make_tool(server["id"], "actual_name")

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "wrong_name", "input_params": {}},
    )
    assert resp.status_code == 400


def test_executor_empty_tool_name():
    """Test that empty tool_name falls back to the tool record name."""
    import sys
    if sys.platform == "win32":
        command = "cmd"
        args = ["/c", "echo fallback"]
    else:
        command = "echo"
        args = ["fallback"]

    server_resp = client.post(
        "/api/mcp/servers",
        json={"name": "FallbackServer", "command": command, "args": args},
    )
    server = server_resp.json()

    tool_resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools",
        json={"server_id": server["id"], "name": "fallback_tool", "description": "Fb"},
    )
    tool = tool_resp.json()

    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={"tool_name": "", "input_params": {}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "fallback" in data["stdout"].lower()


def test_executor_agent_id_permission_filtering():
    """Test that permission check correctly filters by agent_id."""
    server = make_server("AgentFilterServer", "cmd")
    tool = make_tool(server["id"], "filtered_tool")

    # Grant execute to agent-A only
    client.post(
        f"/api/mcp/tools/{tool['id']}/permissions",
        json={"permission_level": "execute", "agent_id": "agent-A"},
    )

    # agent-B should be denied
    resp = client.post(
        f"/api/mcp/servers/{server['id']}/tools/{tool['id']}/execute",
        json={
            "tool_name": "filtered_tool",
            "input_params": {},
            "agent_id": "agent-B",
        },
    )
    assert resp.status_code == 403
