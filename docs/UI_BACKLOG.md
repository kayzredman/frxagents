# UI backlog — complete (Streamlit + Plotly)

## Shipped

- [x] Live agent cards
- [x] Auto-refresh decision feed (10s)
- [x] Promotion gate checklist
- [x] Per-symbol cooldown indicators
- [x] Approve queue
- [x] Daily PnL chart
- [x] Kill switch + close-all positions
- [x] **Embedded candlestick chart** (Plotly, M5 bars from MT5)
- [x] **S/R + pivot overlays** from `config/strategies/xauusd_sr.yaml`
- [x] **Regime + last signal** in chart title
- [x] **Bot positions on chart** (entry / SL / TP lines)
- [x] **Positions table** with entry, SL, TP, unrealized PnL
- [x] **React trading desk** (`ui/desk`) — mockup layout, API-backed, `:8503` in Docker
- [x] **Browser push notifications** — Web Push + desk toggle (⋮ → Signal alerts)
- [x] **Observability** — Prometheus `:9090`, Grafana `:3000`, `/metrics` on API

## Monitoring layout

1. frxagents desk `:8503` (or `make desk-dev` → `:5173`) — chart + controls + push alerts (primary bot UI)
2. Grafana `http://127.0.0.1:3000` — metrics dashboard (admin / `GRAFANA_PASSWORD`)
3. Prometheus `http://127.0.0.1:9090` — scrape targets
4. Streamlit `:8501` — legacy fallback
5. Exness web — optional second chart view
6. noVNC — MT5 troubleshooting only
