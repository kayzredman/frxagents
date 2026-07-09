from __future__ import annotations

from pathlib import Path

from strategies.sr_bounce import EmaTrendStrategy, SrBounceStrategy


def build_registry(config_dir: Path) -> dict[str, object]:
    return {
        "sr_bounce": SrBounceStrategy(config_dir),
        "ema_trend": EmaTrendStrategy(config_dir),
    }


def strategy_for_regime(regime: str) -> tuple[str, str]:
    if regime == "TRENDING":
        return "ema_trend", "sr_bounce"
    if regime == "RANGING":
        return "sr_bounce", "ema_trend"
    return "", ""
