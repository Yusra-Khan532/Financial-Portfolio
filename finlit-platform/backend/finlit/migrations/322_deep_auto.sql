-- Task #862 (FinLit AI plan A3-auto, step c; docs/finlit-ai/A3-AUTO.md): the deep reports the pipeline writes.
--   deep_auto_doc   one row per written version of a deep report: the fact file it was written from, the writer's prose per slot, the assembled
--                   report, the slots held with their reasons, the audit's result, the shadow scores; status 'written' (every slot passed and the
--                   audit passes), 'held' (something failed: never shown), 'published' (the report Learn serves in place of the repo seed) or
--                   'superseded' (an older published version). mode 'shadow' (written beside a session's report, never published), 'new' (a
--                   not-started rank) or 'rewrite' (a C1 flag or a C2 line).
--   switch          feature_flags 'deep_auto_publish', off: nothing the pipeline writes is published until it is switched on in Console
--                   (Console > Features), by the team or the coordinator, after the shadow numbers pass (step e).
-- Size: one row about 250-400 KB (the report, its fact file and its prose); 227 docs with 5 versions kept each, about 450 MB at most. Old versions
-- are trimmed only after a checked copy, as doc_section's are (learn/versions.py); until then nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS deep_auto_doc (
    id             bigserial   PRIMARY KEY,
    doc_id         text        NOT NULL,
    version        integer     NOT NULL,
    mode           text        NOT NULL CHECK (mode IN ('shadow', 'new', 'rewrite')),
    status         text        NOT NULL CHECK (status IN ('written', 'held', 'published', 'superseded')),
    facts          jsonb       NOT NULL,
    prose          jsonb       NOT NULL DEFAULT '{}',
    report         jsonb       NOT NULL,
    held           jsonb       NOT NULL DEFAULT '{}',
    audit          jsonb       NOT NULL DEFAULT '{}',
    scores         jsonb       NOT NULL DEFAULT '{}',
    facts_as_of    date,
    model          text,
    prompt_version text,
    run_id         text,
    sha256         text        NOT NULL,
    written_at     timestamptz NOT NULL DEFAULT now(),
    published_at   timestamptz,
    UNIQUE (doc_id, version)
);
CREATE INDEX IF NOT EXISTS deep_auto_doc_status_idx ON deep_auto_doc (status, doc_id);

INSERT INTO feature_flags (name, enabled, updated_by) VALUES ('deep_auto_publish', false, 'migration 322') ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON deep_auto_doc TO finlit_api;
    END IF;
END
$$;
