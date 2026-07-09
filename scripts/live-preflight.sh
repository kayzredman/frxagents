#!/usr/bin/env bash
# Preflight checks before starting live trading stack.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f .env.live ]]; then
  echo "ERROR: missing .env.live — copy config/live.env.example to .env.live and configure."
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
# shellcheck disable=SC1091
source .env.live
set +a

if [[ "${TRADING_MODE:-}" != "live" ]]; then
  echo "ERROR: TRADING_MODE must be 'live' in .env.live"
  exit 1
fi

if [[ "${LIVE_CONFIRM:-}" != "yes" ]]; then
  echo "ERROR: Set LIVE_CONFIRM=yes in .env.live to acknowledge real-money trading."
  exit 1
fi

if [[ "${MT5_API_URL:-}" != *"/exness/live"* ]]; then
  echo "ERROR: MT5_API_URL must point to exness/live terminal"
  exit 1
fi

API_BASE="${API_BASE:-http://127.0.0.1:8502}"
PROMO=$(curl -sf -u "${DASHBOARD_USER}:${DASHBOARD_PASSWORD//@/%40}" "$API_BASE/promotion" 2>/dev/null || true)

if [[ -z "$PROMO" ]]; then
  echo "WARN: could not reach API at $API_BASE/promotion — is demo stack running?"
  if [[ "${LIVE_FORCE:-}" != "yes" ]]; then
    echo "ERROR: start demo stack first or set LIVE_FORCE=yes (dangerous)"
    exit 1
  fi
elif [[ "${LIVE_FORCE:-}" != "yes" ]]; then
  READY=$(echo "$PROMO" | python3 -c "import sys,json; print(json.load(sys.stdin).get('ready_for_live_review', False))" 2>/dev/null || echo "False")
  if [[ "$READY" != "True" ]]; then
    echo "ERROR: promotion gates not passed. Demo soak incomplete."
    echo "       Check: curl -u user:pass $API_BASE/promotion"
    echo "       Override: LIVE_FORCE=yes in .env.live (not recommended)"
    exit 1
  fi
fi

# MT5 live terminal ping (via host if nginx published)
HOST_MT5="${HOST_MT5_URL:-http://127.0.0.1:8888/exness/live}"
PING_CODE=$(curl -sf -o /dev/null -w "%{http_code}" \
  -H "Authorization: Bearer ${MT5_API_TOKEN}" \
  "$HOST_MT5/ping" 2>/dev/null || echo "000")

if [[ "$PING_CODE" != "200" ]]; then
  echo "ERROR: MT5 live API not reachable at $HOST_MT5/ping (HTTP $PING_CODE)"
  echo "       Add live terminal to mt5-httpapi config.yaml and restart MT5 stack."
  exit 1
fi

echo "Live preflight PASSED"
echo "  Symbols: ${ACTIVE_SYMBOLS}"
echo "  Manual approve: ${MANUAL_APPROVE}"
echo "  Magic: ${MAGIC_NUMBER}"
