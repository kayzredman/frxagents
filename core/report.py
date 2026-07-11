from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import psycopg

from core.promotion import max_drawdown_from_snapshots


def _profit_factor(wins_sum: float, losses_sum: float) -> float | None:
    gross_loss = abs(losses_sum)
    if gross_loss <= 0:
        return None
    return round(wins_sum / gross_loss, 2)


def build_report(conn: psycopg.Connection, days: int = 30) -> dict[str, Any]:
    days = max(1, min(days, 365))
    now = datetime.now(timezone.utc)
    period_from = (now.date()).isoformat()

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS trades,
                COUNT(*) FILTER (WHERE t.outcome = 'win') AS wins,
                COUNT(*) FILTER (WHERE t.outcome = 'loss') AS losses,
                COALESCE(SUM(t.pnl), 0)::float AS closed_pnl,
                COALESCE(SUM(t.pnl) FILTER (WHERE t.outcome = 'win'), 0)::float AS gross_profit,
                COALESCE(SUM(t.pnl) FILTER (WHERE t.outcome = 'loss'), 0)::float AS gross_loss
            FROM trade_outcomes t
            WHERE t.ts >= now() - make_interval(days => %s)
            """,
            (days,),
        )
        summary_row = cur.fetchone() or {}
        trades = int(summary_row.get("trades") or 0)
        wins = int(summary_row.get("wins") or 0)
        closed_pnl = round(float(summary_row.get("closed_pnl") or 0), 2)
        gross_profit = float(summary_row.get("gross_profit") or 0)
        gross_loss = float(summary_row.get("gross_loss") or 0)
        win_rate = round(wins / trades * 100, 1) if trades else 0.0
        profit_factor = _profit_factor(gross_profit, gross_loss)

        cur.execute(
            """
            SELECT equity::float AS equity
            FROM account_snapshots
            WHERE ts >= now() - make_interval(days => %s)
            ORDER BY ts ASC
            LIMIT 1
            """,
            (days,),
        )
        eq_start_row = cur.fetchone()
        cur.execute(
            """
            SELECT equity::float AS equity
            FROM account_snapshots
            WHERE ts >= now() - make_interval(days => %s)
            ORDER BY ts DESC
            LIMIT 1
            """,
            (days,),
        )
        eq_end_row = cur.fetchone()
        equity_start = float(eq_start_row["equity"]) if eq_start_row and eq_start_row.get("equity") else None
        equity_end = float(eq_end_row["equity"]) if eq_end_row and eq_end_row.get("equity") else None
        equity_change = (
            round(equity_end - equity_start, 2)
            if equity_start is not None and equity_end is not None
            else None
        )

        cur.execute(
            """
            SELECT date(ts AT TIME ZONE 'UTC') AS day, SUM(pnl)::float AS pnl
            FROM trade_outcomes
            WHERE ts >= now() - make_interval(days => %s)
            GROUP BY 1 ORDER BY 1
            """,
            (days,),
        )
        daily_pnl = [{"day": str(row["day"]), "pnl": round(float(row["pnl"]), 2)} for row in cur.fetchall()]

        cur.execute(
            """
            SELECT date(ts AT TIME ZONE 'UTC') AS day,
                   (array_agg(equity ORDER BY ts DESC))[1]::float AS equity
            FROM account_snapshots
            WHERE ts >= now() - make_interval(days => %s)
            GROUP BY 1 ORDER BY 1
            """,
            (days,),
        )
        equity_series = [
            {"day": str(row["day"]), "equity": round(float(row["equity"]), 2)}
            for row in cur.fetchall()
            if row.get("equity") is not None
        ]

        cur.execute(
            """
            SELECT d.strategy_name AS name,
                   COUNT(*) AS trades,
                   COUNT(*) FILTER (WHERE t.outcome = 'win') AS wins,
                   COALESCE(SUM(t.pnl), 0)::float AS net_pnl,
                   COALESCE(AVG(EXTRACT(EPOCH FROM (t.ts - d.ts)) / 60), 0)::float AS avg_hold_min
            FROM trade_outcomes t
            JOIN decisions d ON d.id = t.decision_id
            WHERE t.ts >= now() - make_interval(days => %s)
            GROUP BY d.strategy_name
            ORDER BY net_pnl DESC
            """,
            (days,),
        )
        by_strategy = []
        for row in cur.fetchall():
            t = int(row["trades"] or 0)
            w = int(row["wins"] or 0)
            by_strategy.append(
                {
                    "name": row["name"],
                    "trades": t,
                    "wins": w,
                    "win_rate_pct": round(w / t * 100, 1) if t else 0.0,
                    "net_pnl": round(float(row["net_pnl"]), 2),
                    "avg_hold_min": round(float(row["avg_hold_min"]), 0),
                }
            )

        cur.execute(
            """
            SELECT COALESCE(t.lessons->>'symbol', d.symbol) AS symbol,
                   COUNT(*) AS trades,
                   COUNT(*) FILTER (WHERE t.outcome = 'win') AS wins,
                   COALESCE(SUM(t.pnl), 0)::float AS net_pnl,
                   COALESCE(AVG(EXTRACT(EPOCH FROM (t.ts - d.ts)) / 60), 0)::float AS avg_hold_min
            FROM trade_outcomes t
            JOIN decisions d ON d.id = t.decision_id
            WHERE t.ts >= now() - make_interval(days => %s)
            GROUP BY 1
            ORDER BY net_pnl DESC
            """,
            (days,),
        )
        by_symbol = []
        for row in cur.fetchall():
            t = int(row["trades"] or 0)
            w = int(row["wins"] or 0)
            by_symbol.append(
                {
                    "name": row["symbol"],
                    "trades": t,
                    "wins": w,
                    "win_rate_pct": round(w / t * 100, 1) if t else 0.0,
                    "net_pnl": round(float(row["net_pnl"]), 2),
                    "avg_hold_min": round(float(row["avg_hold_min"]), 0),
                }
            )

        cur.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE signal_action = 'HOLD') AS holds,
                COUNT(*) FILTER (WHERE signal_action != 'HOLD') AS signals,
                COUNT(*) FILTER (WHERE risk_status = 'APPROVE') AS approved,
                COUNT(*) FILTER (WHERE risk_status = 'VETO') AS vetoed
            FROM decisions
            WHERE ts >= now() - make_interval(days => %s)
            """,
            (days,),
        )
        funnel_row = cur.fetchone() or {}
        cur.execute(
            """
            SELECT risk_reason AS reason, COUNT(*) AS count
            FROM decisions
            WHERE ts >= now() - make_interval(days => %s)
              AND risk_status = 'VETO'
              AND risk_reason IS NOT NULL
            GROUP BY risk_reason
            ORDER BY count DESC
            LIMIT 8
            """,
            (days,),
        )
        top_vetoes = [
            {"reason": row["reason"], "count": int(row["count"])} for row in cur.fetchall()
        ]

        cur.execute(
            """
            SELECT t.ts, COALESCE(t.lessons->>'symbol', d.symbol) AS symbol,
                   d.strategy_name, d.regime, t.outcome, t.pnl::float,
                   t.exit_reason,
                   EXTRACT(EPOCH FROM (t.ts - d.ts)) / 60 AS hold_min
            FROM trade_outcomes t
            JOIN decisions d ON d.id = t.decision_id
            WHERE t.ts >= now() - make_interval(days => %s)
            ORDER BY t.ts DESC
            LIMIT 50
            """,
            (days,),
        )
        trades_list = [
            {
                "ts": row["ts"].isoformat() if row.get("ts") else "",
                "symbol": row["symbol"],
                "strategy": row["strategy_name"],
                "regime": row["regime"],
                "outcome": row["outcome"],
                "pnl": round(float(row["pnl"] or 0), 2),
                "exit_reason": row["exit_reason"],
                "hold_min": round(float(row["hold_min"] or 0), 0),
            }
            for row in cur.fetchall()
        ]

        cur.execute(
            """
            SELECT DISTINCT ON (ts) ts, status
            FROM reconciliations
            WHERE ts >= CURRENT_DATE - make_interval(days => %s)
            ORDER BY ts, id DESC
            """,
            (days,),
        )
        recon_rows = cur.fetchall()
        ok_days = sum(1 for r in recon_rows if r.get("status") == "OK")
        drift_days = sum(1 for r in recon_rows if r.get("status") == "DRIFT")

        cur.execute(
            """
            SELECT date(now() AT TIME ZONE 'UTC' - make_interval(days => %s)) AS from_day,
                   date(now() AT TIME ZONE 'UTC') AS to_day
            """,
            (days,),
        )
        period_row = cur.fetchone() or {}

    max_dd = max_drawdown_from_snapshots(conn, days=days)

    return {
        "period": {
            "days": days,
            "from": str(period_row.get("from_day") or period_from),
            "to": str(period_row.get("to_day") or now.date().isoformat()),
        },
        "summary": {
            "closed_pnl": closed_pnl,
            "equity_start": equity_start,
            "equity_end": equity_end,
            "equity_change": equity_change,
            "trades": trades,
            "wins": wins,
            "losses": int(summary_row.get("losses") or 0),
            "win_rate_pct": win_rate,
            "profit_factor": profit_factor,
            "max_drawdown_pct": max_dd,
        },
        "daily_pnl": daily_pnl,
        "equity_series": equity_series,
        "by_strategy": by_strategy,
        "by_symbol": by_symbol,
        "signal_funnel": {
            "holds": int(funnel_row.get("holds") or 0),
            "signals": int(funnel_row.get("signals") or 0),
            "approved": int(funnel_row.get("approved") or 0),
            "vetoed": int(funnel_row.get("vetoed") or 0),
            "top_vetoes": top_vetoes,
        },
        "trades": trades_list,
        "reconciliation": {"ok_days": ok_days, "drift_days": drift_days},
    }
