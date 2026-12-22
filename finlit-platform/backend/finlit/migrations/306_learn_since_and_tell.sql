-- Task #845 (FinLit AI plan C4): "Since you last read" on every document, and "tell me when" for a topic, company or document.
--   doc_read            per member, doc and view: the version of each section the member last read (and when), so the next visit names exactly the
--                       sections rewritten since (doc_visit keeps only a time; a live section's stamp moves every night, its text does not)
--   learn_watch         "tell me when" a company or a topic is mentioned in a Learn update (a document is followed in doc_follow, as before)
--   learn_tell_state    the nightly learn-tell-me job's cursor: the last doc_change line it read, and each doc's section-version signature, so a line or a
--                       rewritten section is told once
-- Size: doc_read one row a member per doc read (about 1 KB): for 1,000 members reading 50 docs each, about 50 MB; learn_watch a few rows a member;
-- learn_tell_state one row per doc. Nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS doc_read (
    member_id  uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doc_id     text        NOT NULL REFERENCES doc ON DELETE CASCADE,
    view       text        NOT NULL DEFAULT 'quick' CHECK (view IN ('quick', 'full')),
    versions   jsonb       NOT NULL,
    read_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (member_id, doc_id, view)
);

CREATE TABLE IF NOT EXISTS learn_watch (
    id         bigserial   PRIMARY KEY,
    member_id  uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind       text        NOT NULL CHECK (kind IN ('company', 'topic')),
    value      text        NOT NULL,             -- a company's NSE symbol, or a topic of one to four words (lower case)
    label      text        NOT NULL,             -- the company's name, or the topic as typed
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (member_id, kind, value)
);
CREATE INDEX IF NOT EXISTS learn_watch_member_idx ON learn_watch (member_id);

CREATE TABLE IF NOT EXISTS learn_tell_state (
    k          text        PRIMARY KEY,          -- 'cursor' (the last doc_change.change_id read), or 'sig:<doc_id>' (its sections' versions)
    v          text        NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_read, learn_watch TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE learn_watch_id_seq TO finlit_api;
        GRANT SELECT ON learn_tell_state TO finlit_api;
    END IF;
END $$;
