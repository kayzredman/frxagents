from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone

import structlog

from bridge.mt5 import client_from_settings
from core.config import get_settings
from core.cooldown_sync import record_trade_result_sync
from core.db import connect, log_event
from core.halt import (
    DRIFT_STREAK_KEY,
    HALT_REASON_KEY,
    aengage_auto_halt,
    arecord_ok_streak,
    atry_auto_recover,
)
from core.logging import setup_logging
from core.promotion import refresh_promotion
from core.redis_client import redis_from_settings
from services.reconciliation.outcomes import (
    api_pnl_from_deals,
    db_pnl_today,
    save_reconciliation,
    soak_metrics,
    sync_deals,
    utc_day_start_ts,
)

log = structlog.get_logger()
HEARTBEAT_KEY = "frx:heartbeat:reconciliation"
STATUS_KEY = "frx:reconciliation:status"
DAY = 86400


def _refresh_promotion_sync(settings) -> dict:
    import redis as redis_sync

    r = redis_sync.from_url(settings.redis_url, decode_responses=True)
    with connect(settings) as conn:
        return refresh_promotion(conn, r, settings)


async def run() -> None:
    setup_logging("reconciliation")
    settings = get_settings()
    rds = redis_from_settings(settings)
    cooldown_sec = settings.loss_cooldown_hours * 3600

    log.info("reconciliation_start", interval=settings.reconciliation_interval_sec)

    client = client_from_settings(settings)
    try:
        while True:
            try:
                now = int(time.time())
                deals = await asyncio.to_thread(client.get_deals, now - DAY, now)
                positions = await asyncio.to_thread(client.positions)
                ours = [p for p in positions if p.get("magic") == settings.magic_number]

                with connect(settings) as conn:
                    new_exits = await asyncio.to_thread(sync_deals, conn, deals, settings)
                    for deal in new_exits:
                        record_trade_result_sync(
                            rds,
                            deal.get("symbol", ""),
                            float(deal.get("profit", 0)),
                            loss_streak_limit=settings.loss_streak_limit,
                            cooldown_sec=cooldown_sec,
                        )

                    day_start = utc_day_start_ts()
                    api_pnl = api_pnl_from_deals(
                        deals,
                        settings.magic_number,
                        since_ts=day_start,
                    )
                    db_pnl = db_pnl_today(conn)
                    delta = abs(api_pnl - db_pnl)
                    tol = settings.reconciliation_drift_tolerance
                    status = "OK" if delta < tol else "DRIFT"
                    save_reconciliation(conn, api_pnl=api_pnl, db_pnl=db_pnl, status=status)

                    metrics = soak_metrics(conn)
                    await rds.set("frx:soak:metrics", json.dumps(metrics))
                    await rds.set(STATUS_KEY, status)
                    await rds.set("frx:positions:open", str(len(ours)))

                    promo = await asyncio.to_thread(_refresh_promotion_sync, settings)
                    if promo.get("ready_for_live_review"):
                        log.info("promotion_ready_for_review", gates=promo.get("gates"))
                        from services.observability.alerts import publish_alert

                        await publish_alert(
                            rds,
                            "promotion_review",
                            {
                                "title": "frxagents · demo gates passed",
                                "body": (
                                    "All promotion gates passed. Manual performance review required — "
                                    "live is NOT auto-enabled."
                                ),
                            },
                        )

                    if status == "DRIFT":
                        streak = int(await rds.get(DRIFT_STREAK_KEY) or 0) + 1
                        await rds.set(DRIFT_STREAK_KEY, str(streak))
                        log.error(
                            "reconciliation_drift",
                            api_pnl=api_pnl,
                            db_pnl=db_pnl,
                            delta=delta,
                            streak=streak,
                        )
                        log_event(
                            conn,
                            "reconciliation.drift",
                            {"api_pnl": api_pnl, "db_pnl": db_pnl, "delta": delta, "streak": streak},
                            git_commit=settings.git_commit,
                        )
                        if streak >= settings.reconciliation_drift_halt_cycles:
                            await aengage_auto_halt(rds, "reconciliation_drift")
                    else:
                        await rds.set(DRIFT_STREAK_KEY, "0")
                        if await rds.get(HALT_REASON_KEY) == "reconciliation_drift":
                            streak = await arecord_ok_streak(rds)
                            if await atry_auto_recover(rds, settings.halt_auto_recover_ok_count):
                                log.info("reconciliation_auto_recover", ok_streak=streak)
                        log.info(
                            "reconciliation_ok",
                            open_positions=len(ours),
                            api_pnl=api_pnl,
                            metrics=metrics,
                        )

                await rds.set(HEARTBEAT_KEY, str(int(datetime.now(timezone.utc).timestamp())), ex=120)
            except Exception as exc:
                log.exception("reconciliation_error", error=str(exc))

            await asyncio.sleep(settings.reconciliation_interval_sec)
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(run())
