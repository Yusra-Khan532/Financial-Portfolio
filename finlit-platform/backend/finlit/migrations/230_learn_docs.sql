-- Task #640, FinLit Learn Phase 1 (the team's developer pack v1 of 11 Dec 2026, schema/schema.sql): the knowledge docs, their sections,
-- "What changed" lines, last visits, follows, check results and FinLit AI chunks. Filled by finlit/learn/loader.py after every migrate
-- (from finlit/learn/data and FinLit's own NSE tree, finlit/data/nse_classification.json); read by finlit/learn/api.py.
-- Differences from the pack's schema, each on purpose:
--   * text columns with CHECK lists instead of CREATE TYPE enums, so the file can run again on a database where the tables exist (the test
--     suite drops schema_migrations between tests);
--   * doc_section.view ('quick' or 'full'): a sub-industry or industry doc keeps its Quick view (T1) and Full report (T1-D) under one doc_id,
--     and the two templates share section keys (risk, cal ...), so the view is part of the key;
--   * doc_section.body_html (the stored HTML, sanitised by the loader) in place of body_md, as the pack's samples are stored;
--   * doc_section.held / writing: a section whose checks found an error is held (its text is not sent), and a section with no text yet is
--     "being written" (nothing is invented in its place);
--   * the company -> doc map (the pack's doc_entity) is read from company_classification (migration 106) when asked, so it is never stale;
--   * series, observation, release_calendar, event, order_book and order_win are later phases (FinLit's own macro, flows and calendar
--     tables already hold Phase 1's numbers).
CREATE TABLE IF NOT EXISTS doc (
    doc_id            text PRIMARY KEY,                 -- from the address, FinLit's own ids (decision of 11 Dec, open item 2): 'A-B-financial-services--banks--private-sector-bank', 'B05'
    family            text NOT NULL CHECK (family IN ('A', 'B', 'C', 'D', 'E')),
    template          text NOT NULL,
    level             text NOT NULL CHECK (level IN ('macro', 'sector', 'industry', 'sub', 'economy', 'index', 'tool', 'event')),
    code              text NOT NULL,                    -- the NSE code from FinLit's copy of the NSE Indices file (IN050102002), or the indicator code
    name              text NOT NULL,
    slug              text NOT NULL UNIQUE,             -- '/learn/sectors/financial-services/banks/private-sector-bank'
    canonical_slug    text,                             -- a single-child sub-industry shares its industry's page
    parent_ids        text[] NOT NULL DEFAULT '{}',
    has_full_report   boolean NOT NULL DEFAULT false,
    order_driven      boolean NOT NULL DEFAULT false,
    synonyms          text[] NOT NULL DEFAULT '{}',
    phase             smallint,
    status            text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'in_review', 'live', 'held', 'retired')),
    title             text,                             -- the page title (the sample's own, e.g. 'Aerospace & Defence'), else the name
    eyebrow           text,
    sub               text,
    meta_html         text,
    group_name        text,                             -- economy docs: the question group of the hub directory ('Inflation')
    refresh           text,
    publisher         text,
    next_review_date  date,
    classification_version text,
    content_hash      text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS doc_family_level_idx ON doc (family, level);
CREATE INDEX IF NOT EXISTS doc_synonyms_idx ON doc USING gin (synonyms);

CREATE TABLE IF NOT EXISTS doc_section (
    doc_id         text NOT NULL REFERENCES doc ON DELETE CASCADE,
    view           text NOT NULL DEFAULT 'quick' CHECK (view IN ('quick', 'full')),
    section_key    text NOT NULL,
    version        integer NOT NULL,
    section_no     smallint NOT NULL,
    title          text NOT NULL,
    short_title    text,
    layer          text NOT NULL,
    access         text NOT NULL CHECK (access IN ('free', 'paid')),
    answer_line    text NOT NULL DEFAULT '',
    body_html      text NOT NULL DEFAULT '',
    blocks         jsonb NOT NULL DEFAULT '[]',          -- Platinum blocks inside a section: [{id, title, access, html}]
    live_block_ids text[] NOT NULL DEFAULT '{}',
    lenses         text[] NOT NULL DEFAULT '{}',
    as_of          timestamptz NOT NULL,
    sources        jsonb NOT NULL DEFAULT '[]',
    word_count     integer,
    writing        boolean NOT NULL DEFAULT false,      -- no text yet: shown as "being written"
    held           boolean NOT NULL DEFAULT false,      -- an error-level check holds this section
    reviewed_by    text,
    reviewed_at    timestamptz,
    is_current     boolean NOT NULL DEFAULT true,
    PRIMARY KEY (doc_id, view, section_key, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS doc_section_current ON doc_section (doc_id, view, section_key) WHERE is_current;

CREATE TABLE IF NOT EXISTS doc_change (
    change_id    bigserial PRIMARY KEY,
    doc_id       text NOT NULL REFERENCES doc ON DELETE CASCADE,
    happened_on  date NOT NULL,
    text_html    text NOT NULL,                         -- from stored numbers only (the pack's text_md, stored as the sample's sanitised HTML)
    kind         text NOT NULL,
    importance   smallint NOT NULL DEFAULT 2,           -- 1 = goes to the hub feed
    source       jsonb NOT NULL,
    held         boolean NOT NULL DEFAULT false,
    line_key     text NOT NULL,                         -- a hash of the line, so a reload never adds it twice
    published_at timestamptz,
    UNIQUE (doc_id, line_key)
);
CREATE INDEX IF NOT EXISTS doc_change_doc_idx ON doc_change (doc_id, happened_on DESC);
CREATE INDEX IF NOT EXISTS doc_change_importance_idx ON doc_change (importance, happened_on DESC);

CREATE TABLE IF NOT EXISTS doc_visit (
    member_id  uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,   -- a deleted account takes its visits with it
    doc_id     text NOT NULL REFERENCES doc ON DELETE CASCADE,
    last_seen  timestamptz NOT NULL,
    PRIMARY KEY (member_id, doc_id)
);
CREATE INDEX IF NOT EXISTS doc_visit_member_idx ON doc_visit (member_id, last_seen DESC);

CREATE TABLE IF NOT EXISTS doc_follow (
    member_id  uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doc_id     text NOT NULL REFERENCES doc ON DELETE CASCADE,
    source     text NOT NULL CHECK (source IN ('manual', 'holding')),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (member_id, doc_id)
);

CREATE TABLE IF NOT EXISTS check_result (
    id          bigserial PRIMARY KEY,
    doc_id      text NOT NULL REFERENCES doc ON DELETE CASCADE,
    view        text NOT NULL DEFAULT 'quick',
    section_key text,
    level       text NOT NULL CHECK (level IN ('error', 'warn')),
    rule        text NOT NULL,
    detail      text NOT NULL,
    run_at      timestamptz NOT NULL DEFAULT now(),
    resolved_by text,
    resolved_at timestamptz
);
CREATE INDEX IF NOT EXISTS check_result_doc_idx ON check_result (doc_id, run_at DESC);

CREATE TABLE IF NOT EXISTS ai_chunk (
    chunk_id      text PRIMARY KEY,                     -- 'B05#glance', 'A-B-...#ind', 'A-B-...:full#peer'
    doc_id        text NOT NULL REFERENCES doc ON DELETE CASCADE,
    view          text NOT NULL DEFAULT 'quick',
    section_key   text NOT NULL,
    access        text NOT NULL CHECK (access IN ('free', 'paid')),
    as_of         timestamptz NOT NULL,
    answer_line   text NOT NULL,
    text          text NOT NULL,
    table_rows    text[] NOT NULL DEFAULT '{}',
    sources       jsonb NOT NULL DEFAULT '[]',
    tokens_est    integer NOT NULL,
    page_version  integer NOT NULL                       -- equals the published doc_section version (checked by the loader)
);
CREATE INDEX IF NOT EXISTS ai_chunk_doc_idx ON ai_chunk (doc_id);

-- Every FinLit AI question asked from a doc, a section or the hub (spec 10.5), with where it was asked.
CREATE TABLE IF NOT EXISTS doc_question_log (
    id            bigserial PRIMARY KEY,
    asked_at      timestamptz NOT NULL DEFAULT now(),
    member_plan   text NOT NULL,
    question      text NOT NULL,
    routed_doc_id text,
    sections_used text[],
    asked_from    text                                   -- 'section:B05#glance', 'hub', 'company:HDFCBANK'
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc, doc_section, doc_change, doc_visit, doc_follow, check_result, ai_chunk, doc_question_log TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE doc_change_change_id_seq, check_result_id_seq, doc_question_log_id_seq TO finlit_api;
    END IF;
END
$$;
