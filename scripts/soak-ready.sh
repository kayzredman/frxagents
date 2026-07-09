#!/usr/bin/env bash
# Pre-soak checks: MT5 reachable, clear auto halt when bridge is healthy.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

set -a && . ./.env && set +a

echo "== frxagents soak-ready =="

if curl -sf -H "Authorization: Bearer ${MT5_API_TOKEN}" "${MT5_API_URL%/}/ping" >/dev/null 2>&1; then
  echo "MT5 API: OK (${MT5_API_URL})"
else
  echo "MT5 API: DOWN — run make mt5-up && make mt5-status"
  exit 1
fi

docker compose exec -T redis redis-cli SET frx:mt5:healthy true >/dev/null
docker compose exec -T redis redis-cli SET frx:mt5:failures 0 >/dev/null

MANUAL=$(docker compose exec -T redis redis-cli GET frx:halt:manual | tr -d '\r')
HALT=$(docker compose exec -T redis redis-cli GET frx:halt | tr -d '\r')
if [[ "$MANUAL" == "true" ]]; then
  echo "Halt: ON (manual) — clear from desk only when you intend to resume."
elif [[ "$HALT" == "true" ]]; then
  echo "Auto halt was ON — clearing for soak (MT5 OK)."
  docker compose exec -T redis redis-cli SET frx:halt false >/dev/null
  docker compose exec -T redis redis-cli DEL frx:halt:reason >/dev/null
  docker compose exec -T redis redis-cli SET frx:halt:ok_streak 0 >/dev/null
else
  echo "Halt: off"
fi

echo ""
echo "Demo soak checklist:"
echo "  - Trade session: 07:00–20:00 UTC (watchdog lenient off-hours)"
echo "  - Active symbols: ${ACTIVE_SYMBOLS:-XAUUSDm,EURUSDm}"
echo "  - Assessment:    curl -u user:pass http://127.0.0.1:8502/assessment"
echo "  - Live:          BLOCKED until all gates pass + manual review"
echo ""
bash scripts/lan-urls.sh
