from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bridge.mt5 import Mt5HttpClient
from core.models import Bar


def _our_positions(positions: list[dict[str, Any]], magic: int) -> list[dict[str, Any]]:
    return [p for p in positions if p.get("magic") == magic]


def manage_positions(
    client: Mt5HttpClient,
    symbol: str,
    bars: list[Bar],
    features: dict[str, Any],
    *,
    magic: int,
    weekend_close_symbols: set[str],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    atr_val = float(features.get("atr") or 0)
    if atr_val <= 0:
        return actions

    positions = client.positions(symbol)
    ours = _our_positions(positions, magic)
    now = datetime.now(timezone.utc)

    if symbol in weekend_close_symbols and now.weekday() == 4 and now.hour >= 21:
        for pos in ours:
            client.close_position(int(pos["ticket"]))
            actions.append({"action": "weekend_close", "ticket": pos["ticket"]})
        return actions

    for pos in ours:
        ticket = int(pos["ticket"])
        entry = float(pos.get("price_open", 0))
        sl = float(pos.get("sl") or 0)
        tp = float(pos.get("tp") or 0)
        side = pos.get("type", "")
        price = float(pos.get("price_current", entry))

        if side == "BUY":
            risk = entry - sl if sl > 0 else atr_val
            profit = price - entry
            if risk > 0 and profit >= risk and sl < entry:
                client.modify_position(ticket, sl=entry)
                actions.append({"action": "breakeven", "ticket": ticket})
            elif risk > 0 and profit >= risk * 1.5:
                trail = price - atr_val
                if trail > sl:
                    client.modify_position(ticket, sl=trail)
                    actions.append({"action": "trail", "ticket": ticket, "sl": trail})
        elif side == "SELL":
            risk = sl - entry if sl > 0 else atr_val
            profit = entry - price
            if risk > 0 and profit >= risk and (sl == 0 or sl > entry):
                client.modify_position(ticket, sl=entry)
                actions.append({"action": "breakeven", "ticket": ticket})
            elif risk > 0 and profit >= risk * 1.5:
                trail = price + atr_val
                if sl == 0 or trail < sl:
                    client.modify_position(ticket, sl=trail)
                    actions.append({"action": "trail", "ticket": ticket, "sl": trail})

    return actions
