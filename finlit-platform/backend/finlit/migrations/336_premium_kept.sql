-- Task #923, B5 (22 Dec 2026): the last good answer of each Gold market and fundamentals view (finlit/premium.py), kept in Postgres so that
-- after FinEdge's feed ends (26 Dec 2026) a Redis restart (no persistence; any deploy may restart it) never turns a kept page into an error.
-- Redis stays the fast layer (prem:kept); this table is read only when Redis has no copy. One row a view, the answer gzip-compressed.
-- Bounded (premium.DB_MAX_ROWS, premium.DB_BUDGET_BYTES, a row at most premium.KEPT_MAX_BYTES): the oldest rows are pruned past either cap.
-- Written only when the answer changed (sha256) or the row is a day old, so the database is not written on every fetch.
CREATE TABLE IF NOT EXISTS premium_kept (
    view_key    text        PRIMARY KEY,                 -- premium._key(path, params): "prem:" + sha1 of the request
    path        text        NOT NULL,                    -- the site backend path, for the record (no parameters, no member data)
    body_gz     bytea       NOT NULL,                    -- the answer as received, gzip
    sha256      text        NOT NULL,                    -- of the uncompressed answer
    bytes       integer     NOT NULL,                    -- length of body_gz
    fetched_at  timestamptz NOT NULL                     -- when the provider gave this answer (or last gave the same answer)
);
CREATE INDEX IF NOT EXISTS premium_kept_fetched ON premium_kept (fetched_at DESC);
