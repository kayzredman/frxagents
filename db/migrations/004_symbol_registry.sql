-- Symbol registry extensions for demo soak + curated trading

ALTER TABLE symbols
    ADD COLUMN IF NOT EXISTS asset_class TEXT,
    ADD COLUMN IF NOT EXISTS path TEXT,
    ADD COLUMN IF NOT EXISTS enabled BOOLEAN NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS max_spread INT,
    ADD COLUMN IF NOT EXISTS description TEXT;

CREATE INDEX IF NOT EXISTS idx_symbols_enabled ON symbols (enabled) WHERE enabled = true;
CREATE INDEX IF NOT EXISTS idx_symbols_asset_class ON symbols (asset_class);
