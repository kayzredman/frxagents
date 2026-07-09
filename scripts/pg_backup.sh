#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${BACKUP_DIR:-$ROOT/data/backups}"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
mkdir -p "$OUT_DIR"

if docker compose -f "$ROOT/docker-compose.yml" ps postgres 2>/dev/null | grep -q Up; then
  docker compose -f "$ROOT/docker-compose.yml" exec -T postgres \
    pg_dump -U frx frxagents | gzip > "$OUT_DIR/frxagents_${STAMP}.sql.gz"
  echo "Backup: $OUT_DIR/frxagents_${STAMP}.sql.gz"
else
  echo "postgres container not running" >&2
  exit 1
fi

# prune backups older than 30 days
find "$OUT_DIR" -name 'frxagents_*.sql.gz' -mtime +30 -delete 2>/dev/null || true
