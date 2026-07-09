from __future__ import annotations

import json
import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row

from core.config import Settings


def connect(settings: Settings) -> psycopg.Connection:
    return psycopg.connect(settings.database_url, autocommit=True, row_factory=dict_row)


def log_event(
    conn: psycopg.Connection,
    event_type: str,
    payload: dict[str, Any],
    *,
    aggregate_id: str | None = None,
    strategy_name: str | None = None,
    strategy_version: str | None = None,
    git_commit: str | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO events (event_type, aggregate_id, payload, strategy_name, strategy_version, git_commit)
            VALUES (%s, %s, %s::jsonb, %s, %s, %s)
            """,
            (
                event_type,
                aggregate_id,
                json.dumps(payload),
                strategy_name,
                strategy_version,
                git_commit,
            ),
        )


def log_decision(
    conn: psycopg.Connection,
    decision_id: uuid.UUID,
    *,
    symbol: str,
    timeframe: str,
    strategy_name: str,
    strategy_version: str,
    regime: str,
    signal_action: str,
    signal_meta: dict[str, Any],
    parameters: dict[str, Any],
    risk_status: str | None,
    risk_reason: str | None,
    mode: str,
    git_commit: str,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO decisions (
                id, symbol, timeframe, strategy_name, strategy_version, regime,
                signal_action, signal_meta, parameters, risk_status, risk_reason,
                git_commit, mode
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s)
            ON CONFLICT (id) DO NOTHING
            """,
            (
                str(decision_id),
                symbol,
                timeframe,
                strategy_name,
                strategy_version,
                regime,
                signal_action,
                json.dumps(signal_meta),
                json.dumps(parameters),
                risk_status,
                risk_reason,
                git_commit,
                mode,
            ),
        )


def order_exists_for_decision(conn: psycopg.Connection, decision_id: uuid.UUID) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM orders WHERE decision_id = %s AND retcode = 10009 LIMIT 1",
            (str(decision_id),),
        )
        return cur.fetchone() is not None


def log_order(
    conn: psycopg.Connection,
    order_id: uuid.UUID,
    decision_id: uuid.UUID,
    *,
    symbol: str,
    side: str,
    volume: float,
    sl: float | None,
    tp: float | None,
    mt5_ticket: int | None,
    retcode: int | None,
    lifecycle_state: str,
    raw: dict[str, Any],
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO orders (
                id, decision_id, symbol, side, volume, sl, tp,
                mt5_ticket, retcode, lifecycle_state, raw
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
            """,
            (
                str(order_id),
                str(decision_id),
                symbol,
                side,
                volume,
                sl,
                tp,
                mt5_ticket,
                retcode,
                lifecycle_state,
                json.dumps(raw),
            ),
        )


def recent_decisions(conn: psycopg.Connection, limit: int = 20) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, ts, symbol, strategy_name, regime, signal_action,
                   risk_status, risk_reason
            FROM decisions
            ORDER BY ts DESC
            LIMIT %s
            """,
            (limit,),
        )
        return list(cur.fetchall())
