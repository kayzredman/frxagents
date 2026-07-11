from __future__ import annotations

from typing import Any

import psycopg


def _tone(signal_action: str, risk_status: str | None) -> str:
    if risk_status and risk_status.upper() == "VETO":
        return "veto"
    if signal_action in ("BUY", "SELL"):
        return "signal"
    return "neutral"


def _decision_message(row: dict[str, Any]) -> str:
    action = row.get("signal_action") or "HOLD"
    regime = row.get("regime") or "unknown"
    strategy = row.get("strategy_name") or "trader"
    meta = row.get("signal_meta") or {}
    if isinstance(meta, str):
        meta = {}
    shadow = bool(meta.get("shadow"))
    risk_status = (row.get("risk_status") or "").upper()
    risk_reason = row.get("risk_reason")

    if shadow:
        return f"shadow run — {action} in {regime} (not traded)"
    if action == "HOLD":
        return f"{regime} regime — no setup, holding flat"
    if risk_status == "VETO":
        return f"{action} idea from {strategy} — vetoed: {risk_reason or 'risk'}"
    if risk_status == "APPROVE":
        conf = meta.get("confidence")
        extra = f" (confidence {conf:.0%})" if isinstance(conf, (int, float)) else ""
        return f"{action} approved{extra} — {strategy} in {regime}"
    return f"{action} signal — {strategy} · {regime}"


def _event_message(row: dict[str, Any]) -> str | None:
    event_type = row.get("event_type") or ""
    payload = row.get("payload") or {}
    if isinstance(payload, str):
        payload = {}

    if event_type == "order.executed":
        sym = payload.get("symbol") or "?"
        side = payload.get("side") or payload.get("type") or "order"
        return f"filled {side} {sym}"
    if event_type == "reconciliation.drift":
        delta = payload.get("delta")
        return f"PnL drift detected (Δ ${delta})" if delta is not None else "PnL drift detected"
    if event_type == "position_manager":
        return str(payload.get("message") or payload)
    return None


def build_trails(conn: psycopg.Connection, *, limit: int = 40) -> list[dict[str, Any]]:
    limit = min(max(limit, 1), 100)
    decision_limit = max(limit * 2, 30)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, ts, symbol, strategy_name, regime, signal_action,
                   signal_meta, risk_status, risk_reason
            FROM decisions
            ORDER BY ts DESC
            LIMIT %s
            """,
            (decision_limit,),
        )
        decisions = [dict(row) for row in cur.fetchall()]

        cur.execute(
            """
            SELECT ts, event_type, payload, strategy_name
            FROM events
            WHERE event_type IN ('order.executed', 'reconciliation.drift')
            ORDER BY ts DESC
            LIMIT %s
            """,
            (min(20, limit),),
        )
        events = [dict(row) for row in cur.fetchall()]

    trails: list[dict[str, Any]] = []

    for row in decisions:
        meta = row.get("signal_meta") or {}
        if isinstance(meta, str):
            meta = {}
        agent = row.get("strategy_name") or "trader"
        if meta.get("shadow"):
            agent = f"{agent} · shadow"
        trails.append(
            {
                "id": f"dec-{row['id']}",
                "ts": row["ts"].isoformat() if row.get("ts") else None,
                "agent": agent,
                "symbol": row.get("symbol"),
                "kind": "decision",
                "message": _decision_message(row),
                "tone": _tone(row.get("signal_action") or "", row.get("risk_status")),
            }
        )

    for row in events:
        msg = _event_message(row)
        if not msg:
            continue
        agent = "reconciliation" if row["event_type"] == "reconciliation.drift" else "trader"
        trails.append(
            {
                "id": f"evt-{row['ts']}-{row['event_type']}",
                "ts": row["ts"].isoformat() if row.get("ts") else None,
                "agent": agent,
                "symbol": None,
                "kind": "event",
                "message": msg,
                "tone": "alert" if row["event_type"] == "reconciliation.drift" else "execute",
            }
        )

    trails.sort(key=lambda t: t.get("ts") or "", reverse=True)
    return trails[:limit]
