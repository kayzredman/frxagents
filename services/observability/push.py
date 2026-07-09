from __future__ import annotations

import json
from typing import Any

import redis
import structlog
from pywebpush import WebPushException, webpush

from core.config import get_settings
from services.observability.metrics import FRX_PUSH_FAILED, FRX_PUSH_SENT

log = structlog.get_logger()
PUSH_SUBS_KEY = "frx:push:subscriptions"


def _vapid_claims() -> dict[str, str]:
    settings = get_settings()
    return {"sub": settings.vapid_claims_email}


def list_subscriptions(rds: redis.Redis) -> list[dict[str, Any]]:
    raw = rds.hgetall(PUSH_SUBS_KEY)
    out: list[dict[str, Any]] = []
    for key, val in raw.items():
        try:
            sub = json.loads(val)
            sub["_id"] = key
            out.append(sub)
        except json.JSONDecodeError:
            continue
    return out


def save_subscription(rds: redis.Redis, sub_id: str, subscription: dict[str, Any]) -> None:
    rds.hset(PUSH_SUBS_KEY, sub_id, json.dumps(subscription))


def remove_subscription(rds: redis.Redis, sub_id: str) -> None:
    rds.hdel(PUSH_SUBS_KEY, sub_id)


def send_push_to_all(rds: redis.Redis, *, title: str, body: str, data: dict[str, Any] | None = None) -> int:
    settings = get_settings()
    if not settings.vapid_private_key or not settings.vapid_public_key:
        log.warning("push_skipped_no_vapid")
        return 0

    payload = json.dumps({"title": title, "body": body, "data": data or {}})
    sent = 0
    stale: list[str] = []

    for sub_id, raw in rds.hgetall(PUSH_SUBS_KEY).items():
        try:
            subscription = json.loads(raw)
        except json.JSONDecodeError:
            stale.append(sub_id)
            continue
        try:
            webpush(
                subscription_info=subscription,
                data=payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims=_vapid_claims(),
            )
            FRX_PUSH_SENT.inc()
            sent += 1
        except WebPushException as exc:
            FRX_PUSH_FAILED.inc()
            log.warning("push_failed", sub_id=sub_id, status=exc.response.status_code if exc.response else None)
            if exc.response is not None and exc.response.status_code in (404, 410):
                stale.append(sub_id)
        except Exception as exc:
            FRX_PUSH_FAILED.inc()
            log.warning("push_error", sub_id=sub_id, error=str(exc))

    for sub_id in stale:
        rds.hdel(PUSH_SUBS_KEY, sub_id)

    return sent


def format_signal_notification(event: dict[str, Any]) -> tuple[str, str]:
    symbol = event.get("symbol", "?")
    action = event.get("action", "?")
    strategy = event.get("strategy", "")
    regime = event.get("regime", "")
    risk_status = event.get("risk_status")
    risk_reason = event.get("risk_reason")

    title = f"frxagents · {symbol} {action}"
    parts = [p for p in (strategy, regime) if p]
    if risk_status == "VETO" and risk_reason:
        parts.append(f"veto: {risk_reason}")
    elif risk_status == "APPROVE":
        parts.append("approved")
    body = " · ".join(parts) if parts else "New trading signal"
    return title, body
