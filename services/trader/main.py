from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import structlog

from bridge.mt5 import client_from_settings
from core.config import get_settings
from core.db import connect, log_decision, log_event
from core.logging import setup_logging
from core.models import Bar, SignalAction
from core.redis_client import redis_from_settings
from services.risk.evaluator import RiskContext, TradeIntent, check_all
from services.observability.alerts import publish_alert
from services.trader.approvals import (
    payload_from_signal,
    pop_approved,
    queue_for_approval,
    signal_from_payload,
)
from services.trader.execution import execute_signal
from services.trader.feature_store import (
    compute_features,
    detect_regime,
    is_new_bar,
    publish_features,
    store_bar_close,
)
from services.trader.position_manager import manage_positions
from strategies.registry import build_registry, strategy_for_regime

log = structlog.get_logger()
HEARTBEAT_KEY = "frx:heartbeat:trader"
HALT_KEY = "frx:halt"


async def _update_equity_trackers(rds, account: dict) -> tuple[float, float]:
    equity = float(account.get("equity", 0))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day_date = await rds.get("frx:equity:day_date")
    if day_date != today:
        await rds.set("frx:equity:day_date", today)
        await rds.set("frx:equity:day_start", str(equity))
    day_start = float(await rds.get("frx:equity:day_start") or equity)
    peak = float(await rds.get("frx:equity:peak") or equity)
    if equity > peak:
        peak = equity
        await rds.set("frx:equity:peak", str(peak))
    return peak, day_start


async def _execute_approved(rds, client, conn, settings) -> None:
    approved = await pop_approved(rds)
    for item in approved:
        signal = signal_from_payload(item)
        decision_id = uuid.UUID(item["decision_id"])
        lots = float(item.get("lots") or 0.01)
        result = await asyncio.to_thread(
            execute_signal, client, conn, settings, signal, decision_id, lots
        )
        log.info("trader_approved_executed", decision_id=item["decision_id"], result=result)


async def run() -> None:
    setup_logging("trader")
    settings = get_settings()
    try:
        settings.assert_live_safety()
    except RuntimeError as exc:
        log.error("trader_refusing_start", error=str(exc))
        raise SystemExit(1) from exc
    if settings.trading_mode == "live":
        log.warning("trader_live_mode", symbols=settings.symbols, manual_approve=settings.manual_approve)
    rds = redis_from_settings(settings)
    registry = build_registry(Path(settings.strategy_config_dir))
    timeframe = settings.primary_timeframe

    log.info(
        "trader_start",
        symbols=settings.symbols,
        timeframe=timeframe,
        shadow_mode=settings.shadow_mode,
        auto_trade=settings.auto_trade,
    )

    client = client_from_settings(settings)
    try:
        while True:
            now_ts = str(int(datetime.now(timezone.utc).timestamp()))
            if await rds.get(HALT_KEY) == "true":
                await rds.set(HEARTBEAT_KEY, now_ts, ex=120)
                await asyncio.sleep(settings.poll_interval_sec)
                continue

            try:
                account = await asyncio.to_thread(client.account)
                peak_equity, day_start_equity = await _update_equity_trackers(rds, account)
                positions = await asyncio.to_thread(client.positions)
                halted = await rds.get(HALT_KEY) == "true"

                with connect(settings) as conn:
                    await _execute_approved(rds, client, conn, settings)

                    for symbol in settings.symbols:
                        raw_bars = await asyncio.to_thread(
                            client.get_rates, symbol, timeframe, settings.bar_count
                        )
                        if len(raw_bars) < 50:
                            log.warning("trader_insufficient_bars", symbol=symbol, count=len(raw_bars))
                            continue

                        bars = [Bar.from_api(b) for b in raw_bars]
                        last_bar = bars[-1]
                        if not await is_new_bar(rds, symbol, timeframe, last_bar.time):
                            await asyncio.to_thread(
                                manage_positions,
                                client,
                                symbol,
                                bars,
                                compute_features(bars),
                                magic=settings.magic_number,
                                weekend_close_symbols=settings.weekend_close_symbol_set,
                            )
                            continue

                        features = compute_features(bars)
                        regime = detect_regime(bars, features)
                        await publish_features(rds, symbol, timeframe, features, regime)
                        await store_bar_close(rds, symbol, timeframe, last_bar.time)

                        pm_actions = await asyncio.to_thread(
                            manage_positions,
                            client,
                            symbol,
                            bars,
                            features,
                            magic=settings.magic_number,
                            weekend_close_symbols=settings.weekend_close_symbol_set,
                        )
                        if pm_actions:
                            log.info("position_manager_actions", symbol=symbol, actions=pm_actions)

                        primary_name, shadow_name = strategy_for_regime(regime.value)
                        if not primary_name:
                            log.info("trader_skip_regime", symbol=symbol, regime=regime.value)
                            continue

                        symbol_info = await asyncio.to_thread(client.symbol_info, symbol)
                        pairs = [(primary_name, False)]
                        if settings.shadow_mode and shadow_name:
                            pairs.append((shadow_name, True))

                        for strategy_name, is_shadow in pairs:
                            strategy = registry[strategy_name]
                            signal = strategy.evaluate(symbol, bars, regime, features)
                            decision_id = uuid.uuid4()

                            risk_status = None
                            risk_reason = None
                            lots = None

                            if signal.action != SignalAction.HOLD and not is_shadow:
                                intent = TradeIntent(
                                    symbol=symbol,
                                    action=signal.action.value,
                                    sl_distance=signal.sl_distance,
                                    tp_distance=signal.tp_distance,
                                    confidence=signal.confidence,
                                )
                                ctx = RiskContext(
                                    account=account,
                                    positions=positions,
                                    symbol_info=symbol_info,
                                    halted=halted,
                                    peak_equity=peak_equity,
                                    day_start_equity=day_start_equity,
                                    settings=settings,
                                )
                                verdict = check_all(ctx, intent)
                                risk_status = verdict.status
                                risk_reason = verdict.reason
                                lots = verdict.lots

                            log_decision(
                                conn,
                                decision_id,
                                symbol=symbol,
                                timeframe=timeframe,
                                strategy_name=signal.strategy_name,
                                strategy_version=signal.strategy_version,
                                regime=regime.value,
                                signal_action=signal.action.value,
                                signal_meta={
                                    **signal.meta,
                                    "shadow": is_shadow,
                                    "confidence": signal.confidence,
                                    "sl": signal.sl_price,
                                    "tp": signal.tp_price,
                                },
                                parameters={"features": features},
                                risk_status=risk_status,
                                risk_reason=risk_reason,
                                mode=settings.trading_mode,
                                git_commit=settings.git_commit,
                            )

                            await rds.publish(
                                "frx:events:signals",
                                json.dumps(
                                    {
                                        "symbol": symbol,
                                        "strategy": signal.strategy_name,
                                        "action": signal.action.value,
                                        "shadow": is_shadow,
                                        "regime": regime.value,
                                        "risk_status": risk_status,
                                        "risk_reason": risk_reason,
                                        "decision_id": str(decision_id),
                                    }
                                ),
                            )

                            if is_shadow or signal.action == SignalAction.HOLD:
                                continue
                            if risk_status != "APPROVE":
                                log.info(
                                    "trader_veto",
                                    symbol=symbol,
                                    reason=risk_reason,
                                    strategy=signal.strategy_name,
                                )
                                continue
                            if not settings.auto_trade:
                                log.info("trader_auto_trade_off", symbol=symbol, decision_id=str(decision_id))
                                continue
                            if settings.manual_approve:
                                await queue_for_approval(
                                    rds,
                                    decision_id,
                                    payload_from_signal(signal, decision_id, lots or 0.01),
                                    ttl_sec=settings.pending_ttl_sec,
                                )
                                log.info("trader_queued_approval", symbol=symbol, decision_id=str(decision_id))
                                continue

                            result = await asyncio.to_thread(
                                execute_signal, client, conn, settings, signal, decision_id, lots or 0.01
                            )
                            await publish_alert(
                                rds,
                                "executed",
                                {
                                    "title": f"frxagents · {symbol} {signal.action.value} executed",
                                    "body": f"{signal.strategy_name} · lots {lots or 0.01}",
                                    "symbol": symbol,
                                    "action": signal.action.value,
                                },
                            )
                            log.info(
                                "trader_executed",
                                symbol=symbol,
                                strategy=signal.strategy_name,
                                result=result,
                            )
                            log_event(
                                conn,
                                "order.executed",
                                result,
                                aggregate_id=str(decision_id),
                                strategy_name=signal.strategy_name,
                                git_commit=settings.git_commit,
                            )

                await rds.set(HEARTBEAT_KEY, now_ts, ex=120)
            except Exception as exc:
                log.exception("trader_error", error=str(exc))
                await rds.set(HEARTBEAT_KEY, now_ts, ex=120)

            await asyncio.sleep(settings.poll_interval_sec)
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(run())
