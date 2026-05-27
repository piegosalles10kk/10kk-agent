import httpx
base = "http://localhost:8000"

# Create incident
r = httpx.post(f"{base}/api/itil/incidents", json={"title":"Test Steps","description":"Testing sub-items","priority":"p1","severity":"high","source":"test"})
inc = r.json()
print(f"1. Incident: {inc['id'][:8]}")

# Get linked ticket
tasks = httpx.get(f"{base}/api/pipelines/tasks/board").json()
ticket = [t for t in tasks if t.get("itil_incident_id") == inc["id"]][0]
print(f"2. Ticket: {ticket['id'][:8]} status={ticket['status']}")

# Add steps
r1 = httpx.post(f"{base}/api/pipelines/tasks/{ticket['id']}/steps", json={"title":"Passo 1: Analise inicial"})
r2 = httpx.post(f"{base}/api/pipelines/tasks/{ticket['id']}/steps", json={"title":"Passo 2: Execucao","description":"Executar correcao"})
r3 = httpx.post(f"{base}/api/pipelines/tasks/{ticket['id']}/steps", json={"title":"Passo 3: Validacao"})
print(f"3. Steps created: {r1.status_code}, {r2.status_code}, {r3.status_code}")

# Get steps
steps = httpx.get(f"{base}/api/pipelines/tasks/{ticket['id']}/steps").json()
print(f"4. Steps count: {len(steps)}")
for s in steps:
    print(f"   - {s['step_order']}: {s['title']} [{s['status']}]")

# Complete step 1
s1 = steps[0]
httpx.patch(f"{base}/api/pipelines/tasks/{ticket['id']}/steps/{s1['id']}", json={"status":"completed","output":"Analise concluida"})

# Start step 2
s2 = steps[1]
httpx.patch(f"{base}/api/pipelines/tasks/{ticket['id']}/steps/{s2['id']}", json={"status":"in_progress"})

# Check final state
steps2 = httpx.get(f"{base}/api/pipelines/tasks/{ticket['id']}/steps").json()
print(f"5. Final step statuses:")
for s in steps2:
    extra = ""
    if s.get("output"): extra = f" output={s['output'][:40]}"
    if s.get("started_at"): extra += " started"
    if s.get("completed_at"): extra += " completed"
    print(f"   - {s['title']}: {s['status']}{extra}")
