from __future__ import annotations

import hashlib
import json
from typing import Any

import redis
from fastapi import Depends, HTTPException
from pydantic import BaseModel

from core.config import get_settings
from services.observability.push import remove_subscription, save_subscription

PUSH_SUBS_KEY = "frx:push:subscriptions"


class PushSubscriptionIn(BaseModel):
    endpoint: str
    keys: dict[str, str]
    expirationTime: int | None = None


def subscription_id(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()[:32]


def register_push_routes(app, auth, rds_factory) -> None:
    @app.get("/push/vapid-public-key")
    def vapid_public_key() -> dict[str, str]:
        settings = get_settings()
        if not settings.vapid_public_key:
            raise HTTPException(status_code=503, detail="Web push not configured (missing VAPID keys)")
        return {"publicKey": settings.vapid_public_key}

    @app.post("/push/subscribe")
    def push_subscribe(body: PushSubscriptionIn, _: None = Depends(auth)) -> dict[str, str]:
        rds = rds_factory()
        sub_id = subscription_id(body.endpoint)
        save_subscription(rds, sub_id, body.model_dump())
        return {"status": "subscribed", "id": sub_id}

    @app.delete("/push/subscribe")
    def push_unsubscribe(body: PushSubscriptionIn, _: None = Depends(auth)) -> dict[str, str]:
        rds = rds_factory()
        sub_id = subscription_id(body.endpoint)
        remove_subscription(rds, sub_id)
        return {"status": "unsubscribed", "id": sub_id}

    @app.get("/push/status")
    def push_status(_: None = Depends(auth)) -> dict[str, Any]:
        settings = get_settings()
        rds = rds_factory()
        count = rds.hlen(PUSH_SUBS_KEY)
        return {
            "configured": bool(settings.vapid_public_key and settings.vapid_private_key),
            "subscriptions": count,
        }
