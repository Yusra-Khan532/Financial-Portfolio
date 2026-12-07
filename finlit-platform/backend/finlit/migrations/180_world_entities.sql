-- Global Desk Part 2 (docs/WORLD.md, task #569): the entity dictionary, its aliases, the world drivers, the event types, and the log of names nothing
-- matched. The curated rows come from finlit/world/entity_data.py (written on every start, world/entities.py sync_seed); the listed companies, NSE
-- sectors, MCX commodities and indices are built from FinLit's own tables by the world-entities job (world/entities.py refresh); Wikidata's labels
-- and NSE's old names arrive through the same job. Editors add, approve and reject aliases and decide on logged mentions in Console > World names
-- (every action in the audit log). An alias an editor reviewed keeps its status through every rebuild.

-- Who or what a story can name. id: co:<NSE symbol>, xco:<slug> (listed abroad), cty:<ISO code>, cur:<ISO 4217>, cmd:<code>, cb:<slug>,
-- fac:<slug>, sec:<NSE code>, idx:<code>, per:<slug>, body:<slug>, place:<slug>. Rows are retired, never deleted.
CREATE TABLE IF NOT EXISTS entities (
    id              text        PRIMARY KEY,
    kind            text        NOT NULL CHECK (kind IN ('company', 'country', 'currency', 'commodity', 'central_bank', 'factor', 'sector', 'index',
                                                         'person', 'body', 'place')),
    name            text        NOT NULL,
    country         text,
    codes           jsonb       NOT NULL DEFAULT '{}'::jsonb,       -- nse, bse, isin, adr, mcx, iso2, iso4217, ask (FinLit AI's geography code) ...
    drivers         text[]      NOT NULL DEFAULT '{}',             -- world_drivers codes the entity belongs to
    wiki            text,                                           -- English Wikipedia title, to find the Wikidata id when no code does
    qid             text        CHECK (qid IS NULL OR qid ~ '^Q[0-9]+$'),
    qid_checked_at  timestamptz,                                    -- every way of finding the qid was tried (again after 30 days)
    qid_tries       smallint    NOT NULL DEFAULT 0,                 -- how many of those ways were tried since (world/wikidata.py choices)
    wikidata_at     timestamptz,                                    -- when Wikidata's labels were last read for it
    source          text        NOT NULL,
    status          text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS entities_kind ON entities (kind, status);
CREATE INDEX IF NOT EXISTS entities_qid ON entities (qid) WHERE qid IS NOT NULL;

-- Every way an entity is written. norm is the matching key (world/entities.py norm); context: words of which one must be in the text for the alias
-- to link ("@corp" / "@india" stand for the lists in entity_data.CUES); avoid: words that stop it. status: active (used by the matcher), candidate
-- (from Wikidata or a GDELT name, waiting for an editor), rejected (kept, so a rebuild does not bring it back).
CREATE TABLE IF NOT EXISTS entity_aliases (
    id              bigserial   PRIMARY KEY,
    entity_id       text        NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    alias           text        NOT NULL,
    norm            text        NOT NULL,
    lang            text        NOT NULL DEFAULT 'en',
    source          text        NOT NULL CHECK (source IN ('seed', 'companies', 'taxonomy', 'mcx', 'indices', 'exchange', 'wikidata', 'gdelt', 'editor')),
    confidence      real        NOT NULL DEFAULT 1.0 CHECK (confidence > 0 AND confidence <= 1),
    case_sensitive  boolean     NOT NULL DEFAULT false,
    context         text[]      NOT NULL DEFAULT '{}',
    avoid           text[]      NOT NULL DEFAULT '{}',
    status          text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'candidate', 'rejected')),
    note            text        NOT NULL DEFAULT '',
    created_by      uuid,
    reviewed_by     uuid,
    reviewed_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (entity_id, norm, lang)
);
CREATE INDEX IF NOT EXISTS entity_aliases_norm ON entity_aliases (norm) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS entity_aliases_status ON entity_aliases (status, source);

-- About 25 world drivers (Part 9 writes their library pages; Part 10 tags stories with them).
CREATE TABLE IF NOT EXISTS world_drivers (
    code        text        PRIMARY KEY CHECK (code ~ '^[a-z0-9][a-z0-9-]*$'),
    name        text        NOT NULL,
    family      text        NOT NULL,
    cadence     text        NOT NULL,
    what        text        NOT NULL,
    entities    text[]      NOT NULL DEFAULT '{}',
    terms       text[]      NOT NULL DEFAULT '{}',
    sort        integer     NOT NULL DEFAULT 100,
    status      text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- 40 to 80 event types: a crosswalk from CAMEO codes and ACLED event types, plus corporate, macro and market types.
CREATE TABLE IF NOT EXISTS event_types (
    code        text        PRIMARY KEY CHECK (code ~ '^[a-z0-9][a-z0-9-]*$'),
    name        text        NOT NULL,
    family      text        NOT NULL,
    cameo       text[]      NOT NULL DEFAULT '{}',
    acled       text[]      NOT NULL DEFAULT '{}',
    drivers     text[]      NOT NULL DEFAULT '{}',
    priority    boolean     NOT NULL DEFAULT false,
    sort        integer     NOT NULL DEFAULT 100,
    status      text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- Names an extractor saw that no entity matched, or that stayed ambiguous; any extractor may write (the matcher, GDELT, a named-entity model).
CREATE TABLE IF NOT EXISTS unresolved_mentions (
    id          bigserial   PRIMARY KEY,
    mention     text        NOT NULL,
    norm        text        NOT NULL,
    lang        text        NOT NULL DEFAULT 'en',
    reason      text        NOT NULL DEFAULT 'unmatched' CHECK (reason IN ('unmatched', 'ambiguous')),
    kind_hint   text,
    count       integer     NOT NULL DEFAULT 1,
    extractors  text[]      NOT NULL DEFAULT '{}',
    candidates  text[]      NOT NULL DEFAULT '{}',
    example     text        NOT NULL DEFAULT '',
    source_ref  text        NOT NULL DEFAULT '',
    first_seen  timestamptz NOT NULL DEFAULT now(),
    last_seen   timestamptz NOT NULL DEFAULT now(),
    status      text        NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'dismissed', 'linked')),
    entity_id   text        REFERENCES entities(id) ON DELETE SET NULL,
    decided_by  uuid,
    decided_at  timestamptz,
    note        text        NOT NULL DEFAULT '',
    UNIQUE (norm, lang)
);
CREATE INDEX IF NOT EXISTS unresolved_mentions_open ON unresolved_mentions (status, count DESC);

-- Small facts about the dictionary: the seed version, when it was last rebuilt, NSE's rename files as last read.
CREATE TABLE IF NOT EXISTS world_meta (
    key         text        PRIMARY KEY,
    value       text        NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON entities, world_drivers, event_types, world_meta TO finlit_api;
        GRANT SELECT, INSERT, UPDATE ON entity_aliases, unresolved_mentions TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE entity_aliases_id_seq, unresolved_mentions_id_seq TO finlit_api;
    END IF;
END $$;
