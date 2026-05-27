import httpx
base = "http://localhost:8000"

r = httpx.post(f"{base}/api/itil/incidents", json={"title":"Full Flow Test","description":"Testing","priority":"p1","severity":"high","source":"monitor"})
inc = r.json()
print(f"1. Created incident: {inc['id'][:8]}")

r2 = httpx.post(f"{base}/api/itil/incidents/{inc['id']}/assign", json={"assigned_department_id":"dep-1"})
print(f"2. Assigned: {r2.status_code}")

tasks = httpx.get(f"{base}/api/pipelines/tasks/board").json()
t = [x for x in tasks if x.get("itil_incident_id") == inc["id"]]
if t:
    task = t[0]
    print(f"3. Task: {task['title']} | status={task['status']} | evidence={len(task.get('evidence_log') or [])}")

# 4. Add analyzing comment
r3 = httpx.post(f"{base}/api/itil/incidents/{inc['id']}/comments", json={"author_name":"Agent 7","author_type":"agent","content":"Analyzing root cause..."})
print(f"4. Comment added: {r3.status_code}")

tasks2 = httpx.get(f"{base}/api/pipelines/tasks/board").json()
t2 = [x for x in tasks2 if x.get("itil_incident_id") == inc["id"]]
if t2:
    print(f"5. After comment - status={t2[0]['status']} | evidence={len(t2[0].get('evidence_log') or [])}")

# 6. Resolve
r4 = httpx.post(f"{base}/api/itil/incidents/{inc['id']}/resolve")
print(f"6. Resolved: {r4.status_code}")

tasks3 = httpx.get(f"{base}/api/pipelines/tasks/board").json()
t3 = [x for x in tasks3 if x.get("itil_incident_id") == inc["id"]]
if t3:
    print(f"7. Final - status={t3[0]['status']} | evidence={len(t3[0].get('evidence_log') or [])}")
