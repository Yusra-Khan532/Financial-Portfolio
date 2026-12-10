-- Global Desk Part 12 (docs/WORLD.md, task #637; D77 to D80): the quality harness. Three tables.
--
-- world_gold_labels: the team's own labels on the desk's gold set (finlit/world/gold_set.txt, versioned in the code). The file holds the first
-- label of every story and who wrote it; a person adds a second label in Console > World health > Gold set, without seeing the first, and the
-- agreement between the two is worked out from these rows (finlit/world/gold.py). One row per gold-set version, story, part and person; a person
-- who labels the same story again replaces their own row. value: the driver codes or entity ids (any order), or {yes} / {no} for India relevance.
CREATE TABLE IF NOT EXISTS world_gold_labels (
    id           bigserial   PRIMARY KEY,
    gold_version text        NOT NULL,
    story_id     text        NOT NULL CHECK (story_id ~ '^g[0-9]{3,5}$'),
    field        text        NOT NULL CHECK (field IN ('drivers', 'entities', 'india')),
    value        text[]      NOT NULL DEFAULT '{}',
    labeller_id  uuid        NOT NULL,
    labeller     text        NOT NULL,
    note         text        NOT NULL DEFAULT '',
    labelled_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (gold_version, story_id, field, labeller_id)
);
CREATE INDEX IF NOT EXISTS world_gold_labels_story ON world_gold_labels (gold_version, story_id);

-- world_gold_runs: each scoring of the gold set against the rules and the entity dictionary the server holds (the nightly world-gold job, or
-- an administrator's "Score now"). metrics: per part, the counts and the figures (tp, fp, fn, precision, recall, n); floors: the floors in force;
-- below: the floors it fell under (empty when none); misses: a short list of the stories it got wrong, for the Console.
CREATE TABLE IF NOT EXISTS world_gold_runs (
    id               bigserial   PRIMARY KEY,
    run_at           timestamptz NOT NULL DEFAULT now(),
    gold_version     text        NOT NULL,
    rules_version    text        NOT NULL,
    taxonomy_version text        NOT NULL,
    dictionary       integer     NOT NULL DEFAULT 0,
    stories          integer     NOT NULL,
    metrics          jsonb       NOT NULL,
    floors           jsonb       NOT NULL,
    below            text[]      NOT NULL DEFAULT '{}',
    misses           jsonb       NOT NULL DEFAULT '[]'::jsonb,
    seconds          real,
    started_by       text        NOT NULL DEFAULT 'job'
);
CREATE INDEX IF NOT EXISTS world_gold_runs_at ON world_gold_runs (run_at DESC);

-- world_corrections: the desk's corrections log. What was wrong, what changed, when it was wrong and when it was corrected, by whom, and the story
-- or item it concerns. Administrators add entries in Console > World health; the public reads them on /world/methodology. An entry is never edited
-- or deleted (a trigger refuses it): a mistake in an entry is put right by a new entry, and an entry added in error is withdrawn (withdrawn_at, the
-- reason and who), which takes it off the public page and keeps it in the Console.
CREATE TABLE IF NOT EXISTS world_corrections (
    id               bigserial   PRIMARY KEY,
    created_at       timestamptz NOT NULL DEFAULT now(),
    wrong_since      timestamptz,
    what_wrong       text        NOT NULL CHECK (length(what_wrong) BETWEEN 8 AND 600),
    what_changed     text        NOT NULL CHECK (length(what_changed) BETWEEN 8 AND 600),
    concerns_kind    text        NOT NULL CHECK (concerns_kind IN ('story', 'item', 'driver', 'rule', 'gauge', 'calendar', 'market', 'source', 'page', 'other')),
    concerns_ref     text        NOT NULL DEFAULT '' CHECK (length(concerns_ref) <= 120),
    concerns_url     text        NOT NULL DEFAULT '' CHECK (concerns_url = '' OR concerns_url ~ '^(https://|/)'),
    by_user          uuid,
    by_name          text        NOT NULL CHECK (length(by_name) BETWEEN 2 AND 80),
    withdrawn_at     timestamptz,
    withdrawn_reason text        NOT NULL DEFAULT '',
    withdrawn_by     uuid
);
CREATE INDEX IF NOT EXISTS world_corrections_at ON world_corrections (created_at DESC);

CREATE OR REPLACE FUNCTION world_corrections_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'world_corrections is a log: an entry is never deleted (withdraw it instead)';
    END IF;
    IF OLD.withdrawn_at IS NOT NULL THEN
        RAISE EXCEPTION 'world_corrections: entry % is already withdrawn', OLD.id;
    END IF;
    IF (NEW.created_at, NEW.wrong_since, NEW.what_wrong, NEW.what_changed, NEW.concerns_kind, NEW.concerns_ref, NEW.concerns_url, NEW.by_user, NEW.by_name)
       IS DISTINCT FROM (OLD.created_at, OLD.wrong_since, OLD.what_wrong, OLD.what_changed, OLD.concerns_kind, OLD.concerns_ref, OLD.concerns_url, OLD.by_user, OLD.by_name) THEN
        RAISE EXCEPTION 'world_corrections is a log: an entry is never edited (add a new entry)';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS world_corrections_guard ON world_corrections;
CREATE TRIGGER world_corrections_guard BEFORE UPDATE OR DELETE ON world_corrections FOR EACH ROW EXECUTE FUNCTION world_corrections_guard();

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_gold_labels, world_corrections TO finlit_api;
        GRANT SELECT, INSERT ON world_gold_runs TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE world_gold_labels_id_seq, world_corrections_id_seq, world_gold_runs_id_seq TO finlit_api;
    END IF;
END $$;
