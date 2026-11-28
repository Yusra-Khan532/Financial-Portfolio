-- Task #469 (28 Nov 2026): the sentiment model's v1.1 amendments (docs/SENTIMENT-MODEL.md), on top of migration 152 (task #365 re-check).
--   feed_sentiment.content_source   where the words the model read came from: 'description' (the exchange's own description), 'pdf' (the first
--                                   pages of the filing's PDF), 'text' (an administrator's item: its headline and summary) or 'none' (no content:
--                                   the item is Not scored). Section 4A "Stored fields per filing".
--   feed_sentiment.content_chars    how many characters of content there were (the minimum-length gate).
--   feed_sentiment.parser_version   the version of the content intake and gate that made the row (Section 13 audit), beside `model`.
--   feed_sentiment.facts            the event facts a subject line hides (L1): order value and client, rating agency and action, allotment terms,
--                                   board decisions. Numbers and flags, kept even when the prose is short.
--   sentiment_routine               the routine filing categories (Section 4A): a configuration table owned by the team and reviewed monthly, not
--                                   hard-coded. The nightly job reads it each run; the list in finlit/sentiment.py is only the fallback when the
--                                   table cannot be read. A category moves out of Routine (active = false) if its descriptions regularly carry news.
-- Gate integrity (Section 9): a row with no content never carries a score, and only a row the model read carries one. Both are checked for new rows
-- (NOT VALID: the rows already stored are re-made by the job under v1.1, so no long check runs at deploy).
ALTER TABLE feed_sentiment ADD COLUMN IF NOT EXISTS content_source text;
ALTER TABLE feed_sentiment ADD COLUMN IF NOT EXISTS content_chars integer;
ALTER TABLE feed_sentiment ADD COLUMN IF NOT EXISTS parser_version text;
ALTER TABLE feed_sentiment ADD COLUMN IF NOT EXISTS facts jsonb;
ALTER TABLE feed_sentiment DROP CONSTRAINT IF EXISTS feed_sentiment_source_check;
ALTER TABLE feed_sentiment ADD CONSTRAINT feed_sentiment_source_check
    CHECK (content_source IS NULL OR content_source IN ('description', 'pdf', 'text', 'none')) NOT VALID;
ALTER TABLE feed_sentiment DROP CONSTRAINT IF EXISTS feed_sentiment_gate_check;
ALTER TABLE feed_sentiment ADD CONSTRAINT feed_sentiment_gate_check
    CHECK ((score IS NULL OR state = 'read') AND (score IS NULL OR content_source IS DISTINCT FROM 'none')) NOT VALID;

CREATE TABLE IF NOT EXISTS sentiment_routine (
    name         text        PRIMARY KEY,
    pattern      text        NOT NULL,          -- a regular expression (Python syntax, case-insensitive) on the exchange category and the subject
    unless       text,                          -- words that keep a filing out of this kind whatever else it says
    example      text,
    active       boolean     NOT NULL DEFAULT true,
    owner        text        NOT NULL DEFAULT 'Research team',
    reviewed_on  date        NOT NULL DEFAULT current_date,
    note         text
);
INSERT INTO sentiment_routine (name, pattern, unless, example, note) VALUES
    ('esop', '^esop|^esos|^esps|\ballot\w*\b.{0,120}\b(?:esops?|esos|esps|employee stock|employees? stock|stock options?)\b|\b(?:esops?|esos|esps)\b.{0,60}\ballot|\bgrant of (?:restricted stock units?|rsus?|(?:employee )?stock options)\b',
     NULL, 'allotment of 44116 securities pursuant to ESOP/ESPS', 'v1.1 Section 4A: ESOP/ESPS allotments'),
    ('trading window', 'trading window', NULL, 'Notice that the trading window is closed', 'v1.1 Section 4A: trading-window closures'),
    ('meet schedule', '\bschedule of (?:the )?(?:analysts?|investors?|institutional|con\.? ?call|\W)*meet|\bintimation of (?:analysts?|investors?|institutional)[\w /]*meet|\b(?:interaction|meetings?|meet)s? with (?:the )?(?:institutional |prospective )?(?:investors|analysts)\b.{0,60}\b(?:arranged|organi[sz]ed|hosted|scheduled)\b',
     '\boutcome\b|\btranscript|\brecording\b|\bpresentation\b', 'Analyst and investor meet intimations', 'v1.1 Section 4A: investor-meet schedules'),
    ('reg 74(5) certificate', 'regulation\s*74\s*\(\s*5\s*\)|\breg\.?\s*74\s*\(\s*5\s*\)|certificate under sebi \(depositories and participants\)',
     NULL, 'Periodic compliance certificate', 'v1.1 Section 4A: certificates under SEBI regulations'),
    ('compliance certificate', 'compliance certificate|certificate under reg(?:ulation)?\.?\s*(?:7\s*\(\s*3\s*\)|40\s*\(\s*9\s*\))',
     NULL, 'Compliance certificate under Regulation 7(3)', 'v1.1 Section 4A: certificates under SEBI regulations'),
    ('loss of share certificate', 'loss of (?:share )?certificates?|duplicate share certificates?|issue of duplicate (?:share )?certificates?',
     NULL, 'Loss of share certificates', 'Added by task #365 re-check (28 Nov 2026), beyond the v1.1 list: for the team''s monthly review'),
    ('newspaper copy', 'newspaper (?:publication|advertisement|ad)s?|copy of newspaper|publication of newspaper|newspaper cuttings?',
     NULL, 'Copy of newspaper publication', 'Added by task #365 re-check (28 Nov 2026), beyond the v1.1 list: for the team''s monthly review')
ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON sentiment_routine TO finlit_api;
    END IF;
END $$;
