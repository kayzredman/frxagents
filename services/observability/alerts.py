from __future__ import annotations

import json
from typing import Any

import redis
import redis.asyncio as aioredis

from services.observability.metrics import FRX_ALERTS_PUBLISHED

SIGNALS_CHANNEL = "frx:events:signals"
ALERTS_CHANNEL = "frx:events:alerts"


async def publish_alert(rds: aioredis.Redis, kind: str, payload: dict[str, Any]) -> None:
    body = {"kind": kind, **payload}
    await rds.publish(ALERTS_CHANNEL, json.dumps(body))
    FRX_ALERTS_PUBLISHED.labels(kind=kind).inc()


def publish_alert_sync(rds: redis.Redis, kind: str, payload: dict[str, Any]) -> None:
    body = {"kind": kind, **payload}
    rds.publish(ALERTS_CHANNEL, json.dumps(body))
    FRX_ALERTS_PUBLISHED.labels(kind=kind).inc()
