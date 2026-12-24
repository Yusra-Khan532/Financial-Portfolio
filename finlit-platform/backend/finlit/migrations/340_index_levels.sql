-- 24 Dec 2026 (for #899, CMD-10): each index's daily levels as FinEdge gave them, read from the capture's stored answers (finedge_raw, endpoint
-- 'index:price-historical') by the index-history job (finlit/index_history.py). The history route serves the stored days older than its live
-- five years. FinEdge's own dates; the newest answer for a day wins (fetched_at).
CREATE TABLE IF NOT EXISTS index_levels (
    code        text             NOT NULL,
    d           date             NOT NULL,
    c           double precision NOT NULL,
    o           double precision,
    h           double precision,
    l           double precision,
    source      text             NOT NULL DEFAULT 'finedge-capture',
    fetched_at  timestamptz,
    PRIMARY KEY (code, d)
);
