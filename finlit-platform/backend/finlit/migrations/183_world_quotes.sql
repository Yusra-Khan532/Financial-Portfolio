-- Global Desk Part 1 (docs/WORLD.md, 7 Dec 2026): the world data store and the public tracker's sources.
--
-- world_sources.display: where a source's figures may appear, written from world/register_data.py by the start-up sync (world/register.py):
--   'public'   FinLit's public pages (the Dashboard's Global markets card, Markets today), each figure with its source, delay and as-of date;
--   'lab'      only the invite-only Trading Lab (the owner's decision of 26 Nov 2026, docs/GLOBAL-MARKETS.md);
--   'internal' used inside FinLit's own computations, never shown as a number.
-- A public row of /api/global-markets is drawn only from a source whose display is 'public' (tests/test_world_markets.py).
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS display text NOT NULL DEFAULT 'public';
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'world_sources_display_check') THEN
        ALTER TABLE world_sources ADD CONSTRAINT world_sources_display_check CHECK (display IN ('public', 'lab', 'internal'));
    END IF;
END $$;

-- One store for world prices, rates and FX that every screen reads (world/markets.py). One row per symbol (FinLit's own key: us10y, brent,
-- usdinr ...), day and source (a register id): close is that day's value, prev the source's previous published value, class the source's display
-- when the row was written. Filled by the world-markets job (refresh-world-markets) from the official series (world/series.py, the macro_points
-- "glob.*" keys, which stay) and the FBIL rupee; read by GET /api/global-markets. Small: about ten symbols, one row a business day each.
CREATE TABLE IF NOT EXISTS world_quotes_daily (
    symbol      text             NOT NULL CHECK (symbol ~ '^[a-z0-9_]+$'),
    date        date             NOT NULL,
    close       double precision NOT NULL,
    prev        double precision,
    source      text             NOT NULL,
    class       text             NOT NULL CHECK (class IN ('public', 'lab', 'internal')),
    fetched_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, date, source)
);
CREATE INDEX IF NOT EXISTS world_quotes_daily_newest ON world_quotes_daily (symbol, date DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_quotes_daily TO finlit_api;
    END IF;
END $$;
