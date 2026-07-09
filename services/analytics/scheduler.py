from __future__ import annotations

import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import structlog

from core.config import get_settings
from core.logging import setup_logging
from core.redis_client import redis_from_settings

log = structlog.get_logger()
LAST_RUN_KEY = "frx:walkforward:last_run"


async def run_walkforward_once() -> dict:
    settings = get_settings()
    out_dir = Path("/app/data/walkforward")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    env = os.environ.copy()
    env["MT5_API_URL"] = settings.mt5_api_url
    env["MT5_API_TOKEN"] = settings.mt5_api_token
    results: dict = {}
    for symbol in settings.walkforward_symbol_list:
        out_path = out_dir / f"{symbol}_{stamp}.json"
        cmd = ["python3", "analytics/walkforward.py", "--symbol", symbol, "--json"]
        log.info("walkforward_start", symbol=symbol)
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        out_path.write_text(stdout.decode())
        results[symbol] = {
            "exit_code": proc.returncode,
            "output": str(out_path),
            "stderr_tail": stderr.decode()[-1500:],
        }
        log.info("walkforward_done", symbol=symbol, exit_code=proc.returncode)
    return results


async def run() -> None:
    setup_logging("analytics")
    settings = get_settings()
    rds = redis_from_settings(settings)
    log.info("analytics_scheduler_start", interval_sec=settings.walkforward_interval_sec)

    while True:
        try:
            last_raw = await rds.get(LAST_RUN_KEY)
            last = float(last_raw) if last_raw else 0.0
            if time.time() - last >= settings.walkforward_interval_sec:
                results = await run_walkforward_once()
                await rds.set(LAST_RUN_KEY, str(time.time()))
                await rds.set("frx:walkforward:last_results", json.dumps(results))
                log.info("walkforward_scheduled_run", symbols=list(results.keys()))
        except Exception as exc:
            log.exception("analytics_scheduler_error", error=str(exc))
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(run())
