-- Global Desk Part 1 (docs/WORLD.md, 7 Dec 2026): the world data store.
--
-- One store for world prices, rates and FX that every screen reads (world/markets.py). One row per symbol (FinLit's own key: sp500, ftse_isf,
-- gold, us10y, brent, usdinr ...), day and source (a register id: fred-csv, eodhd-free, fed-h15 ...): close is that day's value, prev the source's
-- previous published value, class what the symbol is (an index, a fund that tracks an index, a commodity, a currency or a rate). Filled by the
-- world-markets job (refresh-world-markets) from the official series (world/series.py; the macro_points "glob.*" keys stay), the market-data
-- feeds (world/quotes.py: FRED's index series, Twelve Data, EODHD) and the FBIL rupee; read by GET /api/global-markets. Small: about twenty
-- symbols, one row a business day each.
CREATE TABLE IF NOT EXISTS world_quotes_daily (
    symbol      text             NOT NULL CHECK (symbol ~ '^[a-z0-9_]+$'),
    date        date             NOT NULL,
    close       double precision NOT NULL,
    prev        double precision,
    source      text             NOT NULL,
    class       text             NOT NULL CHECK (class IN ('index', 'fund', 'commodity', 'fx', 'rate')),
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
