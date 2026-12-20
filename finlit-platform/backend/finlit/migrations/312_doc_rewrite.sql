-- Task #838 (FinLit AI plan C3): rewrites on results season. A deep report whose written figures moved is flagged by the nightly facts (C1,
-- doc_facts.moved); its affected sections are rewritten (by a writer in a session, or a model in batch), audited by code, and only then
-- published. Failing text is held with its reasons and never shown (finlit/learn/rewrites.py).
--   status      published: passed every check; the nightly learn-docs run lays it over the pack's text (the section keeps its version history in
--               doc_section as any change does) | held: failed a check, kept with `issues`, never shown | superseded: a newer published text replaced it
--   facts_digest  the nightly facts' digest (doc_facts.digest) the text was written and audited against
--   written_by  who wrote it: a session name, a model name, an administrator's e-mail
-- Size: a few hundred sections a results season, each a few KB: well under 10 MB a year. Nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS doc_rewrite (
    id            bigserial   PRIMARY KEY,
    doc_id        text        NOT NULL,
    view          text        NOT NULL DEFAULT 'full' CHECK (view IN ('quick', 'full')),
    section_key   text        NOT NULL,
    lead          text        NOT NULL DEFAULT '',
    body_html     text        NOT NULL,
    status        text        NOT NULL CHECK (status IN ('published', 'held', 'superseded')),
    issues        jsonb       NOT NULL DEFAULT '[]',
    facts_digest  text,
    written_by    text        NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    published_at  timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS doc_rewrite_current ON doc_rewrite (doc_id, view, section_key) WHERE status = 'published';
CREATE INDEX IF NOT EXISTS doc_rewrite_doc ON doc_rewrite (doc_id, created_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON doc_rewrite TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE doc_rewrite_id_seq TO finlit_api;
    END IF;
END $$;
