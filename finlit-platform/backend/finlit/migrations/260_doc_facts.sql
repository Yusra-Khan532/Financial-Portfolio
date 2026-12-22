-- Task #802 (FinLit AI plan C1): nightly facts. One row per Learn doc with a Full report: its facts worked out from FinLit's own database every
-- night (finlit/learn/nightfacts.py), the fingerprint of the figures a report writes in words, and what moved since the fingerprint kept.
-- A few KB per doc, 227 docs. Read by GET /api/admin/learn/facts; written by the learn-docs job.
CREATE TABLE IF NOT EXISTS doc_facts (
    doc_id      text        PRIMARY KEY,
    level       text        NOT NULL,
    grp         text        NOT NULL,
    as_of       date,
    facts       jsonb       NOT NULL,
    fingerprint jsonb       NOT NULL,
    digest      text        NOT NULL,
    moved       jsonb       NOT NULL DEFAULT '[]',     -- what moved, in plain words, when the fingerprint last changed
    moved_at    timestamptz,                           -- when a doc's written figures last moved (NULL: never since the first night)
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS doc_facts_moved ON doc_facts (moved_at DESC) WHERE moved_at IS NOT NULL;
