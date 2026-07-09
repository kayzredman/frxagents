from __future__ import annotations

from pathlib import Path
from typing import Any

from core.indicators import last_valid
from core.models import Bar, Regime, Signal, SignalAction
from strategies.base import Strategy, load_yaml


class SrBounceStrategy:
    name = "sr_bounce"
    version = "1.0.0"

    def __init__(self, config_dir: Path, param_overrides: dict[str, Any] | None = None) -> None:
        self._cfg = load_yaml(config_dir / "xauusd_sr.yaml")
        self._overrides = param_overrides or {}

    def evaluate(self, symbol: str, bars: list[Bar], regime: Regime, features: dict[str, Any]) -> Signal:
        entry = bars[-1].close
        atr_val = float(features.get("atr") or 0)
        hold = Signal(
            action=SignalAction.HOLD,
            symbol=symbol,
            strategy_name=self.name,
            strategy_version=self.version,
            confidence=0.0,
            sl_price=0.0,
            tp_price=0.0,
            meta={"entry_price": entry, "reason": "no_setup"},
        )
        if regime != Regime.RANGING or atr_val <= 0 or len(bars) < 3:
            hold.meta["reason"] = "wrong_regime_or_data"
            return hold

        cfg = {**(self._cfg.get(symbol) or self._cfg.get("default") or {}), **self._overrides}
        resistance = cfg.get("resistance", [])
        support = cfg.get("support", [])
        pivot = float(cfg.get("pivot", entry))
        tolerance = atr_val * float(cfg.get("tolerance_atr_mult", 0.5))
        min_bounce = int(cfg.get("min_bounce_candles", 2))

        last = bars[-1]
        prev = bars[-2]

        for level in sorted(support, reverse=True):
            if abs(last.low - level) <= tolerance and last.close > last.open:
                bullish = sum(1 for b in bars[-min_bounce:] if b.close >= b.open)
                if bullish >= min_bounce - 1:
                    sl = level - atr_val
                    tp = min(pivot, entry + (entry - sl) * 2.0)
                    return Signal(
                        action=SignalAction.BUY,
                        symbol=symbol,
                        strategy_name=self.name,
                        strategy_version=self.version,
                        confidence=0.65,
                        sl_price=sl,
                        tp_price=tp,
                        meta={
                            "entry_price": entry,
                            "level": level,
                            "level_type": "support",
                            "atr": atr_val,
                        },
                    )

        for level in sorted(resistance):
            if abs(last.high - level) <= tolerance and last.close < last.open:
                bearish = sum(1 for b in bars[-min_bounce:] if b.close <= b.open)
                if bearish >= min_bounce - 1:
                    sl = level + atr_val
                    tp = max(pivot, entry - (sl - entry) * 2.0)
                    return Signal(
                        action=SignalAction.SELL,
                        symbol=symbol,
                        strategy_name=self.name,
                        strategy_version=self.version,
                        confidence=0.65,
                        sl_price=sl,
                        tp_price=tp,
                        meta={
                            "entry_price": entry,
                            "level": level,
                            "level_type": "resistance",
                            "atr": atr_val,
                        },
                    )

        hold.meta["reason"] = "no_level_touch"
        return hold


class EmaTrendStrategy:
    name = "ema_trend"
    version = "1.0.0"

    def __init__(self, config_dir: Path) -> None:
        self._cfg = load_yaml(config_dir / "ema.yaml")

    def evaluate(self, symbol: str, bars: list[Bar], regime: Regime, features: dict[str, Any]) -> Signal:
        entry = bars[-1].close
        atr_val = float(features.get("atr") or 0)
        ema_fast = features.get("ema_fast")
        ema_slow = features.get("ema_slow")
        hold = Signal(
            action=SignalAction.HOLD,
            symbol=symbol,
            strategy_name=self.name,
            strategy_version=self.version,
            confidence=0.0,
            sl_price=0.0,
            tp_price=0.0,
            meta={"entry_price": entry, "reason": "no_setup"},
        )
        if regime != Regime.TRENDING or atr_val <= 0 or ema_fast is None or ema_slow is None:
            hold.meta["reason"] = "wrong_regime_or_data"
            return hold

        fast = float(ema_fast)
        slow = float(ema_slow)
        last = bars[-1]
        pullback_tol = atr_val * 0.3

        if fast > slow and last.low <= fast + pullback_tol and last.close > fast:
            sl = last.low - atr_val
            tp = entry + (entry - sl) * 2.0
            return Signal(
                action=SignalAction.BUY,
                symbol=symbol,
                strategy_name=self.name,
                strategy_version=self.version,
                confidence=0.7,
                sl_price=sl,
                tp_price=tp,
                meta={"entry_price": entry, "ema_fast": fast, "ema_slow": slow, "atr": atr_val},
            )

        if fast < slow and last.high >= fast - pullback_tol and last.close < fast:
            sl = last.high + atr_val
            tp = entry - (sl - entry) * 2.0
            return Signal(
                action=SignalAction.SELL,
                symbol=symbol,
                strategy_name=self.name,
                strategy_version=self.version,
                confidence=0.7,
                sl_price=sl,
                tp_price=tp,
                meta={"entry_price": entry, "ema_fast": fast, "ema_slow": slow, "atr": atr_val},
            )

        hold.meta["reason"] = "no_pullback"
        return hold
