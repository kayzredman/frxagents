from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.risk.evaluator import RiskContext, RiskVerdict, TradeIntent


def _parse_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_news(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open() as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def check(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    path = Path(ctx.settings.news_config_path)
    now = datetime.now(timezone.utc)
    for item in load_news(path):
        if intent.symbol not in item.get("symbols", []):
            continue
        if item.get("impact") != "high":
            continue
        event_time = _parse_time(item["time"])
        delta_min = (event_time - now).total_seconds() / 60
        if -15 <= delta_min <= 30:
            return RiskVerdict(status="VETO", reason=f"news_{item.get('event', 'event')}")
    return RiskVerdict(status="APPROVE", reason="news_ok")
