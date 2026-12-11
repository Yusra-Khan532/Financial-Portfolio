-- The newest news and filings of one kind, read from an index instead of the whole table (11 Dec 2026; the status page's "News and filings" check).
-- Number 237: the highest number on main was 233 (econ_values_sources); 234 to 236 are left for the other sessions' open work.
--
-- GET /api/feed asks for the newest items of a kind: ORDER BY item_date DESC, id DESC LIMIT n. The old index (kind, item_date DESC) had no id, and
-- `kind = ANY(...)` kept Postgres from using it for the order, so every cold read scanned all of feed_items (about 136 MB on a copy the size of the
-- live table), joined all of feed_sentiment and sorted: 93 ms on an idle machine, 5 to 15 s on the live server while the jobs kept the database busy
-- (the uptime check gave up at 15 s). With the id in the index each kind's newest rows are read in order and the read stops after n rows
-- (14 buffers instead of 17,394 for the check's limit=1). The new index serves every query the old one did (same leading columns), so the old one goes.

CREATE INDEX IF NOT EXISTS feed_kind_newest_idx ON feed_items (kind, item_date DESC, id DESC);
DROP INDEX IF EXISTS feed_kind_date_idx;
