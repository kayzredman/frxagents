from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Regime(str, Enum):
    TRENDING = "TRENDING"
    RANGING = "RANGING"
    VOLATILE = "VOLATILE"
    DEAD = "DEAD"


class SignalAction(str, Enum):
    HOLD = "HOLD"
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Bar:
    time: int
    open: float
    high: float
    low: float
    close: float
    tick_volume: int = 0

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> Bar:
        return cls(
            time=int(data["time"]),
            open=float(data["open"]),
            high=float(data["high"]),
            low=float(data["low"]),
            close=float(data["close"]),
            tick_volume=int(data.get("tick_volume", 0)),
        )


@dataclass
class Signal:
    action: SignalAction
    symbol: str
    strategy_name: str
    strategy_version: str
    confidence: float
    sl_price: float
    tp_price: float
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def sl_distance(self) -> float:
        entry = float(self.meta.get("entry_price", 0))
        if entry <= 0:
            return 0.0
        if self.action == SignalAction.BUY:
            return max(entry - self.sl_price, 0.0)
        if self.action == SignalAction.SELL:
            return max(self.sl_price - entry, 0.0)
        return 0.0

    @property
    def tp_distance(self) -> float:
        entry = float(self.meta.get("entry_price", 0))
        if entry <= 0:
            return 0.0
        if self.action == SignalAction.BUY:
            return max(self.tp_price - entry, 0.0)
        if self.action == SignalAction.SELL:
            return max(entry - self.tp_price, 0.0)
        return 0.0
