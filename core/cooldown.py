from __future__ import annotations

import time

import redis.asyncio as redis


def pause_key(symbol: str) -> str:
    return f"frx:pause:{symbol}"


def loss_streak_key(symbol: str) -> str:
    return f"frx:losses:{symbol}"


async def is_symbol_paused(rds: redis.Redis, symbol: str) -> bool:
    until = await rds.get(pause_key(symbol))
    if not until:
        return False
    return time.time() < float(until)


async def record_trade_result(
    rds: redis.Redis,
    symbol: str,
    pnl: float,
    *,
    loss_streak_limit: int,
    cooldown_sec: int,
) -> None:
    key = loss_streak_key(symbol)
    if pnl < 0:
        streak = int(await rds.incr(key))
        await rds.expire(key, cooldown_sec * 2)
        if streak >= loss_streak_limit:
            await rds.set(pause_key(symbol), str(time.time() + cooldown_sec), ex=cooldown_sec)
    else:
        await rds.delete(key)
