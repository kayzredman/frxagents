from __future__ import annotations

import json
from typing import Any

import redis.asyncio as redis

from core.indicators import adx, atr, ema, last_valid
from core.models import Bar, Regime


def bar_key(symbol: str, timeframe: str) -> str:
    return f"frx:bars:{symbol}:{timeframe}:last"


def feature_key(symbol: str, timeframe: str) -> str:
    return f"frx:features:{symbol}:{timeframe}"


def regime_key(symbol: str, timeframe: str) -> str:
    return f"frx:regime:{symbol}:{timeframe}"


async def store_bar_close(rds: redis.Redis, symbol: str, timeframe: str, bar_time: int) -> None:
    await rds.set(bar_key(symbol, timeframe), str(bar_time))


async def is_new_bar(rds: redis.Redis, symbol: str, timeframe: str, bar_time: int) -> bool:
    prev = await rds.get(bar_key(symbol, timeframe))
    return prev is None or int(prev) < bar_time


def compute_features(bars: list[Bar]) -> dict[str, Any]:
    closes = [b.close for b in bars]
    atr_series = atr(bars, 14)
    adx_series = adx(bars, 14)
    ema_fast = ema(closes, 20)
    ema_slow = ema(closes, 50)
    return {
        "atr": last_valid(atr_series),
        "adx": last_valid(adx_series),
        "ema_fast": last_valid(ema_fast),
        "ema_slow": last_valid(ema_slow),
    }


def detect_regime(bars: list[Bar], features: dict[str, Any]) -> Regime:
    adx_val = features.get("adx")
    atr_val = features.get("atr")
    if adx_val is None or atr_val is None:
        return Regime.DEAD

    recent = bars[-20:]
    ranges = [b.high - b.low for b in recent]
    avg_range = sum(ranges) / len(ranges) if ranges else 0
    if atr_val > avg_range * 2.5:
        return Regime.VOLATILE
    if adx_val >= 25:
        return Regime.TRENDING
    if adx_val <= 20:
        return Regime.RANGING
    return Regime.DEAD


async def publish_features(
    rds: redis.Redis, symbol: str, timeframe: str, features: dict[str, Any], regime: Regime
) -> None:
    payload = {**features, "regime": regime.value}
    await rds.set(feature_key(symbol, timeframe), json.dumps(payload), ex=3600)
    await rds.set(regime_key(symbol, timeframe), regime.value, ex=3600)
