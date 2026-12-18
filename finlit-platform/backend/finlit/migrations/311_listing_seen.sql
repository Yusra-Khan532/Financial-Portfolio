-- Task #789 (18 Dec 2026, the coordinator's decision): a listing that no longer trades (merged, delisted, suspended) kept its last price and market
-- value on FinLit's list and in every sum: ICICI Securities (delisted 24 Mar 2025) at Rs 29,116 Cr, J.B. Chemicals (into Torrent, 8 Jul 2026) at
-- Rs 38,731 Cr and others, measured on the live universe. The nightly listing refresh (screener/listing.py) is the provider's whole-market quote
-- list; a company missing from it night after night no longer trades. This table keeps, per symbol, the night it was last in that list and the
-- first night it was missing after that (screener/trading.py): a company missing for more than GRACE_DAYS is "not trading" everywhere.
CREATE TABLE IF NOT EXISTS listing_seen (
    symbol         text PRIMARY KEY,
    last_seen      date,           -- the last night the provider's market-wide list held the symbol
    missing_since  date,           -- the first night it was missing after that (null while it is in the list)
    last_close     date,           -- its last stored daily close when it was first found missing (price_daily), for "not trading since"
    stopped_on     date            -- the night the refresh first counted it as not trading (the daily check names each one once)
);
CREATE INDEX IF NOT EXISTS listing_seen_missing ON listing_seen (missing_since) WHERE missing_since IS NOT NULL;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON listing_seen TO finlit_api;
    END IF;
END
$$;
