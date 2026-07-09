from __future__ import annotations

import json
import uuid
from typing import Any

import redis.asyncio as redis

from core.models import Signal, SignalAction

PENDING_SET = "frx:pending:ids"


def _pending_key(decision_id: str) -> str:
    return f"frx:pending:{decision_id}"


def _approve_key(decision_id: str) -> str:
    return f"frx:approve:{decision_id}"


async def queue_for_approval(
    rds: redis.Redis,
    decision_id: uuid.UUID,
    payload: dict[str, Any],
    *,
    ttl_sec: int,
) -> None:
    did = str(decision_id)
    await rds.hset(_pending_key(did), mapping={"payload": json.dumps(payload)})
    await rds.sadd(PENDING_SET, did)
    await rds.expire(_pending_key(did), ttl_sec)


async def set_approval(rds: redis.Redis, decision_id: str, approved: bool) -> None:
    await rds.set(_approve_key(decision_id), "approved" if approved else "rejected", ex=3600)


def set_approval_sync(rds: redis.Redis, decision_id: str, approved: bool) -> None:
    rds.set(_approve_key(decision_id), "approved" if approved else "rejected", ex=3600)


async def list_pending(rds: redis.Redis) -> list[dict[str, Any]]:
    ids = await rds.smembers(PENDING_SET)
    out: list[dict[str, Any]] = []
    for did in sorted(ids):
        raw = await rds.hget(_pending_key(did), "payload")
        if not raw:
            continue
        item = json.loads(raw)
        item["decision_id"] = did
        item["status"] = await rds.get(_approve_key(did)) or "pending"
        out.append(item)
    return out


async def pop_approved(rds: redis.Redis) -> list[dict[str, Any]]:
    ids = await rds.smembers(PENDING_SET)
    approved: list[dict[str, Any]] = []
    for did in ids:
        status = await rds.get(_approve_key(did))
        if status == "approved":
            raw = await rds.hget(_pending_key(did), "payload")
            if raw:
                item = json.loads(raw)
                item["decision_id"] = did
                approved.append(item)
        if status in ("approved", "rejected"):
            await rds.delete(_pending_key(did), _approve_key(did))
            await rds.srem(PENDING_SET, did)
    return approved


def payload_from_signal(signal: Signal, decision_id: uuid.UUID, lots: float) -> dict[str, Any]:
    return {
        "decision_id": str(decision_id),
        "symbol": signal.symbol,
        "action": signal.action.value,
        "strategy_name": signal.strategy_name,
        "sl_price": signal.sl_price,
        "tp_price": signal.tp_price,
        "lots": lots,
        "meta": signal.meta,
    }


def signal_from_payload(payload: dict[str, Any]) -> Signal:
    return Signal(
        action=SignalAction(payload["action"]),
        symbol=payload["symbol"],
        strategy_name=payload["strategy_name"],
        strategy_version=payload.get("strategy_version", "1.0.0"),
        confidence=float(payload.get("confidence", 0.5)),
        sl_price=float(payload["sl_price"]),
        tp_price=float(payload["tp_price"]),
        meta=payload.get("meta", {}),
    )
