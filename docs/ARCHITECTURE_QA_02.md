# frxagents Architecture QA Recommendations

**Review Date:** 2026-07-09  
**Reviewer Assessment:** Pre-Build Deep QA Review  
**Target Document:** PLAN.md

---

# Executive Summary

The current architecture is strong and demonstrates many characteristics of a production-grade trading platform:

- Risk-gated execution
- Audit trail design
- Reconciliation strategy
- Demo-first promotion process
- Separation of signal and execution logic
- Avoidance of LLM-driven trading decisions

However, several critical additions are recommended before development begins.

---

# Priority Classification

## Critical (Must Implement Before Build)

1. MT5 Watchdog Service
2. Market Regime Detection Agent
3. Economic News Filter
4. Equity Drawdown Protection
5. Strategy Version Tracking
6. Parameter Snapshot Logging
7. Correlation Risk Controls
8. Weekend Risk Protection
9. Dashboard Authentication
10. Dynamic Volume Calculation

## Strongly Recommended

1. Portfolio Engine
2. Prometheus Monitoring
3. Grafana Dashboards
4. Event Store
5. Walk-Forward Validation
6. Redis Persistence
7. Docker Secrets

---

# 1. MT5 Watchdog Service

## Problem

The MT5 stack is currently a single point of failure.

Failure scenarios:

- MT5 freeze
- Windows VM lockup
- MT5 disconnection
- API process crash

Current architecture may continue running while not executing trades.

## Recommendation

Add:

```text
Supervisor
    |
Watchdog
    |
mt5-httpapi
```

## Responsibilities

- Ping MT5 every 30 seconds
- Verify account connectivity
- Verify tick freshness
- Detect stale data
- Restart MT5 container if unhealthy
- Raise dashboard alerts

## Monitoring Metrics

```yaml
tick_age:
max_api_failures:
last_successful_order:
mt5_connection_status:
```

---

# 2. Market Regime Detection Agent

## Problem

Strategies behave differently under different market conditions.

Examples:

- EMA strategies perform better in trends
- Support/Resistance strategies perform better in ranges

Current design lacks market state awareness.

## Recommendation

Add a dedicated Regime Agent.

```text
Market Data
      |
Regime Agent
      |
Signal Agent
```

## Supported Regimes

```yaml
TRENDING
RANGING
VOLATILE
NEWS
DEAD
```

## Execution Rules

```yaml
TRENDING:
  use: EMA

RANGING:
  use: SR_BOUNCE

VOLATILE:
  reduce_risk: true

NEWS:
  trade: false

DEAD:
  trade: false
```

---

# 3. Economic News Filter

## Problem

High-impact events can invalidate technical signals.

Examples:

- NFP
- CPI
- FOMC
- Central Bank announcements

Especially critical for:

- XAUUSD
- EURUSD
- GBPUSD

## Recommendation

Create:

```text
News Service
```

## First Version

Manual JSON schedule.

Example:

```json
{
  "event":"NFP",
  "time":"2026-08-07T12:30:00Z",
  "impact":"high"
}
```

## Future Version

Use:

- ForexFactory feed
- TradingEconomics API

## Risk Rules

```yaml
high_impact:
  block_before: 30m
  block_after: 15m
```

---

# 4. Equity Drawdown Protection

## Problem

Current controls focus on:

- Daily losses
- Loss streaks

Missing:

- Total account drawdown protection

## Recommendation

Add account-level guards.

```yaml
max_account_drawdown_pct: 10
```

## Action

```yaml
if breached:
  halt_trading: true
  manual_review_required: true
```

---

# 5. Strategy Version Tracking

## Problem

Future strategy updates cannot be compared accurately.

Example:

```text
EMA_v1
EMA_v2
EMA_v3
```

Without version tracking, performance comparisons become impossible.

## Recommendation

Add fields:

```sql
strategy_name
strategy_version
```

To:

```sql
decisions
orders
fills
trade_outcomes
```

---

# 6. Parameter Snapshot Logging

## Problem

Historical trades lose context if parameters change later.

## Recommendation

Store active strategy configuration at trade execution time.

Example:

```json
{
  "ema_fast":20,
  "ema_slow":50,
  "risk_pct":1,
  "rr":2.0
}
```

## Storage

```sql
parameters JSONB
```

---

# 7. Correlation Risk Controls

## Problem

Multiple positions can accidentally create concentrated exposure.

Example:

```text
EURUSD BUY
GBPUSD BUY
XAUUSD BUY
```

All may represent significant USD weakness exposure.

## Recommendation

Introduce correlation analysis.

## Checks

```yaml
max_usd_exposure:
max_gold_exposure:
max_fx_exposure:
max_crypto_exposure:
```

## New Component

```text
Portfolio Engine
```

Responsibilities:

- Exposure calculation
- Correlation monitoring
- Capital allocation

---

# 8. Weekend Risk Protection

## Problem

Markets may gap after weekends.

Common impact:

- Gold
- Indices
- Forex

## Recommendation

Add optional weekend protection.

```yaml
close_before_weekend: true
```

Example:

```yaml
close_time: Friday 21:00 GMT
```

---

# 9. Dashboard Authentication

## Problem

Authentication is currently planned for later.

This creates unnecessary risk.

## Recommendation

Mandatory from MVP.

Options:

### Option A

Basic Authentication

### Option B

OAuth

### Option C

Reverse Proxy Authentication

Example:

```text
NGINX
 └── Dashboard
```

---

# 10. Dynamic Volume Calculation

## Problem

The current assumption:

```text
100 = 0.01 lot
```

may differ by broker or symbol.

This introduces account risk.

## Recommendation

Always calculate size dynamically.

Retrieve:

```text
volume_min
volume_step
contract_size
```

from MT5.

## Implementation Rule

Never hard-code lot-to-volume mappings.

---

# Event Store Enhancement

## Recommendation

Add event sourcing capability.

### New Table

```sql
events
```

### Event Types

```text
BarClosed
SignalGenerated
RiskApproved
RiskRejected
OrderPlaced
OrderFilled
OrderClosed
PositionSynced
```

## Benefits

- Full replay
- Better debugging
- Historical analysis

---

# Redis Persistence

## Current Assessment

Redis persistence marked as low priority.

## Recommendation

Increase to medium priority.

Data worth retaining:

```text
halt flag
cooldowns
approval queues
agent state
```

Enable:

```yaml
appendonly: yes
```

---

# Monitoring Enhancements

## Prometheus

Recommended metrics:

```text
api_latency
order_latency
signal_count
trade_count
rejected_trades
heartbeat_status
tick_age
```

## Grafana Dashboards

### Trading Dashboard

```text
Win Rate
Profit Factor
Drawdown
Expectancy
Net Profit
```

### Infrastructure Dashboard

```text
CPU
Memory
Disk
Container Health
MT5 Availability
```

### Risk Dashboard

```text
Exposure
Daily Loss
Open Risk
Correlation
```

---

# Backtesting Improvements

## Current Process

```text
Backtest
 →
Demo
 →
Live
```

## Improvement

Add walk-forward validation.

Example:

```text
Train:
Jan-Jun

Validate:
Jul

Repeat
```

Benefits:

- Reduces overfitting
- More realistic performance expectations

---

# Security Improvements

## Docker Secrets

Replace:

```yaml
config.yaml passwords
```

With:

```text
Docker Secrets
```

For:

- MT5 password
- API tokens
- Database credentials

---

# Backup Improvements

## Current

```text
Daily pg_dump
```

## Add

### Database

```text
Retention: 30 days
```

### Storage

```text
Weekly off-host backup
```

Including:

- Postgres data
- MT5 volumes
- Dashboard configuration

---

# Final Approval Status

## Approved for Build After Critical Fixes

Required before implementation:

- MT5 Watchdog
- Regime Detection
- News Filter
- Drawdown Protection
- Strategy Versioning
- Parameter Snapshots
- Correlation Risk Controls
- Weekend Protection
- Dashboard Authentication
- Dynamic Volume Calculation

---

# Revised Architecture Score

| Area | Current | Updated |
|--------|----------|----------|
| Architecture | 8.5 | 9.5 |
| Reliability | 7.5 | 9.3 |
| Security | 7.0 | 9.0 |
| Risk Management | 8.5 | 9.7 |
| Operations | 8.0 | 9.2 |
| Production Readiness | 6.5 | 9.1 |

## Overall Target Score

**9.3 / 10**

The architecture becomes significantly closer to an institutional-grade algorithmic trading platform once these recommendations are implemented.