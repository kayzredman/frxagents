import time

import redis

from core.cooldown import loss_streak_key, pause_key


def is_symbol_paused_sync(rds: redis.Redis, symbol: str) -> bool:
    until = rds.get(pause_key(symbol))
    if not until:
        return False
    return time.time() < float(until)


def record_trade_result_sync(
    rds: redis.Redis,
    symbol: str,
    pnl: float,
    *,
    loss_streak_limit: int,
    cooldown_sec: int,
) -> None:
    key = loss_streak_key(symbol)
    if pnl < 0:
        streak = int(rds.incr(key))
        rds.expire(key, cooldown_sec * 2)
        if streak >= loss_streak_limit:
            rds.set(pause_key(symbol), str(time.time() + cooldown_sec), ex=cooldown_sec)
    else:
        rds.delete(key)
