#!/bin/bash
# 10KK Agent Installer — idêntico ao Nexus
set -e

TOKEN=""
MASTER=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --token) TOKEN="$2"; shift 2 ;;
    --master) MASTER="$2"; shift 2 ;;
    *) shift ;;
  esac
done

if [ -z "$TOKEN" ] || [ -z "$MASTER" ]; then
    echo "Uso: bash install.sh --token <enrollToken> --master <wss://backend/ws/agent>"
    exit 1
fi

echo "[10KK] Instalando Nexus Agent..."
INSTALL_DIR="/opt/10kk-agent"
mkdir -p "$INSTALL_DIR"
pkill -f nexus-agent 2>/dev/null || true

BASE_URL=$(echo "$MASTER" | sed 's|ws://|http://|' | sed 's|wss://|https://|' | sed 's|/ws/agent||')

# Download binary
curl -sL "${BASE_URL}/downloads/nexus-agent-linux" -o "$INSTALL_DIR/nexus-agent"
chmod +x "$INSTALL_DIR/nexus-agent"

# Enroll with master to get permanent token
echo "[10KK] Enrolando..."
AGENT_TOKEN=$(curl -s -X POST "${BASE_URL}/api/v1/agent/enroll" \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "Content-Type: application/json" | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['nodeToken'])" 2>/dev/null || echo "${TOKEN}")

# Install as systemd service
if command -v systemctl &>/dev/null; then
    "$INSTALL_DIR/nexus-agent" -service install -token "${AGENT_TOKEN}" -master "${MASTER}"
    systemctl start nexus-agent 2>/dev/null || "$INSTALL_DIR/nexus-agent" -service start
    echo "[10KK] Agente instalado como servico systemd."
else
    nohup "$INSTALL_DIR/nexus-agent" -token "${AGENT_TOKEN}" -master "${MASTER}" &
    echo "[10KK] Agente iniciado em background (PID $!)."
fi

echo "[10KK] Instalacao concluida."
