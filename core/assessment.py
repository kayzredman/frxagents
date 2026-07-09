from __future__ import annotations

from typing import Any

import psycopg
import redis

from core.promotion import compute_promotion

GATE_LABELS = {
    "trades_30": "At least 30 closed demo trades",
    "profit_factor_1_2": "Profit factor ≥ 1.2",
    "max_drawdown_8pct": "Max drawdown ≤ 8%",
    "reconciliation_7d": "7 consecutive days reconciliation OK (no drift)",
    "mt5_healthy": "MT5 bridge healthy",
    "not_halted": "Trading not halted",
}


def build_assessment(conn: psycopg.Connection, rds: redis.Redis, settings) -> dict[str, Any]:
    promo = compute_promotion(conn, rds, settings)
    gates = promo.get("gates", {})
    metrics = promo.get("metrics", {})
    blockers: list[str] = []

    trades = int(metrics.get("trades", 0))
    if not gates.get("trades_30"):
        blockers.append(f"Need {max(0, 30 - trades)} more closed trades (have {trades})")
    pf = metrics.get("profit_factor")
    if not gates.get("profit_factor_1_2"):
        blockers.append(f"Profit factor {pf} below 1.2 target")
    if not gates.get("max_drawdown_8pct"):
        blockers.append(f"Max drawdown {metrics.get('max_drawdown_pct')}% exceeds 8%")
    if not gates.get("reconciliation_7d"):
        blockers.append(
            f"Reconciliation: {promo.get('reconciliation_ok_days_7d', 0)}/7 OK days, "
            f"{promo.get('reconciliation_drift_days_7d', 0)} drift day(s)"
        )
    if not gates.get("mt5_healthy"):
        blockers.append("MT5 bridge not healthy")
    if not gates.get("not_halted"):
        blockers.append("Trading halt is engaged")

    ready = promo.get("ready_for_live_review", False)
    if ready:
        verdict = "ready_for_human_review"
        recommendation = (
            "All promotion gates passed. Schedule a manual review before live — "
            "live stack remains blocked until you run make live-preflight and set LIVE_CONFIRM=yes."
        )
    elif trades < 10:
        verdict = "soak_early"
        recommendation = "Early soak — keep demo running during session hours. No live consideration yet."
    else:
        verdict = "soak_in_progress"
        recommendation = "Demo soak in progress. Continue until all gates pass, then review performance manually."

    return {
        **promo,
        "verdict": verdict,
        "live_promotion_blocked": True,
        "live_requires_manual_review": True,
        "blockers": blockers,
        "gate_labels": GATE_LABELS,
        "recommendation": recommendation,
        "trading_mode": settings.trading_mode,
    }
