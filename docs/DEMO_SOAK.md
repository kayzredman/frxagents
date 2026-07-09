# Demo soak — performance before live

Live trading is **intentionally blocked** until you complete demo soak and manually approve promotion.

## Workflow

1. **Start stack** — `make up` (+ `make mt5-up` if needed)
2. **Soak prep** — `make soak-ready` (MT5 check, clear stale halt)
3. **Run demo** — bots trade during **07:00–20:00 UTC** on `ACTIVE_SYMBOLS`
4. **Monitor** — desk `:8503`, Grafana `:3000`, push alerts
5. **Assess** — `GET /assessment` (or desk promotion card)
6. **Review** — only when all 6 gates pass + you agree performance is acceptable
7. **Live** (later) — `make live-preflight` + `.env.live` + `LIVE_CONFIRM=yes`

## Promotion gates (all required)

| Gate | Target |
|------|--------|
| Trades | ≥ 30 closed |
| Profit factor | ≥ 1.2 |
| Max drawdown | ≤ 8% |
| Reconciliation | 7 days OK, zero drift |
| MT5 | Healthy |
| Halt | Off |

Passing gates sends a **push notification for human review** — it does **not** enable live.

## Symbol registry

- Profile: `config/symbols/demo.yaml` (curated spreads + candidates)
- Full MT5 catalog sync: daily via supervisor, or `make sync-symbols`
- API: `GET /symbols/registry`, `POST /symbols/sync`

To add a symbol: enable in `demo.yaml`, add to `ACTIVE_SYMBOLS` in `.env`, restart trader.

## Walk-forward

Weekly offline param search runs in the `analytics` container. Results in Redis `frx:walkforward:last_results` and `data/walkforward/`.

Manual run: `make walkforward`

## Resilience (long soak)

Agents are built to run for days without manual restarts:

- **Session-aware watchdog** — stale ticks and `trade_not_allowed` off-hours do not trip halt
- **Auto-recover halt** — after 3 consecutive healthy checks, auto halts clear (manual halt from desk stays sticky)
- **MT5 retries** — bridge client retries 502/503/timeouts with backoff
- **Long-lived HTTP clients** — one connection per service loop, not per tick
- **Reconciliation** — requires 2 consecutive drift cycles before halt; tolerance $5
- **MT5 VM reboot** — disabled (`reboot_interval: 0`) during demo soak

Manual halt from desk sets `frx:halt:manual` and will not auto-clear.

## Commands

```bash
make soak-ready      # MT5 + halt check
make sync-symbols    # refresh registry from MT5
make migrate         # includes 004_symbol_registry.sql
curl -u admin:pass http://127.0.0.1:8502/assessment
```
