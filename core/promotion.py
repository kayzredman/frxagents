from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

import psycopg
import redis

from core.config import Settings
from services.reconciliation.outcomes import soak_metrics

PROMOTION_KEY = "frx:promotion:status"


def max_drawdown_from_snapshots(conn: psycopg.Connection, days: int = 30) -> float:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT equity::float FROM account_snapshots
            WHERE ts >= now() - make_interval(days => %s)
            ORDER BY ts
            """,
            (days,),
        )
        equities = [row["equity"] for row in cur.fetchall() if row.get("equity") is not None]
    if not equities:
        return 0.0
    peak = equities[0]
    max_dd = 0.0
    for eq in equities:
        peak = max(peak, eq)
        if peak > 0:
            max_dd = max(max_dd, (peak - eq) / peak * 100)
    return round(max_dd, 2)


def compute_promotion(conn: psycopg.Connection, rds: redis.Redis, settings: Settings) -> dict[str, Any]:
    m = soak_metrics(conn)
    max_dd = max_drawdown_from_snapshots(conn)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(DISTINCT ts) AS ok_days
            FROM reconciliations
            WHERE status = 'OK' AND ts >= CURRENT_DATE - INTERVAL '7 days'
            """
        )
        row = cur.fetchone() or {}
        recon_ok_days = int(row.get("ok_days") or 0)

        cur.execute(
            """
            SELECT COUNT(*) AS drift_days
            FROM reconciliations
            WHERE status = 'DRIFT' AND ts >= CURRENT_DATE - INTERVAL '7 days'
            """
        )
        drift_row = cur.fetchone() or {}
        drift_days = int(drift_row.get("drift_days") or 0)

    gates = {
        "trades_30": m["trades"] >= 30,
        "profit_factor_1_2": (m.get("profit_factor") or 0) >= 1.2,
        "max_drawdown_8pct": max_dd <= 8.0,
        "reconciliation_7d": recon_ok_days >= 7 and drift_days == 0,
        "mt5_healthy": rds.get("frx:mt5:healthy") == "true",
        "not_halted": rds.get("frx:halt") != "true",
    }
    passed = sum(1 for v in gates.values() if v)
    return {
        "metrics": {**m, "max_drawdown_pct": max_dd},
        "gates": gates,
        "gates_passed": passed,
        "gates_total": len(gates),
        "ready_for_live_review": all(gates.values()),
        "reconciliation_ok_days_7d": recon_ok_days,
        "reconciliation_drift_days_7d": drift_days,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def save_daily_snapshot(conn: psycopg.Connection, status: dict[str, Any]) -> None:
    today = date.today()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO promotion_snapshots (snapshot_date, metrics, gates, ready)
            VALUES (%s, %s::jsonb, %s::jsonb, %s)
            ON CONFLICT (snapshot_date) DO UPDATE SET
                metrics = EXCLUDED.metrics,
                gates = EXCLUDED.gates,
                ready = EXCLUDED.ready,
                ts = now()
            """,
            (
                today,
                json.dumps(status.get("metrics", {})),
                json.dumps(status.get("gates", {})),
                status.get("ready_for_live_review", False),
            ),
        )


def refresh_promotion(conn: psycopg.Connection, rds: redis.Redis, settings: Settings) -> dict[str, Any]:
    status = compute_promotion(conn, rds, settings)
    rds.set(PROMOTION_KEY, json.dumps(status))
    save_daily_snapshot(conn, status)
    return status
