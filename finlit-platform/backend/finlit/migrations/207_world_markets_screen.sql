-- Global Desk Part 7 (docs/WORLD.md, task #588, 7 Dec 2026): the world markets screen (/world/markets, GET /api/world/markets).
--
-- world_quotes_live: the latest price of each symbol from each source that gives one during the day (Yahoo Finance's chart data, NSE IX's market
-- watch for GIFT Nifty, Coinbase for bitcoin and ether), overwritten on every read of the world-screen job (refresh-world-screen, every 5 minutes).
-- One row per symbol and source: the price, the close it is compared with (`prev`, with the date of that close), the time of the price as the source
-- stamps it (`at`), whether the market was trading then (`state`: open, closed or unknown), and anything the tile prints beside it (`extra`, for
-- example GIFT Nifty's contract and expiry or a crypto pair's 24-hour open). Daily closes stay in world_quotes_daily (migration 183), which every
-- screen already reads, under its existing classes (a futures or crypto close as index or commodity, as the column has no other; the screen
-- names the instrument itself, world/screen.py), so this migration changes nothing in that table. A price in this table is never written there
-- until its session is over.
CREATE TABLE IF NOT EXISTS world_quotes_live (
    symbol      text             NOT NULL CHECK (symbol ~ '^[a-z0-9_]+$'),
    source      text             NOT NULL,
    price       double precision NOT NULL,
    prev        double precision,
    prev_date   date,
    at          timestamptz      NOT NULL,
    state       text             NOT NULL DEFAULT 'unknown' CHECK (state IN ('open', 'closed', 'unknown')),
    extra       jsonb            NOT NULL DEFAULT '{}'::jsonb,
    fetched_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, source)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_quotes_live TO finlit_api;
    END IF;
END $$;
