-- frxagents P0 schema

CREATE TABLE IF NOT EXISTS events (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    event_type TEXT NOT NULL,
    aggregate_id UUID,
    payload JSONB NOT NULL,
    strategy_name TEXT,
    strategy_version TEXT,
    config_version TEXT,
    git_commit TEXT,
    image_tag TEXT
);

CREATE TABLE IF NOT EXISTS symbols (
    name TEXT PRIMARY KEY,
    digits INT,
    point NUMERIC,
    volume_min NUMERIC,
    volume_step NUMERIC,
    volume_max NUMERIC,
    trade_contract_size NUMERIC,
    spread INT,
    trade_stops_level INT,
    updated_at TIMESTAMPTZ DEFAULT now(),
    raw JSONB
);

CREATE TABLE IF NOT EXISTS account_snapshots (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    mode TEXT NOT NULL,
    login BIGINT,
    balance NUMERIC,
    equity NUMERIC,
    margin NUMERIC,
    raw JSONB
);

CREATE TABLE IF NOT EXISTS decisions (
    id UUID PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    symbol TEXT,
    timeframe TEXT,
    strategy_name TEXT,
    strategy_version TEXT,
    regime TEXT,
    signal_action TEXT,
    signal_meta JSONB,
    parameters JSONB NOT NULL DEFAULT '{}',
    risk_status TEXT,
    risk_reason TEXT,
    config_version TEXT,
    git_commit TEXT,
    mode TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY,
    decision_id UUID REFERENCES decisions(id),
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    symbol TEXT,
    side TEXT,
    volume NUMERIC,
    sl NUMERIC,
    tp NUMERIC,
    mt5_ticket BIGINT,
    retcode INT,
    lifecycle_state TEXT DEFAULT 'NEW',
    raw JSONB
);

CREATE TABLE IF NOT EXISTS fills (
    id BIGSERIAL PRIMARY KEY,
    order_id UUID REFERENCES orders(id),
    ts TIMESTAMPTZ,
    deal_ticket BIGINT,
    price NUMERIC,
    profit NUMERIC,
    raw JSONB
);

CREATE TABLE IF NOT EXISTS trade_outcomes (
    id BIGSERIAL PRIMARY KEY,
    decision_id UUID REFERENCES decisions(id),
    outcome TEXT,
    pnl NUMERIC,
    r_multiple NUMERIC,
    exit_reason TEXT,
    lessons JSONB,
    ts TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reconciliations (
    id BIGSERIAL PRIMARY KEY,
    ts DATE NOT NULL,
    api_pnl NUMERIC,
    db_pnl NUMERIC,
    delta NUMERIC,
    status TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events (ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_type ON events (event_type);
CREATE INDEX IF NOT EXISTS idx_orders_lifecycle ON orders (lifecycle_state);
