CREATE UNIQUE INDEX IF NOT EXISTS idx_fills_deal_ticket ON fills (deal_ticket) WHERE deal_ticket IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_trade_outcomes_ts ON trade_outcomes (ts DESC);
CREATE INDEX IF NOT EXISTS idx_reconciliations_ts ON reconciliations (ts DESC);
