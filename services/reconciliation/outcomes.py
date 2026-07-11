from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import psycopg

from core.config import Settings


def deal_already_recorded(conn: psycopg.Connection, deal_ticket: int) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM fills WHERE deal_ticket = %s LIMIT 1",
            (deal_ticket,),
        )
        return cur.fetchone() is not None


def record_exit_deal(
    conn: psycopg.Connection,
    deal: dict[str, Any],
    settings: Settings,
) -> None:
    profit = float(deal.get("profit", 0))
    symbol = deal.get("symbol", "")
    ticket = int(deal.get("ticket", 0))
    position_id = deal.get("position_id") or deal.get("position")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT o.id, o.decision_id
            FROM orders o
            WHERE o.mt5_ticket = %s OR o.raw::text LIKE %s
            ORDER BY o.ts DESC
            LIMIT 1
            """,
            (position_id, f"%{position_id}%"),
        )
        row = cur.fetchone()
        order_id = row["id"] if row else None
        decision_id = row["decision_id"] if row else None

        cur.execute(
            """
            INSERT INTO fills (order_id, ts, deal_ticket, price, profit, raw)
            VALUES (%s, to_timestamp(%s), %s, %s, %s, %s::jsonb)
            """,
            (
                order_id,
                int(deal.get("time", 0)),
                ticket,
                deal.get("price"),
                profit,
                json.dumps(deal),
            ),
        )

        outcome = "win" if profit > 0 else "loss" if profit < 0 else "breakeven"
        cur.execute(
            """
            INSERT INTO trade_outcomes (decision_id, outcome, pnl, exit_reason, lessons)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            """,
            (
                decision_id,
                outcome,
                profit,
                deal.get("comment") or "closed",
                json.dumps({"symbol": symbol, "deal_ticket": ticket}),
            ),
        )


def sync_deals(
    conn: psycopg.Connection,
    deals: list[dict[str, Any]],
    settings: Settings,
) -> list[dict[str, Any]]:
    """Return newly recorded exit deals for cooldown tracking."""
    recorded: list[dict[str, Any]] = []
    magic = settings.magic_number
    for deal in deals:
        if int(deal.get("magic", 0)) != magic:
            continue
        # MT5 deal entry: 0=IN, 1=OUT, 2=INOUT, 3=OUT_BY
        entry = int(deal.get("entry", -1))
        if entry not in (1, 2, 3):
            continue
        ticket = int(deal.get("ticket", 0))
        if ticket <= 0 or deal_already_recorded(conn, ticket):
            continue
        record_exit_deal(conn, deal, settings)
        recorded.append(deal)
    return recorded


def utc_day_start_ts(now: datetime | None = None) -> int:
    """Unix timestamp for 00:00:00 UTC on the given day (default: today)."""
    now = now or datetime.now(timezone.utc)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(day_start.timestamp())


def db_pnl_today(conn: psycopg.Connection) -> float:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(SUM(pnl), 0) AS total
            FROM trade_outcomes
            WHERE ts >= date_trunc('day', now() AT TIME ZONE 'UTC')
            """
        )
        row = cur.fetchone()
        return float(row["total"] if row else 0)


def api_pnl_from_deals(
    deals: list[dict[str, Any]],
    magic: int,
    *,
    since_ts: int | None = None,
) -> float:
    total = 0.0
    for deal in deals:
        if since_ts is not None and int(deal.get("time", 0)) < since_ts:
            continue
        if int(deal.get("magic", 0)) != magic:
            continue
        entry = int(deal.get("entry", -1))
        if entry in (1, 2, 3):
            total += float(deal.get("profit", 0))
    return total


def save_reconciliation(
    conn: psycopg.Connection,
    *,
    api_pnl: float,
    db_pnl: float,
    status: str,
) -> None:
    today = datetime.now(timezone.utc).date()
    delta = round(api_pnl - db_pnl, 4)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO reconciliations (ts, api_pnl, db_pnl, delta, status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (today, api_pnl, db_pnl, delta, status),
        )


def soak_metrics(conn: psycopg.Connection) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS trades,
                COUNT(*) FILTER (WHERE outcome = 'win') AS wins,
                COUNT(*) FILTER (WHERE outcome = 'loss') AS losses,
                COALESCE(SUM(pnl), 0) AS total_pnl,
                COALESCE(SUM(pnl) FILTER (WHERE outcome = 'win'), 0) AS gross_profit,
                COALESCE(ABS(SUM(pnl) FILTER (WHERE outcome = 'loss')), 0) AS gross_loss
            FROM trade_outcomes
            """
        )
        row = cur.fetchone() or {}
        trades = int(row.get("trades") or 0)
        wins = int(row.get("wins") or 0)
        losses = int(row.get("losses") or 0)
        total_pnl = float(row.get("total_pnl") or 0)
        gross_profit = float(row.get("gross_profit") or 0)
        gross_loss = float(row.get("gross_loss") or 0)
        win_rate = (wins / trades * 100) if trades else 0.0
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else None
        return {
            "trades": trades,
            "wins": wins,
            "losses": losses,
            "win_rate_pct": round(win_rate, 1),
            "total_pnl": round(total_pnl, 2),
            "profit_factor": round(profit_factor, 2) if profit_factor else None,
        }
