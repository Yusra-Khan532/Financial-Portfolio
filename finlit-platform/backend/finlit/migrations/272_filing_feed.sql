-- Task #773 (FinLit AI plan C0, the filing feed after FinEdge, which ends on 20 Dec 2026): each exchange announcement as each source first
-- showed it, so the sources are compared on the same filings, measured, not guessed. The job `filing-feed-check` (finlit/filingfeed.py) asks,
-- every hour of the evening and night, the market-wide announcement list of the day from FinEdge (while it answers) and from the FinLit Data
-- platform (the same request, /corp-announcements), and reads FinLit's own stored feed (feed_items).
--   source       finedge | platform | stored | exchange (NSE's own announcement list, read only while the gap fill is switched on)
--   akey         the announcement: its exchange link when it has one (lower case, no query), else symbol|date|first 80 characters of its text
--   symbol       the company's NSE symbol as the source gives it
--   day          the announcement's date (IST)
--   exchange_at  the exchange's own time: the source's announcement time, else the stamp in an NSE archive file name; NULL when neither
--   first_seen   when this job first saw it in that source (for `stored`, when FinLit stored it: feed_items.created_at)
-- Nothing here holds member data or document text. Nothing is removed (the owner's rule: no delete without a verified copy): about 1,000 to
-- 3,000 rows a day, roughly 110 to 170 MB a year (estimate); a prune, after a copy, is the team's decision (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS filing_feed_seen (
    source      text        NOT NULL CHECK (source IN ('finedge', 'platform', 'stored', 'exchange')),
    akey        text        NOT NULL,
    symbol      text,
    day         date        NOT NULL,
    exchange_at timestamptz,
    first_seen  timestamptz NOT NULL,
    PRIMARY KEY (source, akey)
);
CREATE INDEX IF NOT EXISTS filing_feed_seen_day_idx ON filing_feed_seen (day, source);

-- One row per day and source: the counts as of the last check of that day (kept for good: a few rows a day).
CREATE TABLE IF NOT EXISTS filing_feed_daily (
    day          date        NOT NULL,
    source       text        NOT NULL,
    announcements integer    NOT NULL,
    companies    integer     NOT NULL,
    with_link    integer     NOT NULL,
    delay_median_min real,                -- exchange_at to first_seen, minutes (only rows with both)
    delay_p90_min    real,
    status       text,                    -- ok | refused: ... | no answer | not configured
    checked_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (day, source)
);

-- The gap fill (task #773): NSE's own announcement list of the day, read through the server's exchange relay when NSE refuses the server, and
-- each filing FinLit has not stored added to the feed (de-duplicated by its exchange link). Off until the team switches it on (Console > Data
-- health > Feature switches), on 20 Dec 2026 after the Announcements dataset is moved to the platform (docs/ops/DATA-SOURCE-CUTOVER.md).
INSERT INTO feature_flags (name, enabled) VALUES ('filing_feed_fill', false) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON filing_feed_seen, filing_feed_daily TO finlit_api;
    END IF;
END $$;
