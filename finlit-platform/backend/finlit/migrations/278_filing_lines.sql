-- Task #793 (FinLit AI plan C5, a line for every filing): each exchange announcement in feed_items gets its kind and a one-line summary, made by
-- rules alone from the filing's own category, subject and opening text (finlit/filing_lines.py; no model: plan track F, the owner's direction of
-- 18 Dec 2026), by the job `filing-lines`, newest first, within the hour of FinLit storing the filing.
--   line            the one-line summary (at most 160 characters; never empty once made)
--   line_kind       the kind in plain words (Results, Investor presentation, Call transcript, Order win, Dividend, Management change, ...)
--   line_rules      the rules' version (filing_lines.RULES): a change of rules writes every line again once
--   line_from_lead  the line was made after the filing's text (lead) was read; a lead that arrives later makes the line again
--   line_at         when it was made
-- Nullable columns: adding them changes no stored row. Nothing is removed.
ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS line text;
ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS line_kind text;
ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS line_rules text;
ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS line_from_lead boolean;
ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS line_at timestamptz;
-- The job's queue: filings still to be given a line (or by older rules), newest first; a partial index stays small once the backlog is done.
CREATE INDEX IF NOT EXISTS feed_items_line_todo_idx ON feed_items (id DESC) WHERE line IS NULL AND source = 'Exchange filing';

-- Part 2 (task #793): BSE's own announcement list for the companies FinLit lists only on BSE (no NSE code), read by the filing-feed check through the
-- server's exchange relay when BSE refuses the server, each missing filing added to the feed (then given its line like any other). Off until the
-- team switches it on (Console > Data health > Feature switches).
INSERT INTO feature_flags (name, enabled) VALUES ('filing_feed_bse', false) ON CONFLICT (name) DO NOTHING;
