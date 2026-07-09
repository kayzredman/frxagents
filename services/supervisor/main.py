from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone

import psycopg
import structlog

from bridge.mt5 import client_from_settings
from core.config import get_settings
from core.db import log_event
from core.logging import setup_logging
from core.redis_client import redis_from_settings
from core.symbol_registry import load_symbol_profile, sync_registry_from_mt5

log = structlog.get_logger()
HEARTBEAT_KEY = "frx:heartbeat:supervisor"
HALT_KEY = "frx:halt"
MODE_KEY = "frx:mode"
REGISTRY_SYNC_KEY = "frx:registry:last_sync"


def snapshot_account(conn: psycopg.Connection, settings, account: dict) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO account_snapshots (mode, login, balance, equity, margin, raw)
            VALUES (%s, %s, %s, %s, %s, %s::jsonb)
            """,
            (
                settings.trading_mode,
                account.get("login"),
                account.get("balance"),
                account.get("equity"),
                account.get("margin"),
                json.dumps(account),
            ),
        )


async def run() -> None:
    setup_logging("supervisor")
    settings = get_settings()
    redis = redis_from_settings(settings)
    await redis.set(MODE_KEY, settings.trading_mode)
    if not await redis.get(HALT_KEY):
        await redis.set(HALT_KEY, "false")

    log.info("supervisor_start", mode=settings.trading_mode, symbols=settings.symbols)

    client = client_from_settings(settings)
    try:
        while True:
            registry_synced = False
            try:
                last_sync_raw = await redis.get(REGISTRY_SYNC_KEY)
                last_sync = float(last_sync_raw) if last_sync_raw else 0.0
                do_full_sync = (time.time() - last_sync) >= settings.symbol_registry_sync_sec

                with psycopg.connect(settings.database_url, autocommit=True) as conn:
                    account = await asyncio.to_thread(client.account)
                    await asyncio.to_thread(snapshot_account, conn, settings, account)

                    if do_full_sync:
                        counts = await asyncio.to_thread(
                            sync_registry_from_mt5,
                            conn,
                            client,
                            profile=load_symbol_profile(),
                        )
                        await redis.set(REGISTRY_SYNC_KEY, str(time.time()))
                        registry_synced = True
                        log.info("symbol_registry_synced", **counts)

                    await asyncio.to_thread(
                        log_event,
                        conn,
                        "supervisor.tick",
                        {
                            "balance": account.get("balance"),
                            "equity": account.get("equity"),
                            "registry_sync": registry_synced,
                            "ts": datetime.now(timezone.utc).isoformat(),
                        },
                        git_commit=settings.git_commit,
                    )
                await redis.set(HEARTBEAT_KEY, str(int(time.time())), ex=120)
                log.info(
                    "supervisor_tick",
                    balance=account.get("balance"),
                    equity=account.get("equity"),
                    registry_sync=registry_synced,
                )
            except Exception as exc:
                log.exception("supervisor_error", error=str(exc))
                await redis.set(HEARTBEAT_KEY, str(int(time.time())), ex=120)

            await asyncio.sleep(settings.poll_interval_sec)
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(run())
