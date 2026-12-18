-- Task #764 (FinLit AI plan, step A5): live numbers in the deep reports, and old section versions kept to the last few with a copy first.
--
-- doc_figures: one row per deep report (learn/data/deep/), the price-moved figures the nightly learn-docs run works out from the stored scores
-- (learn/figures.py: market values, shares, P/E, P/B, dividend yields, returns, the group's sums, medians and counts). The page, the crawler HTML
-- and FinLit AI's chunks fill the report's marked figures from this one row, so the stored text (doc_section) no longer changes with prices.
-- Small: 5 rows of about 10 to 60 KB of JSON each.
CREATE TABLE IF NOT EXISTS doc_figures (
    doc_id    text PRIMARY KEY,
    industry  text NOT NULL,
    as_of     date,                                  -- the newest score the figures read (the screener's own date)
    figures   jsonb NOT NULL,                        -- {as_of, source, group: {...}, companies: {symbol: {...}}}
    made_at   timestamptz NOT NULL DEFAULT now()
);

-- doc_section_archive: the copy of old section versions taken out of doc_section (learn/versions.py). Each row holds one batch as gzip-compressed
-- NDJSON (every column of every row, exactly as stored), its SHA-256 (of the uncompressed bytes) and its row count; the batch is removed from
-- doc_section only after this row is written, read back, decompressed and its SHA-256 and count match, in the same transaction. versions.restore()
-- writes a batch back.
CREATE TABLE IF NOT EXISTS doc_section_archive (
    id          bigserial PRIMARY KEY,
    made_at     timestamptz NOT NULL DEFAULT now(),
    rows        integer NOT NULL,
    raw_bytes   bigint NOT NULL,                     -- the NDJSON before compression
    sha256      text NOT NULL,                       -- of the NDJSON before compression
    body_gz     bytea NOT NULL,
    keys        jsonb NOT NULL,                      -- [[doc_id, view, section_key, version], ...]: what the batch holds
    restored_at timestamptz
);

-- Old versions are measured every night; they are taken out (copied first) only while this switch is on: Console > Data health > Features, once
-- the measured counts (GET /api/admin/learn/versions) have been read.
INSERT INTO feature_flags (name, enabled) VALUES ('learn_version_trim', false) ON CONFLICT (name) DO NOTHING;

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_figures, doc_section_archive TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE doc_section_archive_id_seq TO finlit_api;
    END IF;
END $$;
