-- Task #656 (F2, "Missing and suspect figures"; the brief's rule "ETF premium to NAV: above 10% either way goes to review first; show after review,
-- with a note"): an ETF whose exchange close sits further from its NAV than fund_check_limits.premium_pct is not shown that figure until an
-- administrator has checked it (Console > Data health > Fund figures checked against their sources). finlit/etf.py premium_gate decides.
--
-- etf_funds.premium_review   the check, while it stands: {"premium": the gap that was checked, "navDate": its NAV date, "note": what the team
--                            found (shown on the ETF page with the figure), "at": when}. It covers the ETF while the gap stays within premium_pct of
--                            the checked one; a gap that moves further than that is held again until a new check. The nightly ETF job never writes it.
-- etf_premium_review_log     every check and every withdrawal, with who did it: the record of what was shown and why (nothing is overwritten).
-- Undo: REVOKE UPDATE (premium_review) ON etf_funds FROM finlit_api; ALTER TABLE etf_funds DROP COLUMN premium_review; DROP TABLE etf_premium_review_log. Every wide premium is then held again
--       (the gate reads the column only); to show them all again instead, revert finlit/etf.py premium_gate.
ALTER TABLE etf_funds ADD COLUMN IF NOT EXISTS premium_review jsonb;

CREATE TABLE IF NOT EXISTS etf_premium_review_log (
    id        bigserial PRIMARY KEY,
    symbol    text NOT NULL,
    action    text NOT NULL,                -- 'checked' or 'withdrawn'
    premium   double precision,
    nav_date  date,
    note      text,
    by_email  text,
    at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS etf_premium_review_log_sym_idx ON etf_premium_review_log (symbol, at DESC);

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT ON etf_premium_review_log TO finlit_api;
        GRANT UPDATE (premium_review) ON etf_funds TO finlit_api;   -- the admin check writes this one column only
        GRANT USAGE, SELECT ON SEQUENCE etf_premium_review_log_id_seq TO finlit_api;
    END IF;
END $$;
