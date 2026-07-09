from __future__ import annotations

import asyncio
import time

import structlog

from bridge.mt5 import client_from_settings
from core.config import Settings, get_settings
from core.halt import (
    FAILURES_KEY,
    HALT_KEY,
    aengage_auto_halt,
    arecord_ok_streak,
    areset_ok_streak,
    atry_auto_recover,
)
from core.logging import setup_logging
from core.market_hours import bridge_quiet_period, strict_tick_monitoring
from core.redis_client import redis_from_settings
from services.observability.alerts import publish_alert

log = structlog.get_logger()
HEALTH_KEY = "frx:mt5:healthy"
LAST_TICK_KEY = "frx:mt5:last_tick_age"
HEARTBEAT_KEY = "frx:heartbeat:watchdog"

def check_mt5(client, symbol: str, settings: Settings) -> tuple[bool, str, float | None, bool]:
    """Returns ok, reason, tick_age, count_as_failure."""
    quiet = bridge_quiet_period()

    ping = client.ping()
    if ping.get("status") != "ok":
        return False, "ping_not_ok", None, True

    terminal = client.terminal()
    if not terminal.get("trade_allowed"):
        if quiet:
            account = client.account()
            if account.get("login"):
                return True, "ok_quiet_hours", None, False
            return False, "no_account", None, True
        return False, "trade_not_allowed", None, True

    tick_age: float | None = None
    if strict_tick_monitoring():
        tick = client.tick(symbol)
        tick_time = tick.get("time")
        tick_age = time.time() - float(tick_time) if tick_time else None
        if tick_age is not None and tick_age > settings.watchdog_stale_tick_sec:
            return False, f"stale_tick_{int(tick_age)}s", tick_age, True

    account = client.account()
    if not account.get("login"):
        return False, "no_account", tick_age, True

    return True, "ok", tick_age, False


async def run() -> None:
    setup_logging("watchdog")
    settings = get_settings()
    redis = redis_from_settings(settings)
    symbol = settings.symbols[0] if settings.symbols else "XAUUSDm"
    failures = int(await redis.get(FAILURES_KEY) or 0)

    log.info(
        "watchdog_start",
        interval=settings.watchdog_interval_sec,
        symbol=symbol,
        restored_failures=failures,
    )

    client = client_from_settings(settings)
    try:
        while True:
            try:
                ok, reason, tick_age, count_failure = await asyncio.to_thread(
                    check_mt5, client, symbol, settings
                )
                if ok:
                    failures = 0
                    await redis.set(HEALTH_KEY, "true")
                    await redis.set(FAILURES_KEY, "0")
                    if tick_age is not None:
                        await redis.set(LAST_TICK_KEY, str(int(tick_age)))
                    await redis.set(HEARTBEAT_KEY, "ok", ex=120)
                    if await redis.get(HALT_KEY) == "true":
                        streak = await arecord_ok_streak(redis)
                        if await atry_auto_recover(redis, settings.halt_auto_recover_ok_count):
                            await publish_alert(
                                redis,
                                "watchdog_recover",
                                {
                                    "title": "frxagents · auto HALT cleared",
                                    "body": f"MT5 healthy again after {streak} OK checks",
                                },
                            )
                            log.info("watchdog_auto_recover", ok_streak=streak)
                    else:
                        await areset_ok_streak(redis)
                    log.info("watchdog_ok", reason=reason, tick_age=tick_age)
                else:
                    if count_failure:
                        failures += 1
                        await redis.set(HEALTH_KEY, "false")
                        await redis.set(FAILURES_KEY, str(failures))
                        await areset_ok_streak(redis)
                        log.warning("watchdog_fail", reason=reason, failures=failures)
                        if failures >= settings.max_api_failures:
                            if await aengage_auto_halt(redis, reason):
                                await publish_alert(
                                    redis,
                                    "watchdog_halt",
                                    {
                                        "title": "frxagents · auto HALT",
                                        "body": f"MT5 unhealthy: {reason} ({failures} failures)",
                                    },
                                )
                                log.error("watchdog_halt", reason=reason, failures=failures)
                    else:
                        await redis.set(HEALTH_KEY, "true")
                        await redis.set(HEARTBEAT_KEY, "ok", ex=120)
                        log.info("watchdog_skip_off_hours", reason=reason)
            except Exception as exc:
                if bridge_quiet_period():
                    await redis.set(HEARTBEAT_KEY, "ok", ex=120)
                    log.warning("watchdog_error_quiet", error=str(exc))
                else:
                    failures += 1
                    await redis.set(HEALTH_KEY, "false")
                    await redis.set(FAILURES_KEY, str(failures))
                    await areset_ok_streak(redis)
                    log.exception("watchdog_error", failures=failures, error=str(exc))
                    if failures >= settings.max_api_failures:
                        if await aengage_auto_halt(redis, "watchdog_error"):
                            await publish_alert(
                                redis,
                                "watchdog_halt",
                                {
                                    "title": "frxagents · auto HALT",
                                    "body": f"MT5 watchdog error ({failures} failures)",
                                },
                            )
            await asyncio.sleep(settings.watchdog_interval_sec)
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(run())
