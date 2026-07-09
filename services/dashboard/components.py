from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import httpx
import psycopg
import redis
import streamlit as st

API_URL = os.environ.get("API_URL", "http://api:8502")
REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://frx:frx@postgres:5432/frxagents")
ACTIVE_SYMBOLS = [s.strip() for s in os.environ.get("ACTIVE_SYMBOLS", "XAUUSDm").split(",") if s.strip()]
TIMEFRAME = os.environ.get("PRIMARY_TIMEFRAME", "M5")
REFRESH_SEC = int(os.environ.get("DASHBOARD_REFRESH_SEC", "10"))


def api_get(path: str, user: str, password: str) -> Any:
    r = httpx.get(f"{API_URL.rstrip('/')}{path}", auth=(user, password), timeout=15)
    r.raise_for_status()
    return r.json()


def api_post(path: str, user: str, password: str) -> Any:
    r = httpx.post(f"{API_URL.rstrip('/')}{path}", auth=(user, password), timeout=60)
    r.raise_for_status()
    return r.json()


def api_delete(path: str, user: str, password: str) -> Any:
    r = httpx.delete(f"{API_URL.rstrip('/')}{path}", auth=(user, password), timeout=15)
    r.raise_for_status()
    return r.json()


def heartbeat_state(value: str | None, *, fresh_sec: int = 120, stale_sec: int = 300) -> tuple[str, str]:
    if not value:
        return "red", "no heartbeat"
    if value == "ok":
        return "green", "ok"
    try:
        age = time.time() - float(value)
    except ValueError:
        return "yellow", value
    if age <= fresh_sec:
        return "green", f"{int(age)}s ago"
    if age <= stale_sec:
        return "yellow", f"{int(age)}s ago"
    return "red", f"{int(age)}s ago"


def agent_card(name: str, state: str, detail: str) -> None:
    colors = {"green": "🟢", "yellow": "🟡", "red": "🔴"}
    st.markdown(f"**{colors.get(state, '⚪')} {name}**")
    st.caption(detail)


def pause_remaining(r: redis.Redis, symbol: str) -> str | None:
    until = r.get(f"frx:pause:{symbol}")
    if not until:
        return None
    try:
        rem = float(until) - time.time()
    except ValueError:
        return "paused"
    if rem <= 0:
        return None
    hours = int(rem // 3600)
    mins = int((rem % 3600) // 60)
    return f"paused {hours}h {mins}m"


def fetch_pnl_series(days: int = 30) -> list[dict[str, Any]]:
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT date(ts AT TIME ZONE 'UTC') AS day, SUM(pnl)::float AS pnl
                FROM trade_outcomes
                WHERE ts >= now() - make_interval(days => %s)
                GROUP BY 1 ORDER BY 1
                """,
                (days,),
            )
            return [{"day": str(row[0]), "pnl": float(row[1])} for row in cur.fetchall()]


def gate_label(name: str) -> str:
    labels = {
        "trades_30": "≥ 30 trades",
        "profit_factor_1_2": "Profit factor ≥ 1.2",
        "max_drawdown_8pct": "Max drawdown ≤ 8%",
        "reconciliation_7d": "7d reconciliation OK",
        "mt5_healthy": "MT5 healthy",
        "not_halted": "Not halted",
    }
    return labels.get(name, name)
