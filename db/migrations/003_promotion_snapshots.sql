CREATE TABLE IF NOT EXISTS promotion_snapshots (
    id BIGSERIAL PRIMARY KEY,
    snapshot_date DATE NOT NULL UNIQUE,
    ts TIMESTAMPTZ NOT NULL DEFAULT now(),
    metrics JSONB NOT NULL DEFAULT '{}',
    gates JSONB NOT NULL DEFAULT '{}',
    ready BOOLEAN NOT NULL DEFAULT false
);

CREATE INDEX IF NOT EXISTS idx_promotion_snapshots_date ON promotion_snapshots (snapshot_date DESC);
