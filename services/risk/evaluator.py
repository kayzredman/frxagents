from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bridge.mt5.types import SymbolInfo


@dataclass
class TradeIntent:
    symbol: str
    action: str
    sl_distance: float
    tp_distance: float
    confidence: float = 0.5


@dataclass
class RiskVerdict:
    status: str
    reason: str
    lots: float | None = None


@dataclass
class RiskContext:
    account: dict[str, Any]
    positions: list[dict[str, Any]]
    symbol_info: SymbolInfo
    halted: bool
    peak_equity: float
    day_start_equity: float
    settings: Any


def check_all(ctx: RiskContext, intent: TradeIntent) -> RiskVerdict:
    from services.risk.modules import (
        cooldown,
        correlation,
        drawdown,
        exposure,
        kill_switch,
        money,
        news,
        session,
        spread,
        weekend,
    )

    checks = [
        kill_switch.check,
        drawdown.check,
        exposure.check,
        cooldown.check,
        correlation.check,
        spread.check,
        session.check,
        news.check,
        weekend.check,
        money.check,
    ]
    lots: float | None = None
    for fn in checks:
        verdict = fn(ctx, intent)
        if verdict.status == "VETO":
            return verdict
        if verdict.lots is not None:
            lots = verdict.lots
    return RiskVerdict(status="APPROVE", reason="all_checks_passed", lots=lots)
