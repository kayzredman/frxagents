from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

USD_CORRELATED = {"XAUUSDm", "EURUSDm", "GBPUSDm", "AUDUSDm", "NZDUSDm", "US30m", "BTCUSDm"}


def has_usd_correlated_position(positions: list[dict[str, Any]], magic: int, symbol: str) -> bool:
    ours = [p for p in positions if p.get("magic") == magic]
    for p in ours:
        other = p.get("symbol")
        if other and other != symbol and other in USD_CORRELATED and symbol in USD_CORRELATED:
            return True
    return False
