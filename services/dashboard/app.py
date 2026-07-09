"""frxagents control dashboard — uses internal API + Redis."""

from __future__ import annotations

import os
import time
from datetime import timedelta

import redis
import streamlit as st

from services.dashboard import components as ui
from services.dashboard.chart import build_price_chart, format_positions_table

st.set_page_config(
    page_title="frxagents",
    layout="wide",
    page_icon="📈",
    initial_sidebar_state="collapsed",
)

USER = os.environ.get("DASHBOARD_USER", "admin")
PASSWORD = os.environ.get("DASHBOARD_PASSWORD", "change-me")


def auth_gate() -> bool:
    if st.session_state.get("authenticated"):
        return True
    with st.form("login"):
        st.subheader("frxagents")
        st.caption("Trading control plane")
        u = st.text_input("User")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", use_container_width=True):
            if u == USER and p == PASSWORD:
                st.session_state.authenticated = True
                st.session_state.api_user = u
                st.session_state.api_pass = p
                st.rerun()
            else:
                st.error("Invalid credentials")
    return False


if not auth_gate():
    st.stop()

api_user = st.session_state.get("api_user", USER)
api_pass = st.session_state.get("api_pass", PASSWORD)
r = redis.from_url(ui.REDIS_URL, decode_responses=True)


@st.fragment(run_every=timedelta(seconds=ui.REFRESH_SEC))
def live_dashboard() -> None:
    try:
        status = ui.api_get("/status", api_user, api_pass)
        account = ui.api_get("/account", api_user, api_pass)
        promo = ui.api_get("/promotion", api_user, api_pass)
        decisions = ui.api_get("/decisions?limit=25", api_user, api_pass)
        positions = ui.api_get("/positions", api_user, api_pass)
        pending = ui.api_get("/pending", api_user, api_pass)
    except Exception as exc:
        st.error(f"API unreachable: {exc}")
        return

    mode = status.get("mode", "demo").upper()
    halted = status.get("halt", False)
    mode_color = "orange" if mode == "LIVE" else "blue"

    top_l, top_r = st.columns([4, 1])
    with top_l:
        st.title("frxagents")
    with top_r:
        st.markdown(f":{mode_color}[**{mode}**]")
        st.caption("HALT ON" if halted else "trading allowed")

    equity = float(account.get("equity", 0))
    day_start = r.get("frx:equity:day_start")
    daily_pnl = equity - float(day_start) if day_start else 0.0
    tick_age = r.get("frx:mt5:last_tick_age") or "—"

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Balance", f"{account.get('balance', 0):,.2f}")
    m2.metric("Equity", f"{equity:,.2f}")
    m3.metric("Daily PnL", f"{daily_pnl:+,.2f}")
    m4.metric("MT5", "OK" if status.get("mt5_healthy") else "DOWN")
    m5.metric("Tick age", f"{tick_age}s")

    chart_symbol = st.selectbox(
        "Chart symbol",
        ui.ACTIVE_SYMBOLS,
        index=0,
        key="chart_symbol",
        label_visibility="collapsed",
    )
    try:
        chart_data = ui.api_get(f"/chart/{chart_symbol}?count=150", api_user, api_pass)
        st.subheader(f"Live chart · {chart_symbol}")
        st.plotly_chart(build_price_chart(chart_data), use_container_width=True)
        chart_positions = format_positions_table(chart_data.get("positions") or [])
    except Exception as exc:
        st.warning(f"Chart unavailable: {exc}")
        chart_positions = format_positions_table(positions) if positions else []

    st.subheader("Agents")
    hb = status.get("heartbeats", {})
    agents = st.columns(4)
    agent_names = [
        ("watchdog", hb.get("watchdog")),
        ("supervisor", hb.get("supervisor")),
        ("trader", hb.get("trader")),
        ("reconciliation", hb.get("reconciliation")),
    ]
    for col, (name, val) in zip(agents, agent_names):
        state, detail = ui.heartbeat_state(val)
        with col:
            ui.agent_card(name, state, detail)

    st.subheader("Promotion gates")
    gates = promo.get("gates", {})
    passed = promo.get("gates_passed", 0)
    total = promo.get("gates_total", len(gates))
    st.progress(passed / total if total else 0, text=f"{passed}/{total} passed")
    gcols = st.columns(3)
    for i, (key, ok) in enumerate(gates.items()):
        with gcols[i % 3]:
            st.markdown(f"{'✅' if ok else '⬜'} {ui.gate_label(key)}")

    metrics = promo.get("metrics", {})
    soak1, soak2, soak3, soak4 = st.columns(4)
    soak1.metric("Closed trades", metrics.get("trades", 0))
    soak2.metric("Win rate", f"{metrics.get('win_rate_pct', 0)}%")
    soak3.metric("Total PnL", f"${metrics.get('total_pnl', 0):,.2f}")
    soak4.metric("Max DD", f"{metrics.get('max_drawdown_pct', 0)}%")

    st.subheader("Symbols")
    sym_cols = st.columns(max(len(ui.ACTIVE_SYMBOLS), 1))
    regimes = status.get("regimes", {})
    for i, sym in enumerate(ui.ACTIVE_SYMBOLS):
        regime = regimes.get(sym) or r.get(f"frx:regime:{sym}:{ui.TIMEFRAME}") or "—"
        pause = ui.pause_remaining(r, sym)
        label = regime
        if pause:
            label = f"{regime} · {pause}"
        with sym_cols[i]:
            st.metric(sym, label)

    if pending:
        st.subheader("Approve queue")
        for item in pending:
            c1, c2, c3 = st.columns([4, 1, 1])
            did = item.get("decision_id", "")
            with c1:
                st.write(
                    f"**{item.get('symbol')}** {item.get('action')} · "
                    f"{item.get('strategy_name')} · lots {item.get('lots')}"
                )
                st.caption(f"id {did[:8]}…")
            with c2:
                if st.button("Approve", key=f"a_{did}"):
                    ui.api_post(f"/pending/{did}/approve", api_user, api_pass)
                    st.rerun()
            with c3:
                if st.button("Reject", key=f"r_{did}"):
                    ui.api_post(f"/pending/{did}/reject", api_user, api_pass)
                    st.rerun()

    st.subheader("Controls")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Engage halt", type="primary"):
            ui.api_post("/halt", api_user, api_pass)
            st.rerun()
    with c2:
        if st.button("Clear halt"):
            ui.api_delete("/halt", api_user, api_pass)
            st.rerun()
    with c3:
        if st.button("Close all bot positions"):
            with st.spinner("Closing…"):
                result = ui.api_post("/positions/close-all", api_user, api_pass)
            st.success(f"Closed {result.get('closed', 0)} position(s)")
            time.sleep(1)
            st.rerun()

    left, right = st.columns([3, 2])

    with left:
        st.subheader("Decision feed")
        if decisions:
            st.dataframe(
                [
                    {
                        "time": d.get("ts"),
                        "symbol": d.get("symbol"),
                        "strategy": d.get("strategy_name"),
                        "regime": d.get("regime"),
                        "signal": d.get("signal_action"),
                        "risk": d.get("risk_status"),
                        "reason": d.get("risk_reason"),
                    }
                    for d in decisions
                ],
                use_container_width=True,
                height=320,
            )
        else:
            st.info("Waiting for M5 bar closes…")

    with right:
        st.subheader("Bot positions")
        if chart_positions:
            st.dataframe(chart_positions, use_container_width=True, height=200)
        elif positions:
            st.dataframe(format_positions_table(positions), use_container_width=True, height=200)
        else:
            st.info("No open bot positions")

        st.subheader("PnL history")
        try:
            series = ui.fetch_pnl_series(30)
            if series:
                import pandas as pd

                df = pd.DataFrame(series)
                df["cumulative"] = df["pnl"].cumsum()
                st.line_chart(df.set_index("day")["cumulative"])
            else:
                st.caption("No closed trades yet")
        except Exception as exc:
            st.caption(f"PnL chart unavailable: {exc}")

    st.caption(
        f"Reconciliation: {status.get('reconciliation', '—')} · "
        f"Auto-refresh {ui.REFRESH_SEC}s · "
        f"{time.strftime('%H:%M:%S UTC', time.gmtime())}"
    )


live_dashboard()
