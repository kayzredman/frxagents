from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from bridge.mt5 import Mt5HttpClient
from core.config import get_settings
from core.db import connect


def load_sr_levels(symbol: str) -> dict[str, Any]:
    path = Path(get_settings().strategy_config_dir) / "xauusd_sr.yaml"
    if not path.exists():
        return {"resistance": [], "support": [], "pivot": None}
    data = yaml.safe_load(path.read_text()) or {}
    cfg = data.get(symbol) or data.get("default") or {}
    return {
        "resistance": cfg.get("resistance", []),
        "support": cfg.get("support", []),
        "pivot": cfg.get("pivot"),
    }


def last_decision_for_symbol(symbol: str) -> dict[str, Any] | None:
    with connect(get_settings()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ts, strategy_name, regime, signal_action, risk_status, risk_reason
                FROM decisions
                WHERE symbol = %s
                ORDER BY ts DESC
                LIMIT 1
                """,
                (symbol,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def fetch_chart_payload(symbol: str, count: int = 150) -> dict[str, Any]:
    settings = get_settings()
    import redis as redis_sync

    r = redis_sync.from_url(settings.redis_url, decode_responses=True)
    client = Mt5HttpClient(settings.mt5_api_url, settings.mt5_api_token, timeout=90)
    try:
        bars = client.get_rates(symbol, settings.primary_timeframe, count)
        tick = client.tick(symbol)
        positions = [p for p in client.positions(symbol) if p.get("magic") == settings.magic_number]
        return {
            "symbol": symbol,
            "timeframe": settings.primary_timeframe,
            "bars": bars,
            "tick": tick,
            "levels": load_sr_levels(symbol),
            "regime": r.get(f"frx:regime:{symbol}:{settings.primary_timeframe}"),
            "last_decision": last_decision_for_symbol(symbol),
            "positions": positions,
        }
    finally:
        client.close()
