from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots


def build_price_chart(data: dict[str, Any]) -> go.Figure:
    bars = data.get("bars") or []
    if not bars:
        fig = go.Figure()
        fig.update_layout(title="No bar data", height=420)
        return fig

    times = [datetime.fromtimestamp(int(b["time"]), tz=timezone.utc) for b in bars]
    fig = make_subplots(rows=1, cols=1)

    fig.add_trace(
        go.Candlestick(
            x=times,
            open=[b["open"] for b in bars],
            high=[b["high"] for b in bars],
            low=[b["low"] for b in bars],
            close=[b["close"] for b in bars],
            name=data.get("symbol", ""),
            increasing_line_color="#26a69a",
            decreasing_line_color="#ef5350",
        )
    )

    levels = data.get("levels") or {}
    for price in levels.get("resistance") or []:
        fig.add_hline(
            y=float(price),
            line_color="rgba(239,83,80,0.7)",
            line_dash="dash",
            annotation_text=f"R {price}",
            annotation_position="right",
        )
    for price in levels.get("support") or []:
        fig.add_hline(
            y=float(price),
            line_color="rgba(38,166,154,0.7)",
            line_dash="dash",
            annotation_text=f"S {price}",
            annotation_position="right",
        )
    pivot = levels.get("pivot")
    if pivot is not None:
        fig.add_hline(
            y=float(pivot),
            line_color="rgba(255,193,7,0.8)",
            line_dash="dot",
            annotation_text=f"P {pivot}",
            annotation_position="right",
        )

    tick = data.get("tick") or {}
    bid = tick.get("bid")
    if bid is not None:
        fig.add_hline(
            y=float(bid),
            line_color="rgba(33,150,243,0.9)",
            line_width=1,
            annotation_text=f"bid {bid}",
            annotation_position="left",
        )

    for pos in data.get("positions") or []:
        entry = float(pos.get("price_open", 0))
        side = pos.get("type", "")
        color = "#26a69a" if side == "BUY" else "#ef5350"
        fig.add_hline(
            y=entry,
            line_color=color,
            line_width=2,
            annotation_text=f"{side} @ {entry}",
            annotation_position="left",
        )
        sl = pos.get("sl")
        tp = pos.get("tp")
        if sl:
            fig.add_hline(y=float(sl), line_color="rgba(244,67,54,0.5)", line_dash="dot")
        if tp:
            fig.add_hline(y=float(tp), line_color="rgba(76,175,80,0.5)", line_dash="dot")

    symbol = data.get("symbol", "")
    tf = data.get("timeframe", "M5")
    regime = data.get("regime") or "—"
    last = data.get("last_decision") or {}
    signal = last.get("signal_action", "—")
    strategy = last.get("strategy_name", "—")

    fig.update_layout(
        title=f"{symbol} · {tf} · {regime} · last: {signal} ({strategy})",
        height=480,
        margin=dict(l=10, r=10, t=50, b=10),
        xaxis_rangeslider_visible=False,
        template="plotly_dark",
        showlegend=False,
    )
    fig.update_xaxes(type="date")
    return fig


def format_positions_table(positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for p in positions:
        rows.append(
            {
                "symbol": p.get("symbol"),
                "side": p.get("type"),
                "lots": p.get("volume"),
                "entry": p.get("price_open"),
                "current": p.get("price_current"),
                "sl": p.get("sl"),
                "tp": p.get("tp"),
                "profit": p.get("profit"),
                "ticket": p.get("ticket"),
            }
        )
    return rows
