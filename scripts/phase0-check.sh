#!/usr/bin/env bash
# Phase 0 host prerequisites for frxagents + mt5-httpapi
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ok() { echo -e "${GREEN}OK${NC}  $1"; }
warn() { echo -e "${YELLOW}WARN${NC} $1"; }
fail() { echo -e "${RED}FAIL${NC} $1"; exit 1; }

echo "=== frxagents Phase 0 host check ==="

[[ -e /dev/kvm ]] && ok "/dev/kvm present" || fail "/dev/kvm missing — enable virtualization in BIOS"

groups | grep -q docker && ok "user in docker group" || warn "user not in docker group — run: sudo usermod -aG docker \$USER"

command -v docker >/dev/null && ok "docker: $(docker --version)" || fail "docker not installed"
docker compose version >/dev/null 2>&1 && ok "docker compose: $(docker compose version --short 2>/dev/null || docker compose version)" || fail "docker compose not available"

AVAIL_MB=$(free -m | awk '/^Mem:/ {print $7}')
if [[ "$AVAIL_MB" -lt 4096 ]]; then
  warn "available RAM ~${AVAIL_MB}MB — mt5-httpapi VM wants 4G; close other apps before 'make mt5-up'"
else
  ok "available RAM ~${AVAIL_MB}MB"
fi

DISK_GB=$(df -BG . | awk 'NR==2 {gsub(/G/,"",$4); print $4}')
[[ "$DISK_GB" -ge 25 ]] && ok "disk free ~${DISK_GB}GB" || warn "disk free ~${DISK_GB}GB — recommend 25GB+ for Windows VM + MT5"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MT5="$ROOT/infra/mt5-httpapi"

if [[ -f "$MT5/config/config.yaml" ]]; then
  ok "mt5 config.yaml exists"
else
  warn "missing $MT5/config/config.yaml — run: make mt5-config"
fi

if compgen -G "$MT5/mt5installers/mt5setup-*.exe" >/dev/null; then
  ok "MT5 installer found in mt5installers/"
else
  warn "no mt5setup-exness.exe — download from Exness dashboard → save as mt5installers/mt5setup-exness.exe"
fi

echo ""
echo "Next: make mt5-config  (if not done) → make mt5-up → open http://127.0.0.1:8006"
