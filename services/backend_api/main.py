from __future__ import annotations

import asyncio
import json
import secrets
from contextlib import asynccontextmanager
from typing import Any

import psycopg
import redis
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from bridge.mt5 import Mt5HttpClient
from core.config import get_settings
from core.db import connect
from core.assessment import build_assessment
from core.promotion import compute_promotion
from core.symbol_registry import list_registry, load_symbol_profile, sync_registry_from_mt5
from core.report import build_report
from core.trails import build_trails
from services.reconciliation.outcomes import soak_metrics
from services.observability.alerts import publish_alert_sync
from core.halt import clear_halt, engage_manual_halt
from services.backend_api.chart import fetch_chart_payload
from services.backend_api.push_routes import register_push_routes
from services.observability.collector import run_collector
from services.observability.metrics import FRX_INFO

HALT_KEY = "frx:halt"
PENDING_SET = "frx:pending:ids"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    FRX_INFO.info({"git_commit": settings.git_commit, "image_tag": settings.image_tag})
    collector = asyncio.create_task(run_collector(settings.metrics_collector_interval_sec))
    yield
    collector.cancel()
    try:
        await collector
    except asyncio.CancelledError:
        pass


app = FastAPI(title="frxagents API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8503",
        "http://127.0.0.1:8503",
    ],
    allow_origin_regex=(
        r"https?://("
        r"localhost|127\.0\.0\.1"
        r"|192\.168\.\d{1,3}\.\d{1,3}"
        r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
        r")(:\d+)?"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
security = HTTPBasic()


def auth(credentials: HTTPBasicCredentials = Depends(security)) -> None:
    settings = get_settings()
    user_ok = secrets.compare_digest(credentials.username, settings.dashboard_user)
    pass_ok = secrets.compare_digest(credentials.password, settings.dashboard_password)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


def rds() -> redis.Redis:
    return redis.from_url(get_settings().redis_url, decode_responses=True)


def mt5() -> Mt5HttpClient:
    s = get_settings()
    return Mt5HttpClient(s.mt5_api_url, s.mt5_api_token, timeout=60)


register_push_routes(app, auth, rds)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/status")
def system_status(_: None = Depends(auth)) -> dict[str, Any]:
    r = rds()
    s = get_settings()
    return {
        "halt": r.get(HALT_KEY) == "true",
        "mt5_healthy": r.get("frx:mt5:healthy") == "true",
        "reconciliation": r.get("frx:reconciliation:status"),
        "tick_age_sec": r.get("frx:mt5:last_tick_age"),
        "equity_day_start": r.get("frx:equity:day_start"),
        "heartbeats": {
            "watchdog": r.get("frx:heartbeat:watchdog"),
            "supervisor": r.get("frx:heartbeat:supervisor"),
            "trader": r.get("frx:heartbeat:trader"),
            "reconciliation": r.get("frx:heartbeat:reconciliation"),
        },
        "regimes": {sym: r.get(f"frx:regime:{sym}:{s.primary_timeframe}") for sym in s.symbols},
        "mode": s.trading_mode,
        "symbols": s.symbols,
        "timeframe": s.primary_timeframe,
    }


@app.get("/metrics/soak")
def metrics_soak(_: None = Depends(auth)) -> dict[str, Any]:
    raw = rds().get("frx:soak:metrics")
    if raw:
        return json.loads(raw)
    with connect(get_settings()) as conn:
        return soak_metrics(conn)


@app.get("/promotion")
def promotion_gates(_: None = Depends(auth)) -> dict[str, Any]:
    raw = rds().get("frx:promotion:status")
    if raw:
        return json.loads(raw)
    with connect(get_settings()) as conn:
        return compute_promotion(conn, rds(), get_settings())


@app.get("/assessment")
def soak_assessment(_: None = Depends(auth)) -> dict[str, Any]:
    """Demo soak performance assessment — live remains blocked until manual review."""
    with connect(get_settings()) as conn:
        return build_assessment(conn, rds(), get_settings())


@app.get("/symbols/registry")
def symbols_registry(enabled_only: bool = False, _: None = Depends(auth)) -> list[dict[str, Any]]:
    with connect(get_settings()) as conn:
        return list_registry(conn, enabled_only=enabled_only)


@app.post("/symbols/sync")
def symbols_sync(_: None = Depends(auth)) -> dict[str, Any]:
    settings = get_settings()
    client = Mt5HttpClient(settings.mt5_api_url, settings.mt5_api_token, timeout=120)
    try:
        with connect(settings) as conn:
            counts = sync_registry_from_mt5(conn, client, profile=load_symbol_profile())
        return {"status": "ok", **counts}
    finally:
        client.close()


@app.get("/trails")
def bot_trails(limit: int = 40, _: None = Depends(auth)) -> list[dict[str, Any]]:
    """Live agent trail — narrative feed from decisions and key events."""
    with connect(get_settings()) as conn:
        return build_trails(conn, limit=min(limit, 100))


@app.get("/decisions")
def list_decisions(limit: int = 30, _: None = Depends(auth)) -> list[dict[str, Any]]:
    with connect(get_settings()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, ts, symbol, strategy_name, regime, signal_action,
                       risk_status, risk_reason
                FROM decisions ORDER BY ts DESC LIMIT %s
                """,
                (min(limit, 200),),
            )
            return [dict(row) for row in cur.fetchall()]


@app.get("/account")
def account(_: None = Depends(auth)) -> dict[str, Any]:
    client = mt5()
    try:
        return client.account()
    finally:
        client.close()


@app.get("/positions")
def positions(_: None = Depends(auth)) -> list[dict[str, Any]]:
    s = get_settings()
    client = mt5()
    try:
        all_pos = client.positions()
        return [p for p in all_pos if p.get("magic") == s.magic_number]
    finally:
        client.close()


@app.get("/pending")
def pending_approvals(_: None = Depends(auth)) -> list[dict[str, Any]]:
    r = rds()
    out = []
    for did in sorted(r.smembers(PENDING_SET)):
        raw = r.hget(f"frx:pending:{did}", "payload")
        if not raw:
            continue
        item = json.loads(raw)
        item["decision_id"] = did
        item["status"] = r.get(f"frx:approve:{did}") or "pending"
        out.append(item)
    return out


@app.post("/pending/{decision_id}/approve")
def approve(decision_id: str, _: None = Depends(auth)) -> dict[str, str]:
    set_approval_sync(rds(), decision_id, True)
    return {"status": "approved"}


@app.post("/pending/{decision_id}/reject")
def reject(decision_id: str, _: None = Depends(auth)) -> dict[str, str]:
    set_approval_sync(rds(), decision_id, False)
    return {"status": "rejected"}


@app.post("/halt")
def engage_halt(_: None = Depends(auth)) -> dict[str, str]:
    r = rds()
    engage_manual_halt(r)
    publish_alert_sync(
        r,
        "halt",
        {
            "title": "frxagents · HALT engaged",
            "body": "Trading halted from dashboard (manual)",
        },
    )
    return {"halt": "true", "manual": "true"}


@app.delete("/halt")
def clear_halt_endpoint(_: None = Depends(auth)) -> dict[str, str]:
    r = rds()
    if not clear_halt(r, manual=True):
        return {"halt": "true", "manual": "true", "note": "manual halt remains"}
    return {"halt": "false"}


@app.post("/positions/close-all")
def close_all_positions(_: None = Depends(auth)) -> dict[str, Any]:
    s = get_settings()
    client = mt5()
    try:
        ours = [p for p in client.positions() if p.get("magic") == s.magic_number]
        results = []
        for pos in ours:
            ticket = int(pos["ticket"])
            results.append({"ticket": ticket, "result": client.close_position(ticket)})
        return {"closed": len(results), "details": results}
    finally:
        client.close()


@app.get("/chart/{symbol}")
def chart_data(symbol: str, count: int = 150, _: None = Depends(auth)) -> dict[str, Any]:
    if symbol not in get_settings().symbols:
        raise HTTPException(status_code=404, detail="symbol not active")
    return fetch_chart_payload(symbol, min(count, 500))


@app.get("/report")
def report(days: int = 30, _: None = Depends(auth)) -> dict[str, Any]:
    with connect(get_settings()) as conn:
        return build_report(conn, days=min(max(days, 1), 365))


@app.get("/pnl/daily")
def pnl_daily(days: int = 30, _: None = Depends(auth)) -> list[dict[str, Any]]:
    with connect(get_settings()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT date(ts AT TIME ZONE 'UTC') AS day, SUM(pnl)::float AS pnl
                FROM trade_outcomes
                WHERE ts >= now() - make_interval(days => %s)
                GROUP BY 1 ORDER BY 1
                """,
                (min(days, 365),),
            )
            return [{"day": str(row["day"]), "pnl": float(row["pnl"])} for row in cur.fetchall()]
