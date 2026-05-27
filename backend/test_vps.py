import httpx
base = "http://localhost:8000"

# Create host
r = httpx.post(f"{base}/api/remote-ops/hosts", json={
    "name": "VPS 2.24.211.153",
    "host": "2.24.211.153",
    "port": 22,
    "username": "root",
    "ssh_key_path": "/root/.ssh/id_ed25519",
})
host = r.json()
print(f"Host criado: {host['id'][:8]} {r.status_code}")

# Test connection
r2 = httpx.post(f"{base}/api/remote-ops/hosts/{host['id']}/test")
print(f"Test: {r2.json()}")

# Run docker ps
r3 = httpx.post(f"{base}/api/remote-ops/run", json={
    "host_id": host['id'],
    "command": "docker ps --format '{{.Names}} {{.Status}}'",
})
print(f"docker ps ({r3.status_code}):")
data = r3.json()
print(data.get("stdout", data.get("stderr", "no output"))[:1000])
