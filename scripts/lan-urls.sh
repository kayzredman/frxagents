#!/usr/bin/env bash
# Print LAN URLs for frxagents UIs (run on the host).
set -euo pipefail

pick_ip() {
  hostname -I 2>/dev/null | awk '{print $1}'
}

IP="${LAN_IP:-$(pick_ip)}"
if [[ -z "$IP" ]]; then
  echo "Could not detect LAN IP. Set LAN_IP=192.168.x.x and re-run."
  exit 1
fi

cat <<EOF
frxagents — open on other devices (same Wi‑Fi/LAN):

  Trading desk:  http://${IP}:8503
  Streamlit:     http://${IP}:8501
  API:           http://${IP}:8502
  Grafana:       http://${IP}:3000
  Prometheus:    http://${IP}:9090

Dev desk (make desk-dev): http://${IP}:5173

Sign in with dashboard credentials from .env
EOF
