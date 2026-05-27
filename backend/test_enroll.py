import httpx, json
base = "http://localhost:8000"

r = httpx.post(f"{base}/api/v1/agent/nodes", json={"name": "Test-Server-01"})
d = r.json()
node = d["data"]["node"]
enroll_token = d["data"]["enrollToken"]
print(f"Node: {node['name']} id={node['id'][:8]}")
print(f"EnrollToken valid: {len(enroll_token) > 10}")

r2 = httpx.post(f"{base}/api/v1/agent/enroll", headers={"Authorization": f"Bearer {enroll_token}"})
d2 = r2.json()
agent_token = d2["data"]["nodeToken"]
print(f"AgentToken valid: {len(agent_token) > 10}")

r3 = httpx.get(f"{base}/api/v1/agent/nodes")
print(f"Nodes count: {len(r3.json())}")
for n in r3.json():
    print(f"  {n['name']} [{n['status']}]")
