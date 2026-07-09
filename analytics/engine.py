from __future__ import annotations

from pathlib import Path
from typing import Any

from core.models import Bar, Regime, Signal, SignalAction
from services.trader.feature_store import compute_features, detect_regime
from strategies.registry import build_registry, strategy_for_regime


def simulate_signal(signal: Signal, entry: float, nxt: Bar) -> float:
    if signal.action == SignalAction.HOLD:
        return 0.0
    if signal.action == SignalAction.BUY:
        if nxt.low <= signal.sl_price:
            return -abs(entry - signal.sl_price)
        if nxt.high >= signal.tp_price:
            return abs(signal.tp_price - entry)
    else:
        if nxt.high >= signal.sl_price:
            return -abs(signal.sl_price - entry)
        if nxt.low <= signal.tp_price:
            return abs(entry - signal.tp_price)
    return 0.0


def run_simulation(
    symbol: str,
    bars: list[Bar],
    *,
    config_dir: Path,
    param_overrides: dict[str, Any] | None = None,
    start: int = 60,
) -> dict[str, Any]:
    from strategies.sr_bounce import EmaTrendStrategy, SrBounceStrategy

    registry = {
        "sr_bounce": SrBounceStrategy(config_dir, param_overrides=param_overrides),
        "ema_trend": EmaTrendStrategy(config_dir),
    }
    signals = 0
    wins = 0
    losses = 0
    total_pnl = 0.0
    pnl_series: list[float] = []

    for i in range(start, len(bars) - 1):
        window = bars[: i + 1]
        features = compute_features(window)
        regime = detect_regime(window, features)
        primary, _ = strategy_for_regime(regime.value)
        if not primary:
            continue
        signal = registry[primary].evaluate(symbol, window, regime, features)
        if signal.action == SignalAction.HOLD:
            continue
        signals += 1
        entry = float(signal.meta.get("entry_price", window[-1].close))
        pnl = simulate_signal(signal, entry, bars[i + 1])
        pnl_series.append(pnl)
        total_pnl += pnl
        if pnl > 0:
            wins += 1
        elif pnl < 0:
            losses += 1

    gross_profit = sum(p for p in pnl_series if p > 0)
    gross_loss = abs(sum(p for p in pnl_series if p < 0))
    pf = gross_profit / gross_loss if gross_loss > 0 else None

    peak = 0.0
    equity = 0.0
    max_dd = 0.0
    for p in pnl_series:
        equity += p
        peak = max(peak, equity)
        if peak > 0:
            max_dd = max(max_dd, (peak - equity) / peak * 100)

    return {
        "signals": signals,
        "wins": wins,
        "losses": losses,
        "win_rate_pct": round(wins / signals * 100, 1) if signals else 0.0,
        "approx_pnl_points": round(total_pnl, 2),
        "profit_factor": round(pf, 2) if pf else None,
        "max_drawdown_pct": round(max_dd, 2),
    }
