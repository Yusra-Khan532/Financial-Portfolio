-- FinLit AI plan F3 (local modes; the owner, 18 Dec 2026: FinLit must not depend on outside AI): each kept document's article written without
-- an outside model, from its own sentences by rules (finlit/ask/articles_local.py), and how it compares with the model's article of the same
-- document (task #620's doc_articles), so the switch to local mode (plan F2) is decided on measured numbers.
--   article   the same shape as doc_articles.article: {"sections": {key: [{point, page, quote}]}}, every point a sentence the company filed,
--             checked on its page by articles.check()
--   checks    what the check kept and dropped
--   rules     articles_local.RULES; a change of rules writes the article again
--   compare   against the model's article where one exists: sections, figures and pages both have (counts and shares)
-- No member data. Nothing is removed: one row per kept document (about 7,000 today; a few KB each, estimate).
CREATE TABLE IF NOT EXISTS doc_articles_local (
    link     text        PRIMARY KEY,
    symbol   text,
    kind     text,
    filed    date,
    article  jsonb       NOT NULL,
    checks   jsonb       NOT NULL,
    rules    text        NOT NULL,
    compare  jsonb,
    made_at  timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_articles_local TO finlit_api;
    END IF;
END $$;
