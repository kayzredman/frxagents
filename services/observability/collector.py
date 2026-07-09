from __future__ import annotations

import asyncio
import json
import time

import psycopg
import redis
import structlog

from core.config import get_settings
from core.promotion import compute_promotion
from services.observability.metrics import (
    FRX_COLLECTOR_DURATION,
    FRX_HALT,
    FRX_HEARTBEAT_AGE,
    FRX_MT5_HEALTHY,
    FRX_OPEN_POSITIONS,
    FRX_PENDING_APPROVALS,
    FRX_PROMOTION_GATES_PASSED,
    FRX_PROMOTION_GATES_TOTAL,
    FRX_TICK_AGE_SECONDS,
    set_heartbeat_gauges,
)
from services.trader.approvals import PENDING_SET

log = structlog.get_logger()
HALT_KEY = "frx:halt"


def _compute_promotion_sync() -> dict:
    settings = get_settings()
    with psycopg.connect(settings.database_url) as conn:
        srds = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        return compute_promotion(conn, srds, settings)


async def collect_once(rds) -> None:
    settings = get_settings()
    start = time.perf_counter()
    try:
        halt = await rds.get(HALT_KEY) == "true"
        mt5_ok = await rds.get("frx:mt5:healthy") == "true"
        FRX_HALT.set(1 if halt else 0)
        FRX_MT5_HEALTHY.set(1 if mt5_ok else 0)

        tick_raw = await rds.get("frx:mt5:last_tick_age")
        if tick_raw:
            try:
                FRX_TICK_AGE_SECONDS.set(float(tick_raw))
            except ValueError:
                FRX_TICK_AGE_SECONDS.set(-1)
        else:
            FRX_TICK_AGE_SECONDS.set(-1)

        heartbeats = {
            "watchdog": await rds.get("frx:heartbeat:watchdog"),
            "supervisor": await rds.get("frx:heartbeat:supervisor"),
            "trader": await rds.get("frx:heartbeat:trader"),
            "reconciliation": await rds.get("frx:heartbeat:reconciliation"),
        }
        set_heartbeat_gauges(heartbeats)

        promo_raw = await rds.get("frx:promotion:status")
        if promo_raw:
            promo = json.loads(promo_raw)
        else:
            promo = await asyncio.to_thread(_compute_promotion_sync)
        FRX_PROMOTION_GATES_PASSED.set(promo.get("gates_passed", 0))
        FRX_PROMOTION_GATES_TOTAL.set(promo.get("gates_total", 0))

        pending = await rds.scard(PENDING_SET)
        FRX_PENDING_APPROVALS.set(pending or 0)

        # Open positions count via soak cache if present
        soak_raw = await rds.get("frx:soak:metrics")
        if soak_raw:
            soak = json.loads(soak_raw)
            FRX_OPEN_POSITIONS.set(soak.get("open_positions", 0))
    finally:
        FRX_COLLECTOR_DURATION.observe(time.perf_counter() - start)


async def run_collector(interval_sec: int = 15) -> None:
    import redis.asyncio as aioredis

    settings = get_settings()
    rds = aioredis.from_url(settings.redis_url, decode_responses=True)
    log.info("metrics_collector_start", interval=interval_sec)
    try:
        while True:
            try:
                await collect_once(rds)
            except Exception as exc:
                log.exception("metrics_collector_error", error=str(exc))
            await asyncio.sleep(interval_sec)
    finally:
        await rds.aclose()
