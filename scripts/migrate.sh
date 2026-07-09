#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DB_URL="${DATABASE_URL:-postgresql://frx:frx@127.0.0.1:5432/frxagents}"

for f in "$ROOT"/db/migrations/*.sql; do
  echo "Applying $(basename "$f")..."
  psql "$DB_URL" -f "$f"
done

echo "Migrations complete."
