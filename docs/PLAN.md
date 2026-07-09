# frxagents — Docker-First Exness Trading Bot Stack

> **Status:** Planning / QA synthesis complete — not yet building  
> **Last updated:** 2026-07-09  
> **QA inputs:** [ARCHITECTURE_QA_01.md](ARCHITECTURE_QA_01.md), [ARCHITECTURE_QA_02.md](ARCHITECTURE_QA_02.md)

---

## Table of contents

1. [Your current screen (confirmed)](#your-current-screen-confirmed)
2. [Web terminal vs MT5 — can we use the web UI?](#web-terminal-vs-mt5--can-we-use-the-web-ui)
3. [Cheap but effective setup (recommended)](#cheap-but-effective-setup-recommended)
4. [Executive summary](#executive-summary)
5. [Architecture](#architecture)
3. [Why Docker changes the flow](#why-docker-changes-the-flow)
4. [Infrastructure choice: mt5-httpapi](#infrastructure-choice-mt5-httpapi)
5. [Exness-specific configuration](#exness-specific-configuration)
6. [Trading scope (demo → live)](#trading-scope-demo--live)
7. [Agent system design](#agent-system-design)
8. [Decision quality, learning, and self-healing](#decision-quality-learning-and-self-healing)
9. [QA synthesis and gap closure](#qa-synthesis-and-gap-closure)
10. [MT5 REST API contract (bridge layer)](#mt5-rest-api-contract-bridge-layer)
11. [Data model and audit trail](#data-model-and-audit-trail)
12. [Order execution and idempotency](#order-execution-and-idempotency)
13. [Risk engine specification](#risk-engine-specification)
14. [Monitoring and operations](#monitoring-and-operations)
15. [Docker Compose and volumes](#docker-compose-and-volumes)
16. [Failure modes and recovery](#failure-modes-and-recovery)
17. [Security model](#security-model)
18. [Latency and performance expectations](#latency-and-performance-expectations)
19. [Phased rollout](#phased-rollout)
20. [Open decisions before build](#open-decisions-before-build)
21. [Implementation todos](#implementation-todos)

---

## Your current screen (confirmed)

From your Exness browser session:

| Field | Value |
|-------|-------|
| Platform | **Exness Terminal** (web, TradingView charts) |
| Account type | **Demo Standard** |
| Currency | **USD** |
| Balance / equity | **$11,000.00** |
| Active chart | **XAU/USD (gold)** on **M1** |
| Other tabs open | BTC, EUR/USD, US30 |
| Default lot | **0.01** |
| Open positions | None |
| Current gold price | ~4124.50 (bid/ask spread ~24 pts visible) |
| Chart overlays | Manual S/R levels (4202, 4180, 4114 resistance; 4055 pivot; 4021, 3985 support) |

**Important:** This is the Exness **web terminal** — great for watching price action, but it **cannot run bots or EAs**. Exness explicitly disables automated trading on web/Exness Terminal. Bot execution must go through **MT5** (our Docker stack) on the **same MT5 account**; trades then appear in this web UI automatically.

---

## Web terminal vs MT5 — can we use the web UI?

### Short answer: use web for **monitoring**, not for **bot execution**

| Approach | Cost | Effectiveness | Verdict |
|----------|------|---------------|---------|
| **Browser automation** (Playwright clicks Buy/Sell) | Low RAM | Poor — breaks on UI updates, no stable API, ToS risk, missed fills | **Do not use** |
| **Exness web terminal API** | — | Does not exist for retail order placement | **Not available** |
| **MT5 in Docker** (`mt5-httpapi`) | Free, ~8GB RAM + disk | Reliable — real orders, audit trail, same account syncs to web | **Recommended** |
| **MetaApi cloud** (hosted MT5 bridge) | ~$30–100+/mo | Reliable, no local Windows VM | Optional paid alternative |

### Why browser bots fail for trading

- UI selectors change without notice
- Session timeouts, 2FA, captchas
- Cannot guarantee order ack before next tick (critical on M1 gold)
- No structured deal history for reconciliation
- One missed click = wrong position size on a leveraged instrument

### What the web terminal IS good for

Exness Terminal is built on **MT5 accounts** — the same login works on web and MT5 desktop. Use it as your **human dashboard**:

- Watch XAU/USD price action with TradingView (as you do now)
- Confirm bot fills appear under **Open** positions
- Manual override (close a bad trade) if kill switch is not enough
- Check balance/equity/margin in familiar UI

```mermaid
flowchart LR
    subgraph execute [Bot execution - headless]
        Agents["frxagents"] --> MT5Docker["MT5 in Docker"]
        MT5Docker --> Exness["Exness servers"]
    end

    subgraph monitor [Your screen - browser]
        WebUI["Exness web terminal"]
        AgentDash["frxagents dashboard :8501"]
    end

    Exness --> WebUI
    Agents --> AgentDash
```

You keep trading **exactly the UI you showed** for watching. Bots run invisibly via MT5 underneath.

---

## Cheap but effective setup (recommended)

**Goal:** minimal spend, maximum reliability.

### Tier 1 — Free local stack (our plan)

| Piece | Cost | Role |
|-------|------|------|
| Exness demo account | Free | Already have ($11k Standard demo) |
| Exness web terminal | Free | **Your main chart** — keep using this |
| `mt5-httpapi` Docker | Free | Headless MT5 + REST API on your Linux box |
| `frxagents` containers | Free | Agents, risk, audit |
| noVNC | Free | Only for first-time MT5 setup / troubleshooting — not daily use |

**Daily monitoring layout (3 browser tabs):**

1. **Exness web** — XAU/USD M1 chart, positions, balance (what you have now)
2. **frxagents dashboard** — agent status, signals, kill switch, decision log
3. **noVNC** — only when MT5 needs attention (algo off, reconnect)

### Tier 2 — Paid alternative (skip Windows VM)

If Docker/KVM proves painful, **MetaApi** (~cloud MT5 bridge) lets Linux agents trade without a local Windows VM. Trade-off: monthly fee, external dependency, credentials on their cloud. Defer unless Tier 1 fails.

### Demo symbols (from your screen)

| Priority | Symbol (MT5 Standard suffix) | Timeframe demo | Notes |
|----------|------------------------------|----------------|-------|
| 1 | `XAUUSDm` | **M5 or H1** (not M1 initially) | Your active chart; M1 + Docker latency is risky for v1 |
| 2 | `EURUSDm` | H1 | Tab already open |
| 3 | `US30m` | H1 | Indices, wider spread — stricter risk filter |
| 4 | `BTCUSDm` | H1 | Crypto tab open; 24/7 but volatile — later phase |

Your manual S/R levels (4202, 4180, 4114 / 4055 / 4021, 3985) are a natural first **signal strategy** candidate: bot trades bounces off levels agents detect from OHLC data (not screen scraping).

---

## Executive summary

Build a multi-agent trading system for **Exness via MetaTrader 5**, running on your **Linux machine with Docker**. The stack splits into:

- **Windows VM container** (`mt5-httpapi`): real MT5 terminal + REST API bridge
- **Linux containers** (`frxagents`): agents, risk, dashboard, Postgres, Redis

Agents never import `MetaTrader5` directly. They call HTTP endpoints on the bridge. You monitor via **Exness web terminal** (your current screen) + **Streamlit dashboard** (agents, PnL, kill switch). noVNC is setup/troubleshooting only.

**Demo first.** Live only after soak gates pass. Primary symbol **XAUUSDm**; start **M5 or H1** on demo (you watch M1 on web, bots poll slower bar closes); scale to faster timeframes on live only after soak.

---

## Architecture

```mermaid
flowchart TB
    subgraph host [Linux Host - Docker Engine + KVM]
        subgraph linuxStack [frxagents Linux containers]
            Dashboard["dashboard :8501"]
            Supervisor["supervisor"]
            Risk["risk-engine"]
            Redis["redis"]
            Postgres["postgres"]
            Supervisor --> Risk
            Supervisor --> Redis
            Supervisor --> Postgres
            Dashboard --> Supervisor
            Dashboard --> Redis
        end

        subgraph mt5Stack [mt5-httpapi container]
            WinVM["Windows 11 tiny VM"]
            MT5["MT5 + Exness"]
            Nginx["nginx :8888"]
            RestAPI["per-terminal Flask API"]
            NoVNC["noVNC :8006"]
            WinVM --> MT5
            MT5 --> RestAPI
            RestAPI --> Nginx
            WinVM --> NoVNC
        end
    end

    Browser["Your browser"] --> Dashboard
    Browser --> NoVNC
    Supervisor -->|"HTTP Bearer token"| Nginx
    Dashboard --> Nginx
    MT5 --> ExnessServers["Exness trade servers"]
```

### Component placement

| Component | Location | Protocol |
|-----------|----------|----------|
| MT5 terminal | Windows VM container | — |
| Market data + orders | mt5-httpapi REST | HTTP/JSON |
| Agent logic | `supervisor` container | asyncio + Redis |
| Risk veto | `risk` container | HTTP to bridge + Redis |
| Audit log | `postgres` container | SQL |
| Halt / heartbeat | `redis` container | pub/sub + keys |
| Visual MT5 | noVNC `localhost:8006` | browser |
| Agent dashboard | Streamlit `localhost:8501` | browser |

---

## Why Docker changes the flow

### Before (single Windows PC)

```
Python agents ──in-process──► MetaTrader5 lib ──► MT5.exe ──► Exness
```

### After (Docker on Linux)

```
Python agents ──HTTP──► mt5-httpapi ──in-VM──► MetaTrader5 lib ──► MT5.exe ──► Exness
```

### Practical workflow changes

| Task | Old flow | Docker flow |
|------|----------|-------------|
| First setup | Install MT5 on Windows, pip install MetaTrader5 | `docker compose up`, wait for VM bootstrap (~10 min first run) |
| Login Exness | MT5 login dialog | noVNC once + `config.yaml` auto-login |
| Smoke test | `python smoke.py` with MT5 import | `python smoke.py` hits `http://mt5:8888/exness/demo/ping` |
| Daily start | Open MT5, run script | `docker compose up -d` |
| Visual confirm | MT5 window on desktop | noVNC tab or RDP `:3389` |
| Tear down | Close apps | `docker compose down` (volumes persist) |
| Reset MT5 VM | Reinstall Windows | `docker compose down -v` (destructive) |

### Roll-up commands

```bash
# Full demo stack
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d

# Agents only (keep MT5 VM running)
docker compose stop supervisor dashboard risk

# Full stop, keep data
docker compose down

# Nuclear reset (wipes Windows VM volume)
docker compose down -v
```

---

## Infrastructure choice: mt5-httpapi

### Decision: adopt mt5-httpapi (Option A), abstract behind adapter

| Criterion | mt5-httpapi (A) | dockur + custom bridge (B) |
|-----------|-----------------|----------------------------|
| Time to first order | ~1 day | ~1–2 weeks |
| Maintenance burden | Low (upstream handles VM bootstrap) | High (you own Windows + API) |
| Roll-up ease | `make up` / compose up | Manual noVNC setup each reset |
| API flexibility | Fixed REST shape | Fully custom |
| Multi-account | Built-in via `config.yaml` | You build it |
| TA indicators | Built-in wickworks sidecar | You add pandas-ta etc. |

**Strategy:** Use A now. Implement `MT5Bridge` protocol in `frxagents` so B is a drop-in swap later if needed.

```python
# services/bridge-client/protocol.py
class MT5Bridge(Protocol):
    async def ping(self) -> bool: ...
    async def get_account(self) -> AccountInfo: ...
    async def get_positions(self, symbol: str | None = None) -> list[Position]: ...
    async def get_rates(self, symbol: str, timeframe: str, count: int) -> list[Bar]: ...
    async def place_market_order(self, req: MarketOrderRequest) -> TradeResult: ...
    async def close_position(self, ticket: int, volume: float | None = None) -> TradeResult: ...
```

### Host requirements

- Docker Engine (not Docker Desktop for Linux — no KVM)
- `/dev/kvm` accessible
- **8 GB RAM minimum**, 16 GB comfortable
- **25 GB disk** minimum for Windows VM + MT5
- **4 GB+ swap** (mt5-httpapi runs VM on swap by design at 512M limit)

```bash
ls -l /dev/kvm          # must exist
groups | grep docker    # user in docker group
```

### mt5-httpapi resource modes

| Mode | Container RAM | Use case |
|------|---------------|----------|
| Default (512M + swap) | Light polling, 1 terminal, swing bots | Demo / dev |
| 4–8 GB | Deep history scrape, multi-terminal | Backfill jobs only |
| Dedicated host | HFT / scalping | Not this stack |

---

## Exness-specific configuration

### Account setup (manual, one-time)

1. Exness Personal Area → **Open New Account** → MT5 → **Demo**
2. Copy from expanded account card (exact strings, case-sensitive):
   - MT5 login number
   - Server (e.g. `Exness-MT5Trial9`, `Exness-MT5Real40` — yours will differ)
   - Trading password (not Personal Area password)
3. Note account type → determines **symbol suffix**

### Symbol suffixes (critical for order errors)

| Exness account type | Suffix | Examples |
|---------------------|--------|----------|
| Standard | `m` | `EURUSDm`, `XAUUSDm` |
| Cent | `c` | `EURUSDc`, `XAUUSDc` |
| Pro / Raw Spread | none | `EURUSD`, `XAUUSD` |
| Zero | `z` | `EURUSDz`, `XAUUSDz` |

**Rule:** Always read exact symbol names from MT5 Market Watch after login. Never guess.

### mt5-httpapi config template for Exness demo

```yaml
# infra/mt5-httpapi/config/config.yaml (gitignored)
api_token: "<openssl rand -hex 32>"

accounts:
  exness:
    demo:
      login: 12345678
      server: "Exness-MT5Trial9"   # YOUR exact server
      password: "your_trading_password"

terminals:
  - broker: exness
    account: demo
    port: 6542
    utc_offset: "0h"                # verify via GET /terminal after connect
    symbol_suffix: "m"              # if Standard account; "" if Pro
```

### Exness MT5 installer

Place broker installer at:

```
infra/mt5-httpapi/mt5installers/mt5setup-exness.exe
```

Download from Exness dashboard or MetaQuotes. Name must match `broker: exness` in config.

### Algo trading enablement

Add to `infra/mt5-httpapi/config/setup.bat`:

```bat
REM Enable algo trading via registry or MT5 config if needed
REM Verify manually in noVNC on first boot: Algo Trading button = GREEN
```

### Ghana context

For Ghana-based trading:

- Account currency may be **GHS** — PnL and margin display in dashboard must use `account.currency`
- Exotic pairs (e.g. `USDGHS` if listed on your account) may have wider spreads and lower liquidity — add stricter spread filters
- Session filter: Ghana is **GMT+0** — London open (08:00 GMT) and NY overlap (13:00–17:00 GMT) are natural liquid windows for majors and gold
- Demo symbols: `EURUSDm` + `XAUUSDm` (+ `USDGHS` or similar if visible in Market Watch)
- Live: architecture supports all Exness symbols via dynamic symbol registry (see below)

---

## Trading scope (demo → live)

### Demo phase (narrow, deliberate)

| Dimension | Demo choice | Rationale |
|-----------|-------------|-----------|
| Style | **Swing, H1 primary** | HTTP bridge adds 50–500ms; unsuitable for M1 scalping |
| Timeframe | H1 signals, M15 optional confirmation | Enough trades to validate without noise |
| Symbols | `EURUSDm`, `XAUUSDm`, + 1 Ghana-relevant pair if available | Covers forex, gold, local exotics |
| Max open positions | 2 total | Limits blast radius |
| Lot size | 0.01 fixed | Minimum on Exness Standard |
| Duration | 2–4 weeks forward test | Statistical minimum for swing |

### Live phase (scaled)

| Dimension | Live progression |
|-----------|------------------|
| Symbols | All Exness Market Watch symbols via dynamic `GET /symbols` registry |
| Style | H1 → M15 intraday after 4+ weeks profitable demo |
| Approval | Week 1: manual-approve each trade in dashboard |
| Sizing | Risk-based (% equity), still capped at 0.01 until week 2 |
| Accounts | Separate `exness/live` terminal — never share supervisor profile with demo |

### Why swing for demo (recommended)

```mermaid
flowchart LR
    subgraph demo [Demo - H1 Swing]
        PollSlow["Poll every 60s"]
        FewTrades["2-5 trades/week per symbol"]
        Tolerant["HTTP latency OK"]
    end

    subgraph liveLater [Live later - scale up]
        PollFast["Poll every 5-15s"]
        MoreTrades["Intraday if edge proven"]
        Optimize["Tune RAM, co-locate if needed"]
    end

    demo -->|"after soak gates"| liveLater
```

Scalping (M1, many trades/day) requires native Windows MT5 or sub-50ms execution path — not this Docker stack's sweet spot.

---

## Agent system design

### Agent responsibilities

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> CollectingData: bar_close_event
    CollectingData --> Signaling: data_ok
    Signaling --> RiskCheck: signal_generated
    RiskCheck --> Idle: vetoed
    RiskCheck --> AwaitingApproval: approved AND manual_mode
    RiskCheck --> Executing: approved AND auto_mode
    AwaitingApproval --> Executing: user_approves
    AwaitingApproval --> Idle: user_rejects OR timeout
    Executing --> Reconciling: order_sent
    Reconciling --> Idle: position_confirmed
    Executing --> Idle: order_failed
```

| Agent | Container | Input | Output |
|-------|-----------|-------|--------|
| **MarketData** | supervisor | `GET /symbols/{sym}/rates` | `BarClosed` events on Redis |
| **Signal** | supervisor | bars + optional `POST /rates/ta` | `TradeIntent` (side, symbol, sl, tp, confidence) |
| **Risk** | risk | intent + `GET /account` + `GET /positions` | `RiskVerdict` (approve/veto + reason) |
| **Execution** | supervisor | approved intent | `POST /orders`, `DELETE /positions/{ticket}` |
| **Supervisor** | supervisor | all events | orchestration, health, Postgres audit |
| **Reconciler** | supervisor (cron 60s) | API positions vs Postgres | alerts on drift |

### LLM usage (optional, not on critical path)

| Use LLM | Do not use LLM |
|---------|----------------|
| Trade journal summaries | Order placement |
| Strategy research notes | Risk calculations |
| Explaining veto reasons to user | Position sizing |
| Parsing news (future) | Kill switch |

### Event bus (Redis)

| Key / channel | Purpose |
|---------------|---------|
| `frx:halt` | `"true"` = no new orders |
| `frx:mode` | `demo` / `live` |
| `frx:heartbeat:{agent}` | TTL 30s, dashboard shows stale if missing |
| `frx:events:bars` | pub/sub — `{symbol, timeframe, bar}` |
| `frx:events:signals` | pub/sub — `{intent_id, ...}` |
| `frx:approve:{intent_id}` | manual-approve queue |

### Supervisor main loop (H1 swing)

```python
# Pseudocode — one iteration per bar close
async def run_cycle():
    if await redis.get("frx:halt") == "true":
        return
    for symbol in ACTIVE_SYMBOLS:
        bars = await bridge.get_rates(symbol, "H1", count=200)
        if not is_new_bar(bars[-1]):
            continue
        intent = await signal_agent.evaluate(symbol, bars)
        if intent.action == "HOLD":
            continue
        verdict = await risk_client.check(intent)
        await audit.log_decision(intent, verdict)
        if verdict.status == "VETO":
            continue
        if await requires_manual_approval():
            await queue_for_approval(intent)
            continue
        result = await execution_agent.execute(intent)
        await audit.log_order(result)
```

---

## Decision quality, learning, and self-healing

### Honest answer: you cannot know a trade is "right" before it happens

Markets are uncertain. The system does **not** guarantee winning trades. It guarantees:

1. **Every decision is traceable** (why we traded, what data, what risk checks passed)
2. **Bad behaviour is detected quickly** (loss limits, drift, loss streaks)
3. **Lessons are recorded** and fed back into **controlled** adjustments — not random self-modification on live money

"Right" means: **the process was followed**, edge was **validated on demo**, and risk was **within rules** — not that every trade profits.

### Who makes the final trade decision?

```mermaid
flowchart TB
    Signal["Signal Agent\n(rule-based intent)"] --> Risk["Risk Agent\nhard veto power"]
    Risk -->|"APPROVE"| Exec["Execution Agent"]
    Risk -->|"VETO"| Skip["No trade — logged"]
    Exec --> MT5["MT5 order"]

    subgraph never ["Never decides alone"]
        LLM["LLM / chat AI"]
    end
```

| Layer | Role | Can block a trade? |
|-------|------|--------------------|
| **Signal Agent** | Proposes BUY / SELL / HOLD from rules (S/R, EMA, etc.) | No — only proposes |
| **Risk Agent** | Position size, daily loss, spread, session, max positions | **Yes — final veto** |
| **Execution Agent** | Sends order if approved | No strategy opinion |
| **Supervisor** | Orchestrates, logs, applies cooldowns | Can halt all trading |

The **Risk Agent** is the real gatekeeper. Even a bad signal cannot become a trade if risk rules fail.

### How we build confidence before going live (proof pipeline)

```mermaid
flowchart LR
    Backtest["1. Backtest\nhistorical MT5 bars"] --> Paper["2. Demo forward test\n2-4 weeks"]
    Paper --> Gates["3. Promotion gates\nmetrics must pass"]
    Gates --> Live["4. Live pilot\nmin size, optional manual approve"]
    Live --> Scale["5. Scale\nmore symbols, auto mode"]
```

| Stage | Question answered | Pass criteria (example) |
|-------|-------------------|-------------------------|
| **Backtest** | Did this logic ever have edge on past data? | Positive expectancy, max DD under 15%, enough trades |
| **Demo forward** | Does it work in real spreads/slippage? | Demo PnL ≥ 0 over 4 weeks OR max DD &lt; 5% |
| **Reconciliation** | Are our records = Exness records? | Zero DRIFT for 7 consecutive days |
| **Live week 1** | Any surprises with real money? | Manual approve OR auto with 0.01 lot cap |

**No stage is skipped.** Demo is where the bot "proves" itself — not live.

### Per-trade audit: what we log (the "lesson" raw material)

Every trade cycle writes to Postgres:

| Record | Captured data |
|--------|---------------|
| `decisions` | Signal reason, indicator values, S/R levels, confidence score |
| `orders` | Entry price, SL, TP, retcode, magic number |
| `fills` | Exit price, profit, slippage vs expected |
| `session_tags` | Symbol, session (London/NY), spread at entry, volatility |

After close, a **trade post-mortem** row is added:

```sql
-- trade_outcomes (planned table)
CREATE TABLE trade_outcomes (
    id BIGSERIAL PRIMARY KEY,
    decision_id UUID REFERENCES decisions(id),
    outcome TEXT,           -- win | loss | breakeven
    pnl NUMERIC,
    r_multiple NUMERIC,     -- profit / initial risk
    exit_reason TEXT,       -- tp_hit | sl_hit | signal_reverse | manual
    lessons JSONB,          -- structured tags: bad_entry, wide_spread, wrong_session
    ts TIMESTAMPTZ DEFAULT now()
);
```

This is the memory the system learns from — not chat history.

### Self-healing within a session (automatic, no ML)

These run **during trading** without human intervention:

| Mechanism | Trigger | Action |
|-----------|---------|--------|
| **Daily loss halt** | Equity down 3% today | `frx:halt=true`, no new trades until next day |
| **Loss streak cooldown** | 3 consecutive losses on same symbol | Pause that symbol for 24h |
| **Spread guard** | Spread &gt; threshold (gold volatile) | Veto signal, log `lesson: wide_spread` |
| **Reconciliation drift** | API positions ≠ Postgres | Halt + alert — fix before continuing |
| **Bridge failure backoff** | MT5 API errors | Retry 1,2,5,10,30s then halt |
| **SL/TP repair** | Position open without SL | Auto-attach emergency SL from risk rules |
| **Stale data guard** | Last bar &gt; 2× timeframe old | No new signals until data fresh |

This is **healing** = stop bleeding and recover safely, not "try harder on the next trade."

### Learning across sessions (controlled adaptation)

Learning is **not** the bot rewriting its own code after every loss. That is unsafe. Instead:

```mermaid
flowchart TB
    subgraph liveSession [During session]
        Trade["Trade"] --> Log["Log outcome + tags"]
        Log --> Cooldown["Cooldowns / halts if needed"]
    end

    subgraph daily [End of day - automated job]
        Log --> Aggregate["Aggregate metrics per symbol/strategy"]
        Aggregate --> Report["Dashboard + optional LLM summary"]
        Aggregate --> TuneCheck["Check if tune is allowed"]
    end

    subgraph weekly [Weekly - offline only]
        TuneCheck --> WalkForward["Walk-forward re-optimize on historical bars"]
        WalkForward --> Candidate["Candidate params"]
        Candidate --> Paper2["Re-test on demo 1 week"]
        Paper2 --> Promote["Promote only if beats current"]
    end
```

#### Level 1 — Session tags (immediate, automatic)

After each closed trade, tag the outcome:

- `sl_too_tight` — stopped out then price reversed
- `good_rr` — hit TP at planned R multiple
- `bad_session` — traded outside London/NY window
- `chased_entry` — entered after large move

Risk Agent reads rolling counts: e.g. if `bad_session` appears in 5 of last 10 losses → tighten session filter automatically.

#### Level 2 — Rolling performance metrics (daily job)

Computed per symbol + strategy:

| Metric | Use |
|--------|-----|
| Win rate (last 20 trades) | If &lt; 35%, reduce position size 50% |
| Profit factor | If &lt; 1.0 over 30 trades, strategy → `PAUSED` |
| Avg R multiple | Tune TP/SL ratios in bounded range |
| Max drawdown (rolling 7d) | Trigger halt if exceeds limit |

Changes are **bounded** — e.g. SL distance can only move between 1.0× and 2.5× ATR, never unbounded.

#### Level 3 — Parameter adaptation (weekly, demo first)

On a schedule (Sunday night, demo account):

1. Pull last 90 days of `XAUUSDm` bars from MT5 API
2. Run walk-forward optimization on **offline** backtester (vectorbt)
3. Produce candidate params (e.g. EMA periods, S/R tolerance)
4. Forward-test candidate on demo for 1 week **alongside** current params (A/B)
5. Promote winner only if: higher profit factor **and** lower max DD

**Never** push new params directly to live without demo A/B week.

#### Level 4 — Optional LLM "journal" (human-readable, not decision-maker)

LLM reads the day's `trade_outcomes` + `lessons` and writes:

> "Gold losses clustered around 12:00–13:00 GMT (low liquidity lunch). Consider tightening session filter."

Human reviews summary → approves config change in dashboard. LLM does **not** auto-trade based on its own summary.

### How the bot "masters" XAUUSD specifically (your chart)

Your manual S/R levels become **configurable zones**, not hardcoded forever:

```yaml
# config/strategies/xauusd_sr.yaml
levels:
  resistance: [4202, 4180, 4114]
  pivot: 4055
  support: [4021, 3985]
tolerance_atr_mult: 0.5    # how close to level counts as "at zone"
min_bounce_candles: 2      # confirmation before entry

adaptation:
  enabled: true
  review_interval: weekly
  method: rolling_cluster    # re-derive levels from last 30d swing highs/lows
  max_level_shift_pct: 2     # levels cannot jump more than 2% per week
```

Weekly job can **suggest** updated levels from price action; auto-apply only within `max_level_shift_pct`, else flag for your review in dashboard.

### Promotion gates: when is the bot "good enough" for live auto?

All must be true:

- [ ] ≥ 30 demo trades completed
- [ ] Profit factor ≥ 1.2 on demo
- [ ] Max drawdown ≤ 8% on demo
- [ ] 7 days zero reconciliation DRIFT
- [ ] Loss streak cooldown tested (simulated)
- [ ] Kill switch tested from dashboard
- [ ] You reviewed weekly LLM journal (if enabled) and agree with adaptations

### What we explicitly do NOT do (v1)

| Anti-pattern | Why |
|--------------|-----|
| Reinforcement learning on live account | Overfits noise, blows account |
| LLM picks BUY/SELL directly | Non-deterministic, un-auditable |
| Auto-increase lot size after wins | Martingale risk |
| Disable risk agent "because signal is confident" | Single point of failure |
| Change strategy mid-session after one loss | Emotional logic, not systematic |

### Summary one-liner

**Confidence comes from proof (backtest → demo → gates), not from hope. Improvement comes from logged outcomes → bounded parameter updates → demo re-validation — not from the bot freestyling after a bad trade.**

---

## QA synthesis and gap closure

Independent reviews: [ARCHITECTURE_QA_01.md](ARCHITECTURE_QA_01.md) (architecture / Trading OS vision) and [ARCHITECTURE_QA_02.md](ARCHITECTURE_QA_02.md) (operational / production hardening).

### What both QAs agree on

| Theme | QA_01 | QA_02 | PLAN before QA |
|-------|-------|-------|----------------|
| Market regime before signals | Strategy selector by TREND/RANGE/VOL | Regime Agent with execution rules | Missing |
| Portfolio / correlation risk | Portfolio Manager | Portfolio Engine, USD/gold exposure caps | Missing |
| Split risk responsibilities | 9 sub-modules | Drawdown, news, weekend, correlation | Single monolithic risk block |
| Strategy plugins | Strategy Engine | Strategy version tracking | "Pluggable" only in prose |
| Position lifecycle after entry | Position Manager | — | Execution-only |
| Feature computation once | Feature Store in Redis | — | Each strategy fetches raw bars |
| Backtest isolation | Dedicated `analytics/` service | Walk-forward validation | Mentioned, not structured |
| Versioning / reproducibility | Git + docker tag on every trade | strategy_version + param JSONB | Partial |
| Observability | Prometheus + Grafana + OTel | Prometheus + Grafana dashboards | Logs only |
| No LLM order placement | Research agents only | — | Already locked |
| Event-driven | Redis pub/sub bar events | Event store table | Pub/sub planned, no event table |
| MT5 reliability | Circuit breakers | **MT5 Watchdog** dedicated service | Backoff only |
| News filter | News Filter module | Manual JSON → API later | "Future" |
| Dashboard security | Backend API layer | **Auth mandatory at MVP** | Deferred |
| Dynamic sizing | — | Never hardcode volume=100 | Example still used `100` |

### Revised target architecture (post-QA)

```mermaid
flowchart TB
    subgraph data [Data layer]
        MD["MarketData service"]
        FS["Feature Store Redis"]
        SR["Symbol Registry"]
    end

    subgraph intel [Intelligence layer]
        Regime["Regime Agent"]
        SE["Strategy Engine"]
        SE --> S1["SR Bounce"]
        SE --> S2["EMA Trend"]
        SE --> S3["Shadow strategies"]
    end

    subgraph control [Control layer]
        PE["Portfolio Engine"]
        RE["Risk Engine modules"]
        PM["Position Manager"]
    end

    subgraph exec [Execution layer]
        EX["Execution service"]
        WD["MT5 Watchdog"]
        Bridge["mt5-httpapi"]
    end

    subgraph persist [Persistence]
        ES["Event Store Postgres"]
        API["Backend API"]
        Dash["Dashboard auth"]
    end

    MD --> FS
    FS --> Regime
    Regime --> SE
    SE --> PE
    PE --> RE
    RE --> EX
    EX --> Bridge
    WD --> Bridge
    PM --> EX
    PM --> Bridge
    EX --> ES
    API --> ES
    Dash --> API
    SR --> MD
```

**Execution submits orders only.** Position Manager owns post-entry logic (trailing stop, breakeven, partial close, weekend exit).

### Gap closure matrix

| # | Recommendation | Source | PLAN status | Phase |
|---|----------------|--------|-------------|-------|
| 1 | MT5 Watchdog | QA_02 | **Add** — dedicated container | P0 |
| 2 | Dynamic volume from `symbol_info` | QA_02 | **Add** — remove hardcoded lots | P0 |
| 3 | Strategy version + param snapshot | QA_02 | **Add** — columns on decisions/orders | P0 |
| 4 | System version on every trade | QA_01 | **Add** — git SHA + image tag | P0 |
| 5 | Order lifecycle state machine | QA_01 | **Expand** — explicit DB states | P0 |
| 6 | Circuit breaker (formal) | Both | **Expand** — watchdog trips halt | P0 |
| 7 | Dashboard basic auth | QA_02 | **Add** — MVP mandatory | P0 |
| 8 | Account max drawdown 10% | QA_02 | **Add** — alongside daily 3% | P0 |
| 9 | Risk engine split (modules) | QA_01 | **Add** — one service, many modules | P0 |
| 10 | Event store table | QA_02 | **Add** — append-only events | P0 |
| 11 | Strategy Engine (plugin registry) | QA_01 | **Add** | P1 |
| 12 | Position Manager | QA_01 | **Add** | P1 |
| 13 | Regime Agent | Both | **Add** | P1 |
| 14 | News filter (manual JSON) | Both | **Add** | P1 |
| 15 | Portfolio / correlation guard | Both | **Add** — USD + gold exposure | P1 |
| 16 | Feature Store (Redis) | QA_01 | **Add** — compute indicators once | P1 |
| 17 | Weekend close (optional) | QA_02 | **Add** — Fri 21:00 GMT for gold | P1 |
| 18 | Redis AOF persistence | QA_02 | **Add** — halt/cooldowns survive restart | P1 |
| 19 | Shadow mode strategies | QA_01 | **Add** — log signals, no execution | P1 |
| 20 | Dedicated backtest service | QA_01 | **Add** — `analytics/backtester` | P2 |
| 21 | Walk-forward optimizer | Both | **Add** — weekly job | P2 |
| 22 | Prometheus + Grafana | Both | **Add** | P2 |
| 23 | Docker secrets | Both | **Add** — live profile | P2 |
| 24 | Backend API (dashboard ↔ DB) | QA_01 | **Add** — no direct MT5 from UI | P2 |
| 25 | Config hot-reload service | QA_01 | Defer | P3 |
| 26 | CQRS / full event sourcing | QA_01 | Defer — event table sufficient for v1 | P3 |
| 27 | Replay engine | QA_01 | Defer | P3 |
| 28 | Strategy marketplace / voting | QA_01 | Defer — long-term Trading OS | P3 |

### Phase definitions (updated)

| Phase | Name | QA items | Gate to proceed |
|-------|------|----------|-----------------|
| **P0** | Build foundation | Watchdog, dynamic volume, versioning, event store, split risk modules, dashboard auth, drawdown guard, circuit breaker | Smoke test passes |
| **P1** | Trading intelligence | Strategy Engine, Regime, Position Manager, Feature Store, Portfolio, News JSON, shadow mode, weekend rule | 1 strategy profitable on demo 2 weeks |
| **P2** | Production hardening | Backtest service, walk-forward, Prometheus/Grafana, Docker secrets, Backend API, backup retention | Demo soak gates pass |
| **P3** | Trading OS (future) | Hot config, CQRS, replay, strategy voting | Post-live stable ops |

### What we intentionally defer (and why)

| Item | Reason |
|------|--------|
| Full CQRS + event sourcing | Event store table gives 80% of audit/replay value with less complexity |
| Config hot-reload service | YAML + compose profiles enough for v1; reload adds race conditions |
| Strategy marketplace | Need one working strategy before many |
| LLM research agents | Optional after core loop stable |
| ForexFactory API | Manual `news.json` covers NFP/CPI/FOMC for gold demo |

### Long-term vision (QA_01)

Evolve from **single bot** → **Trading OS**: independent Docker services per concern, strategy A/B, portfolio-level risk, analytics pipeline. P0–P2 builds the skeleton; P3 fills institutional patterns.

### Architect decisions — locked (2026-07-09)

| Decision | Locked choice |
|----------|---------------|
| Build authorization | P0 hard gate before first order; P1 during demo soak |
| Execution path | MT5 Docker (`mt5-httpapi`); web terminal monitor-only |
| First live strategy symbol | `XAUUSDm` only until soak passes |
| Bot timeframe (demo) | **M5** bar closes; user may watch M1 on web |
| Primary strategy | SR bounce in RANGING; EMA in TRENDING |
| Shadow mode | ON from day one of demo soak (EMA shadows SR or vice versa) |
| Weekend close | **ON** for `XAUUSDm`, **OFF** for `EURUSDm` (configurable) |
| News filter v1 | Manual `config/news.json` only |
| Portfolio correlation v1 | Simple rule: max 1 USD-direction correlated position |
| Regime v1 | ATR + ADX thresholds (no ML classifier) |
| Observability | Streamlit + logs for demo; Prometheus/Grafana before live (P2) |
| LLM | Journal summaries only, after month 1 of demo |
| Plan score today | ~8.5/10 (plan); system 0/10 until Phase 0 smoke passes |

---

## MT5 REST API contract (bridge layer)

Base URL (inside Docker network):

```
http://mt5-httpapi:8888/exness/demo
```

From host (debugging):

```
http://127.0.0.1:8888/exness/demo
```

All requests require header when `api_token` is set:

```
Authorization: Bearer <token>
```

### Endpoints used by frxagents

| Operation | Method | Path | Notes |
|-----------|--------|------|-------|
| Health | GET | `/ping` | `{ "status": "ok" }` |
| Account | GET | `/account` | balance, equity, margin, leverage |
| Terminal info | GET | `/terminal` | `trade_allowed`, `maxbars`, utc offset |
| List symbols | GET | `/symbols` | filter client-side or `?group=*USD*` |
| Symbol spec | GET | `/symbols/{sym}` | `volume_min`, `spread`, `digits` |
| Latest tick | GET | `/symbols/{sym}/tick` | bid/ask |
| OHLCV bars | GET | `/symbols/{sym}/rates?timeframe=H1&count=200` | primary data feed |
| TA enrichment | POST | `/symbols/{sym}/rates/ta` | optional; wickworks indicators |
| Open positions | GET | `/positions` | filter by `magic` client-side |
| Place order | POST | `/orders` | see payload below |
| Close position | DELETE | `/positions/{ticket}` | partial close via `volume` |
| Modify SL/TP | PUT | `/positions/{ticket}` | `{ "sl": 1.08, "tp": 1.10 }` |
| Deal history | GET | `/history/deals?from=&to=` | reconciliation |

### Market order payload

```json
{
  "symbol": "EURUSDm",
  "type": "BUY",
  "volume": 100,
  "sl": 1.08000,
  "tp": 1.09000,
  "deviation": 20,
  "magic": 20260709,
  "comment": "frxagents:v1",
  "type_filling": "IOC",
  "type_time": "GTC"
}
```

**Volume rule (QA_02):** Never hardcode `100 = 0.01 lot`. Always compute from live symbol spec:

```python
def lots_to_mt5_volume(lots: float, symbol_info) -> float:
    # volume_min, volume_step, volume_max from GET /symbols/{sym}
    steps = round(lots / symbol_info.volume_step)
    return max(symbol_info.volume_min, min(steps * symbol_info.volume_step, symbol_info.volume_max))
```

Verify on smoke test per symbol (`XAUUSDm` vs `EURUSDm` may differ).

**Success retcode:** `10009` = executed. All others = failure — log `retcode` + `comment`.

### UTC timezone handling

MT5 returns broker wall-clock timestamps. Set `utc_offset` in terminal config. API normalizes to real UTC when configured. **Verify after first connect** by comparing tick time to world clock.

### Concurrency constraint

mt5-httpapi holds a **process-wide mutex** on MT5 SDK calls. Do not fire parallel order requests from multiple agents. Supervisor serializes execution through a single queue.

---

## Data model and audit trail

### Postgres schema (P0 — foundation)

```sql
-- append-only event store (QA_02)
CREATE TABLE events (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    event_type TEXT NOT NULL,  -- BarClosed | SignalGenerated | RiskApproved | OrderSubmitted | ...
    aggregate_id UUID,
    payload JSONB NOT NULL,
    strategy_name TEXT,
    strategy_version TEXT,
    config_version TEXT,
    git_commit TEXT,
    image_tag TEXT
);

-- symbol metadata cache (QA_01 Symbol Registry)
CREATE TABLE symbols (
    name TEXT PRIMARY KEY,
    digits INT, point NUMERIC, volume_min NUMERIC, volume_step NUMERIC,
    volume_max NUMERIC, trade_contract_size NUMERIC,
    spread INT, trade_stops_level INT,
    updated_at TIMESTAMPTZ DEFAULT now(),
    raw JSONB
);
```

### Postgres schema (MVP tables — extended per QA)

```sql
-- accounts snapshot (polled every 60s)
CREATE TABLE account_snapshots (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    mode TEXT NOT NULL,  -- demo | live
    login BIGINT,
    balance NUMERIC, equity NUMERIC, margin NUMERIC,
    raw JSONB
);

-- every signal + risk decision
CREATE TABLE decisions (
    id UUID PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    symbol TEXT, timeframe TEXT,
    strategy_name TEXT, strategy_version TEXT,
    regime TEXT,                    -- TRENDING | RANGING | VOLATILE | NEWS | DEAD
    signal_action TEXT,
    signal_meta JSONB,
    parameters JSONB NOT NULL,      -- param snapshot at decision time (QA_02)
    risk_status TEXT,
    risk_reason TEXT,
    config_version TEXT,
    git_commit TEXT,
    mode TEXT
);

-- orders we attempted
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    decision_id UUID REFERENCES decisions(id),
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    symbol TEXT, side TEXT, volume NUMERIC,
    sl NUMERIC, tp NUMERIC,
    mt5_ticket BIGINT,
    retcode INT,
    lifecycle_state TEXT DEFAULT 'NEW',  -- NEW|VALIDATED|APPROVED|SUBMITTED|ACK|FILLED|OPEN|CLOSED|RECONCILED
    raw JSONB
);

-- reconciled fills
CREATE TABLE fills (
    id BIGSERIAL PRIMARY KEY,
    order_id UUID REFERENCES orders(id),
    ts TIMESTAMPTZ,
    deal_ticket BIGINT,
    price NUMERIC, profit NUMERIC,
    raw JSONB
);

-- daily reconciliation
CREATE TABLE reconciliations (
    id BIGSERIAL PRIMARY KEY,
    ts DATE NOT NULL,
    api_pnl NUMERIC,
    db_pnl NUMERIC,
    delta NUMERIC,
    status TEXT  -- OK | DRIFT
);
```

### Symbol registry (live — all markets)

On startup and every 24h:

1. `GET /symbols` → store in `symbols` table
2. Filter by enabled groups in config (`forex`, `metals`, `indices`, `crypto`)
3. Signal agents only trade symbols in `ACTIVE_SYMBOLS` env; registry is superset for discovery

---

## Order execution and idempotency

### Execution flow

```mermaid
sequenceDiagram
    participant S as SignalAgent
    participant R as RiskEngine
    participant E as ExecutionAgent
    participant B as MT5Bridge
    participant P as Postgres

    S->>R: TradeIntent(id=uuid)
    R->>B: GET /account, GET /positions
    R-->>S: APPROVE
    S->>P: log decision
    E->>B: POST /orders
    B-->>E: retcode, deal, order ticket
    E->>P: log order
    E->>B: GET /positions (verify)
    E->>P: log fill
```

### Idempotency rules

1. Every intent gets a UUID **before** risk check
2. Before `POST /orders`, check Postgres: if `orders.decision_id` exists with `retcode=10009`, skip
3. Use deterministic `magic` number per strategy (e.g. `20260709`) to filter positions
4. Use `comment` prefix `frxagents:` for MT5 filtering
5. On ambiguous failure (timeout, no response): **do not retry blindly** — query `GET /positions` and `GET /history/deals` first

### Partial fill / rejection handling

| retcode | Action |
|---------|--------|
| 10009 | Log success, reconcile position |
| 10018 (market closed) | Log, skip, no retry |
| 10016 (invalid stops) | Widen SL/TP per `trade_stops_level`, retry once |
| 10019 (no money) | Halt trading, alert user |
| 10027 (autotrading disabled) | Halt, alert — fix in noVNC |
| timeout | Reconcile before any retry |

---

## Risk engine specification

All rules are **deterministic Python** — no LLM. Implemented as **one `risk` service** with **independent testable modules** (QA_01):

```text
risk/
├── exposure.py      # max positions, per-symbol caps
├── money.py         # % equity risk, dynamic lot sizing
├── margin.py        # free margin check before order
├── session.py       # trading hours (GMT)
├── spread.py        # per-symbol spread limits
├── correlation.py   # USD/gold/FX exposure (P1)
├── drawdown.py      # daily 3% + account 10% max (QA_02)
├── news.py          # blackout windows from news.json (P1)
├── weekend.py       # optional Fri close for gold (P1)
└── kill_switch.py   # frx:halt + manual review flag
```

### Hard limits (demo defaults)

| Rule | Value | Module |
|------|-------|--------|
| Risk per trade | 1% of equity | money |
| Max daily loss | 3% of day-start equity → halt | drawdown |
| Max account drawdown | 10% from peak equity → halt + manual review | drawdown |
| Max open positions | 2 total, 1 per symbol | exposure |
| Max USD-correlated exposure | 1 position in USD-correlated set (P1) | correlation |
| Max spread (EURUSDm) | 30 points | spread |
| Max spread (XAUUSDm) | 50 points | spread |
| Trading hours | 07:00–20:00 GMT | session |
| Min RR | 1.5:1 | money |
| News blackout | ±30m before / 15m after high impact (P1) | news |
| Weekend close | Optional Fri 21:00 GMT for XAUUSDm (P1) | weekend |

### Risk check pseudocode

```python
def check(intent, account, positions, symbol_info):
    if halted(): return VETO("halted")
    if daily_loss_exceeded(account): return VETO("daily_loss")
    if len(positions) >= MAX_POSITIONS: return VETO("max_positions")
    if symbol_already_open(positions, intent.symbol): return VETO("duplicate_symbol")
    if symbol_info.spread > spread_limit(intent.symbol): return VETO("spread")
    if not in_trading_hours(): return VETO("session")
    lots = calc_position_size(account.equity, intent.sl_distance, symbol_info)
    if lots < symbol_info.volume_min: return VETO("size_too_small")
    return APPROVE(lots=lots)
```

### Live additions

- Manual-approve mode (week 1)
- Separate `MAX_DAILY_LOSS` env (lower than demo)
- `TRADING_MODE=live` requires compose profile `live` explicitly enabled

---

## Monitoring and operations

### Your screen layout

| Panel | URL | Purpose |
|-------|-----|---------|
| **Exness web terminal** | Your Personal Area → Trade | **Primary** — charts (XAU/USD M1), positions, balance (same UI as your screenshot) |
| Agent dashboard | `http://127.0.0.1:8501` | Agents, signals, kill switch, audit log |
| MT5 noVNC | `http://127.0.0.1:8006` | Setup/troubleshooting only — algo button, reconnect |
| API health | `http://127.0.0.1:8888/exness/demo/ping` | Quick check |

Bot orders on the MT5 account appear in the Exness web **Open** tab within seconds — no need to watch noVNC daily.

Optional: RDP `127.0.0.1:3389` for native Windows feel when debugging MT5.

### Dashboard MVP panels

1. **Status strip** — API ping, last bar age, `frx:halt`, demo/live badge
2. **Account** — balance, equity, margin, daily PnL
3. **Positions** — from API, filtered by `magic`
4. **Agent cards** — heartbeat per agent (green/yellow/red)
5. **Decision log** — last 50 from Postgres
6. **Approve queue** — pending intents (live week 1)
7. **PANIC** — set `frx:halt=true` + optional close-all

### Daily ops checklist

- [ ] `docker compose ps` — all healthy
- [ ] noVNC — MT5 connected, algo green
- [ ] Dashboard — heartbeats fresh
- [ ] Reconciliation job — `DRIFT` = investigate before trading
- [ ] `docker compose logs supervisor --tail 50` — no repeated errors

### Logs

| Source | Where |
|--------|-------|
| Agent structlog | `docker compose logs -f supervisor` |
| MT5 API | `docker compose logs -f mt5-httpapi` |
| Audit trail | Postgres `decisions`, `orders` |
| Windows VM | noVNC or `docker compose logs mt5-httpapi` |

---

## Docker Compose and volumes

### Proposed repo layout

```
frxagents/
├── docker-compose.yml
├── docker-compose.demo.yml
├── docker-compose.live.yml
├── docs/                          # PLAN.md + QA reviews
├── core/                          # eventbus, scheduler, config, logging
├── bridge/mt5/                    # MT5Bridge adapter
├── services/
│   ├── watchdog/                  # P0
│   ├── marketdata/
│   ├── featurestore/              # P1
│   ├── regime/                    # P1
│   ├── supervisor/
│   ├── execution/
│   ├── position/                  # P1
│   ├── portfolio/                 # P1
│   ├── reconciliation/
│   ├── risk/                      # modular sub-packages
│   ├── backend-api/               # P2
│   └── dashboard/
├── strategies/                    # P1 plugin registry
├── analytics/                     # P2 backtester, walkforward
├── infra/mt5-httpapi/
├── config/
│   ├── demo.env.example
│   ├── news.json.example
│   └── strategies/
├── scripts/smoke_mt5.py
└── data/
```

### Named volumes

| Volume | Contents | Backup |
|--------|----------|--------|
| `mt5_storage` | Windows VM disk, MT5 portable installs | Weekly tarball before upgrades |
| `postgres_data` | Audit DB | `pg_dump` daily |
| `redis_data` | Halt flag, cooldowns, feature cache (AOF enabled) | Survives container restart |

### Network

Single bridge network `frx_net`. Only these ports bound to `127.0.0.1`:

- 8888, 8006, 8501

Internal DNS: `mt5-httpapi`, `watchdog`, `supervisor`, `risk`, `postgres`, `redis`.

### Environment variables (demo.env.example)

```bash
TRADING_MODE=demo
MT5_API_URL=http://mt5-httpapi:8888/exness/demo
MT5_API_TOKEN=change-me
ACTIVE_SYMBOLS=XAUUSDm,EURUSDm
PRIMARY_TIMEFRAME=M5
WEB_MONITOR_URL=https://my.exness.com
POLL_INTERVAL_SEC=60
MAGIC_NUMBER=20260709
MAX_DAILY_LOSS_PCT=3
MAX_POSITIONS=2
MANUAL_APPROVE=false
REDIS_URL=redis://redis:6379/0
DATABASE_URL=postgresql://frx:frx@postgres:5432/frxagents
```

---

## Failure modes and recovery

| Failure | Symptom | Recovery |
|---------|---------|----------|
| Windows VM OOM | API timeouts, blank noVNC | Bump mt5 container RAM to 4GB; restart container |
| MT5 disconnected | `trade_allowed: false` | noVNC → reconnect; check Exness server status |
| Algo trading off | retcode 10027 | noVNC → enable algo button |
| API token mismatch | 401 on all calls | Sync token in config.yaml and demo.env |
| Redis down | Supervisor pauses | `docker compose restart redis supervisor` |
| Postgres drift | Reconciliation DRIFT | Halt trading, compare API deals vs DB |
| VM disk corrupt | Boot loop | Restore `mt5_storage` backup or `down -v` + re-bootstrap |
| Scheduled VM reboot | 30s API blip | mt5-httpapi `reboot_interval: 30` — supervisor retries with backoff |

### Supervisor recovery policy

```python
# On bridge error
BACKOFF = [1, 2, 5, 10, 30]  # seconds
MAX_CONSECUTIVE_FAILURES = 5  # then set frx:halt=true and alert
```

---

## Security model

| Asset | Protection |
|-------|------------|
| MT5 API | Bearer token, bind 127.0.0.1 only |
| Exness credentials | `config.yaml` gitignored, file mode 600 |
| Postgres | Internal network only, strong password |
| Dashboard | **Basic auth at MVP** (QA_02); bind 127.0.0.1; FastAPI backend reads DB not MT5 (P2) |
| Live profile | Separate compose file, not enabled by default |

**Never:** expose port 8888 to LAN/internet without TLS + auth reverse proxy.

---

## Latency and performance expectations

| Operation | Expected latency | Acceptable for |
|-----------|------------------|----------------|
| GET /tick | 50–200ms | Swing H1 |
| GET /rates (200 bars) | 100–500ms | Bar-close polling |
| POST /orders | 100–800ms | Swing, not scalping |
| VM on swap | +variable | Demo only at 512M |

**Polling interval for H1 swing:** 60 seconds (check for new bar).  
**Not recommended:** M1 scalping through this stack.

---

## Phased rollout

### Phase 0 — Infra validation (no custom code)

- [ ] Verify KVM + Docker Engine
- [ ] Clone mt5-httpapi submodule, configure Exness demo
- [ ] `docker compose up` — Windows boots, MT5 logs in
- [ ] curl smoke: ping, account, tick, micro order

### Phase 1 — P0 foundation (week 1)

- [ ] docker-compose.yml: mt5-httpapi, redis (AOF), postgres, **watchdog**, supervisor stub
- [ ] `bridge/mt5` adapter + `smoke_mt5.py` with **dynamic volume**
- [ ] Postgres: `events`, `symbols`, extended `decisions`/`orders` schema
- [ ] Risk modules: exposure, money, margin, session, spread, drawdown, kill_switch
- [ ] Order lifecycle state machine in DB
- [ ] Circuit breaker + watchdog → `frx:halt`
- [ ] Dashboard with **basic auth**

### Phase 2 — P1 trading intelligence (weeks 2–3)

- [ ] Strategy Engine plugin registry; ship `support_resistance` + `ema`
- [ ] Regime Agent (ATR + ADX from Feature Store or wickworks)
- [ ] Position Manager (trailing stop, breakeven, partial close)
- [ ] Feature Store in Redis
- [ ] Portfolio Engine (USD/gold exposure caps)
- [ ] News filter from `config/news.json`
- [ ] Weekend close rule for XAUUSDm (configurable)
- [ ] Shadow mode for experimental strategies
- [ ] Execution + reconciliation loop end-to-end

### Phase 3 — Demo soak (weeks 4–7)

- [ ] XAUUSDm + EURUSDm forward test
- [ ] Daily reconciliation + weekly param review
- [ ] Promotion metrics tracked in dashboard

### Phase 4 — P2 production hardening (before live)

- [ ] `analytics/backtester` + walk-forward job
- [ ] Prometheus + Grafana (trading + infra + risk dashboards)
- [ ] Docker secrets for live credentials
- [ ] Backend API — dashboard never calls MT5 directly
- [ ] Backup: pg_dump daily (30d), weekly off-host tarball of volumes

### Phase 5 — Live gate (after soak)

- [ ] `docker-compose.live.yml` + separate Exness live account
- [ ] Manual-approve mode week 1
- [ ] Min lot, 1 symbol
- [ ] Expand to full symbol registry

---

## Open decisions before build

| # | Decision | Recommendation | Your call |
|---|----------|----------------|-----------|
| 1 | Exness account type | **Demo Standard** confirmed (`m` suffix on MT5) | **Confirmed** |
| 2 | Web vs MT5 for execution | Web = monitor only; MT5 Docker = execute | **Locked** |
| 3 | Primary symbol | `XAUUSDm` (matches your active chart) | **Confirmed** |
| 4 | Bot timeframe vs chart timeframe | You watch M1 on web; bots run M5/H1 bar closes | M5 recommended |
| 5 | First signal strategy | S/R bounce (your drawn levels) or EMA 20/50 | Confirm or choose |
| 6 | mt5-httpapi as submodule | Submodule + config overlay | Submodule |
| 7 | mt5 container RAM | 2GB for demo comfort | 2GB recommended |
| 8 | MT5 credentials | Copy login/server/password from Personal Area expanded card | Do in Phase 0 |

---

## Implementation todos

### P0 — before first demo trade
- [ ] Verify `/dev/kvm` and Docker Engine; 8GB+ RAM, 25GB disk
- [ ] Add mt5-httpapi submodule; configure Exness demo
- [ ] `docker-compose.yml` + watchdog service
- [ ] `bridge/mt5` adapter + smoke test with dynamic volume
- [ ] Event store + extended schema + order state machine
- [ ] Modular risk service (drawdown daily + account)
- [ ] Circuit breaker wired to watchdog metrics
- [ ] Dashboard MVP with basic auth

### P1 — before demo soak
- [ ] Strategy Engine + SR bounce + EMA strategies
- [ ] Regime Agent + Feature Store
- [ ] Position Manager + Portfolio Engine
- [ ] News JSON filter + weekend rule
- [ ] Shadow mode + full execution loop

### P2 — before live
- [ ] analytics/backtester + walk-forward
- [ ] Prometheus + Grafana
- [ ] Backend API layer + Docker secrets
- [ ] 2–4 week demo soak with reconciliation
- [ ] `docker-compose.live.yml` gated profile

---

## References

- [mt5-httpapi](https://github.com/psyb0t/mt5-httpapi) — Windows VM + REST bridge
- [dockur/windows](https://github.com/dockur/windows) — Windows in Docker via KVM
- [MetaTrader5 Python docs](https://www.mql5.com/en/docs/python_metatrader5)
- [Exness account suffixes](https://get.exness.help/hc/en-us/articles/360014560220-Account-type-suffixes)
- [Exness server/login details](https://get.exness.help/hc/en-us/articles/360012578619-Trading-account-login-and-server-details)
