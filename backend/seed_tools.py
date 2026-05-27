import httpx
base = "http://localhost:8000"

# Create MCP servers (like Nexus tools)
tools = [
    {"name": "Docker CLI", "command": "docker", "args": [], "tool_name": "docker-ps", "desc": "List containers"},
    {"name": "Git Ops", "command": "git", "args": [], "tool_name": "git-log", "desc": "Git operations"},
    {"name": "System Monitor", "command": "python3", "args": ["-c"], "tool_name": "sys-info", "desc": "System info"},
    {"name": "Network Scanner", "command": "python3", "args": ["-c"], "tool_name": "port-scan", "desc": "Port scanner"},
]

for t in tools:
    # Create server
    r = httpx.post(f"{base}/api/mcp/servers", json={
        "name": t["name"], "command": t["command"],
        "args": t["args"], "env": {},
    })
    if r.status_code == 201:
        srv = r.json()
        # Create tool
        r2 = httpx.post(f"{base}/api/mcp/servers/{srv['id']}/tools", json={
            "name": t["tool_name"], "description": t["desc"],
            "input_schema": {"command": "string"},
        })

# List what we have now
servers = httpx.get(f"{base}/api/mcp/servers").json()
print(f"MCP Servers: {len(servers)}")
for s in servers:
    tools_list = httpx.get(f"{base}/api/mcp/servers/{s['id']}/tools").json()
    print(f"  {s['name']}: {len(tools_list)} tools")

nodes = httpx.get(f"{base}/api/v1/agent/nodes").json()
print(f"Agent Nodes: {len(nodes)}")
for n in nodes:
    print(f"  {n['name']} [{n['status']}]")
