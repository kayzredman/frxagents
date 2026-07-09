# Architecture Quality Assurance Review
## frxagents - Deep Architecture Review

**Date:** 2026-07-09

**Status:** Pre-Build Review

---

# Executive Summary

This document reviews the proposed architecture before implementation.

Overall assessment:

| Area | Score |
|-------|------:|
| Architecture | 9.5 / 10 |
| Separation of Concerns | 9.5 / 10 |
| Risk Design | 8.5 / 10 |
| Extensibility | 9.0 / 10 |
| Scalability | 7.5 / 10 |
| Production Readiness | 7.5 / 10 |
| Quantitative Trading Design | 7.0 / 10 |
| Build Readiness | 6.5 / 10 |

The current architecture is significantly better than most retail trading bot projects and already demonstrates enterprise design principles.

However, several improvements should be incorporated before development begins to avoid major refactoring later.

---

# Critical Improvements (Must Do Before Build)

## 1. Introduce a Strategy Engine

Current architecture assumes a single strategy.

Current flow:

Market Data
↓
Signal Agent
↓
Risk Engine
↓
Execution

Recommended architecture:

Market Data

↓

Strategy Engine

├── EMA Strategy
├── Support & Resistance Strategy
├── Breakout Strategy
├── Liquidity Sweep Strategy
├── ICT Strategy
└── Custom Strategies

↓

Strategy Evaluator

↓

Risk Engine

Benefits

- Plugin architecture
- Easy experimentation
- Strategy A/B testing
- Multiple concurrent strategies

---

## 2. Add a Position Manager

Execution should not manage trades after entry.

Introduce:

Position Manager

Responsibilities

- Trailing Stops
- Break Even
- Partial Close
- Scale In
- Scale Out
- Dynamic Stop Loss
- Emergency Exit

Execution should only submit orders.

---

## 3. Split the Risk Engine

Current risk engine mixes multiple responsibilities.

Instead:

Risk Engine

├── Exposure Manager
├── Money Manager
├── Margin Manager
├── Session Filter
├── Spread Filter
├── Correlation Guard
├── Drawdown Guard
├── Kill Switch
└── News Filter

Each module should be independently testable.

---

## 4. Introduce Market Regime Detection

Strategies should adapt to market conditions.

Market Regime Agent

↓

TREND
RANGE
HIGH VOLATILITY
LOW VOLATILITY
NEWS EVENT

↓

Strategy Selector

This prevents trend strategies from executing during ranging markets.

---

## 5. Add Portfolio Management

When multiple symbols are traded, the system should manage portfolio-level exposure.

Responsibilities

- Currency exposure
- Metal exposure
- Correlation analysis
- Portfolio heat
- Maximum Value-at-Risk
- Sector exposure

---

## 6. Introduce a Feature Store

Indicators should be calculated once.

Market Data

↓

Feature Builder

↓

Redis Feature Store

↓

Strategies

Features include

- EMA
- ATR
- RSI
- VWAP
- MACD
- Volume Profile
- Swing Points

---

## 7. Separate the Backtesting Engine

Backtesting should be its own service.

analytics/

backtester/

optimizer/

walkforward/

reporting/

Never mix live trading code with backtesting code.

---

# High Priority Improvements

## Event Driven Architecture

Replace polling loops where possible.

Instead of

Poll every minute

Use

Bar Closed Events

↓

Redis Pub/Sub

↓

Strategies

---

## Configuration Service

Replace static YAML configuration with a configuration service.

Benefits

- Hot reload
- Dynamic updates
- Version control
- Environment overrides

---

## Observability

Integrate

- Prometheus
- Grafana
- OpenTelemetry

Metrics

- API latency
- Trade latency
- Strategy execution time
- Risk execution time
- CPU
- RAM
- Failed trades
- Order acknowledgements

---

## Circuit Breakers

Prevent endless retries.

Bridge Failure

↓

Retry

↓

Retry

↓

Retry

↓

Circuit Breaker

↓

Trading Halt

---

## State Machine

Represent order lifecycle using explicit states.

NEW

↓

VALIDATED

↓

APPROVED

↓

SUBMITTED

↓

ACKNOWLEDGED

↓

FILLED

↓

OPEN

↓

CLOSED

↓

RECONCILED

---

## Secrets Management

Replace plain configuration files.

Use

- Docker Secrets
- Vault
- SOPS

Never store production credentials inside configuration files.

---

## Version Everything

Every trade should record

- Strategy Version
- Risk Engine Version
- Configuration Version
- Git Commit
- Docker Image Tag

This enables perfect reproducibility.

---

# Medium Priority Improvements

## Backend API

Dashboard should never communicate directly with MT5.

Dashboard

↓

Backend API

↓

Redis

↓

Database

↓

Bridge

---

## CQRS

Separate Commands from Queries.

Commands

- Place Order
- Modify Order
- Close Order

Queries

- Account
- Positions
- History
- Metrics

---

## Event Sourcing

Instead of storing current state only, store every event.

Examples

Signal Created

Risk Approved

Order Submitted

Order Filled

Position Closed

Allows replay and auditing.

---

## Symbol Registry

Create a dedicated symbol metadata service.

Store

- Tick Size
- Tick Value
- Digits
- Margin
- Commission
- Swap
- Stop Levels

---

## Strategy Sandbox

Run experimental strategies in Shadow Mode.

Signals generated

↓

Not executed

↓

Compared against production

Useful for validating new ideas.

---

## Replay Engine

Replay historical trading sessions.

Benefits

- Debugging
- Strategy comparison
- Regression testing

---

# Future AI Agents

LLMs should never place trades.

Recommended AI agents

- Research Agent
- Market Analyst
- Performance Analyst
- Trade Reviewer
- Journal Generator
- Strategy Documentation Agent

These provide recommendations only.

---

# Recommended Database Expansion

Current schema is good.

Future tables should include

- Strategies
- Strategy Versions
- Signals
- Orders
- Executions
- Positions
- Risk Decisions
- Market Regimes
- Metrics
- Feature Snapshots
- Trade Journals
- Backtests
- Walk Forward Runs
- Optimizations
- Experiments

---

# Recommended Project Structure

frxagents/

core/

- eventbus/
- scheduler/
- config/
- logging/
- metrics/

bridge/

- mt5/

services/

- supervisor/
- execution/
- reconciliation/
- portfolio/
- position/
- featurestore/

strategies/

- ema/
- breakout/
- ict/
- support_resistance/
- liquidity/

risk/

- exposure/
- money/
- spread/
- drawdown/
- margin/

analytics/

- backtester/
- optimizer/
- replay/
- reporting/

dashboard/

database/

deploy/

docs/

---

# Long-Term Vision

The project should evolve from a trading bot into a Trading Operating System.

Target architecture

Market Data

↓

Feature Store

↓

Market Regime Engine

↓

Strategy Marketplace

↓

Strategy Voting Engine

↓

Portfolio Manager

↓

Risk Engine

↓

Position Manager

↓

Execution Engine

↓

Reconciliation

↓

Analytics

↓

Learning

↓

Reporting

Each component should run as an independent Docker service with clearly defined APIs.

---

# Final Recommendation

Do not begin implementation immediately.

Complete one more architecture refinement iteration incorporating

- Strategy Engine
- Position Manager
- Portfolio Manager
- Feature Store
- Market Regime Detection
- Dedicated Backtesting Service
- Metrics
- Tracing
- Versioning
- Circuit Breakers

These improvements will substantially reduce future refactoring and provide a scalable foundation capable of supporting multiple strategies, symbols, and production-grade operation.

The long-term objective should be to build a modular Trading Operating System rather than a single-purpose trading bot.