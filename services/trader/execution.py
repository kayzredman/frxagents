from __future__ import annotations

import uuid
from typing import Any

import psycopg

from bridge.mt5 import Mt5HttpClient
from core.config import Settings
from core.db import log_order, order_exists_for_decision
from core.models import Signal, SignalAction


def execute_signal(
    client: Mt5HttpClient,
    conn: psycopg.Connection,
    settings: Settings,
    signal: Signal,
    decision_id: uuid.UUID,
    lots: float,
) -> dict[str, Any]:
    if order_exists_for_decision(conn, decision_id):
        return {"status": "skipped", "reason": "already_executed"}

    side = signal.action.value
    if signal.action == SignalAction.HOLD:
        return {"status": "skipped", "reason": "hold"}

    result = client.place_market_order(
        signal.symbol,
        side,
        lots,
        sl=signal.sl_price,
        tp=signal.tp_price,
        magic=settings.magic_number,
        comment=f"frxagents:{signal.strategy_name}",
    )
    retcode = int(result.get("retcode", 0) or 0)
    ticket = result.get("order") or result.get("deal")
    log_order(
        conn,
        uuid.uuid4(),
        decision_id,
        symbol=signal.symbol,
        side=side,
        volume=lots,
        sl=signal.sl_price,
        tp=signal.tp_price,
        mt5_ticket=int(ticket) if ticket else None,
        retcode=retcode,
        lifecycle_state="FILLED" if retcode == 10009 else "FAILED",
        raw=result,
    )
    return {"status": "ok" if retcode == 10009 else "failed", "retcode": retcode, "raw": result}
