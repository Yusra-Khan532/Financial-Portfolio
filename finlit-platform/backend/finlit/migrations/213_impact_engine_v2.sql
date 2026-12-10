-- Global Desk Part 15 (docs/WORLD.md, task #643; D97 to D104): the impact engine v2. Event typing instead of keyword tags, entity linking limited
-- to Part 2's candidates, an importance gate, and evidenced sector and company cards for the stories that pass it. Number 213, as the coordinator
-- assigned on 10 Dec 2026: 204 to 208 are taken (204 Part 12, 205 Part 13b, 206 Part 14b, 207 Part 7, 208 FinLit AI's advice refusals on main),
-- 209 and 210 are used on open branches (task #621), 211 is Part 11's, 212 is held for Part 17 and 220 is on main.
--
-- story_events: one row per story, rewritten by the world-classify job when the story's version or the engine's version changes. The event type
-- (Part 2's taxonomy, event_types.code, or 'none'), who decided it (FinLit's rules, the AI router's classify task, or the rules alone while the
-- router could not be asked), the entities kept (only ids Part 2's matcher offered for the story's headlines; any other id a model returned is
-- dropped and kept in `dropped` for the Console), split into actors, places and subjects; the factor series (Part 14's keys) the event moves;
-- the magnitude (a figure as the headline writes it, and the factor's own last move in standard deviations, from SQL); whether it was scheduled;
-- novelty (new, a follow-up of a story of the same type and names in the last 72 hours, or a preview); India relevance; and the importance gate's
-- verdict with its reasons.
CREATE TABLE IF NOT EXISTS story_events (
    story_id        bigint      PRIMARY KEY REFERENCES news_stories(id) ON DELETE CASCADE,
    story_version   integer     NOT NULL,
    engine_version  text        NOT NULL,
    method          text        NOT NULL CHECK (method IN ('rules', 'router', 'rules-only')),
    provider        text,
    prompt_hash     text        CHECK (prompt_hash IS NULL OR prompt_hash ~ '^[0-9a-f]{16}$'),
    event_type      text        NOT NULL CHECK (event_type ~ '^[a-z0-9-]{2,40}$'),
    family          text        NOT NULL DEFAULT '',
    confidence      text        NOT NULL DEFAULT 'low' CHECK (confidence IN ('high', 'medium', 'low')),
    actors          text[]      NOT NULL DEFAULT '{}',
    places          text[]      NOT NULL DEFAULT '{}',
    subjects        text[]      NOT NULL DEFAULT '{}',
    dropped         text[]      NOT NULL DEFAULT '{}',
    factors         text[]      NOT NULL DEFAULT '{}',
    magnitude       jsonb       NOT NULL DEFAULT '{}'::jsonb,
    scheduled       boolean     NOT NULL DEFAULT false,
    novelty         text        NOT NULL DEFAULT 'new' CHECK (novelty IN ('new', 'follow-up', 'preview')),
    india           boolean     NOT NULL DEFAULT false,
    relevance       real        NOT NULL DEFAULT 0 CHECK (relevance BETWEEN 0 AND 1),
    gated           boolean     NOT NULL DEFAULT false,
    top_tier        boolean     NOT NULL DEFAULT false,
    gate            jsonb       NOT NULL DEFAULT '{}'::jsonb,
    tries           smallint    NOT NULL DEFAULT 0,
    classified_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS story_events_recent ON story_events (classified_at DESC);
CREATE INDEX IF NOT EXISTS story_events_type ON story_events (event_type, classified_at DESC);
CREATE INDEX IF NOT EXISTS story_events_gated ON story_events (classified_at DESC) WHERE gated;

-- impact_cards: the audit table of every v2 card the engine wrote (D100). The engine version, the provider that answered (or NULL for a card that
-- fell back before any answer), the prompt's hash, the evidence ids offered and the evidence as SQL gave it (every figure on the card comes from
-- here, never from the model's text), the model's answer as checked, the card as built, the wording linter's result, the confidence tier and the
-- criteria it met, and the status:
--   published     a card shown as "AI-assisted · not reviewed"
--   review        a card for a top-tier event, waiting for an administrator (readers see the v1 card until it is approved)
--   approved      reviewed and approved: shown as "AI-assisted · reviewed"
--   rejected      reviewed and rejected, with the reason (readers see the v1 card)
--   insufficient  no claim survived the checks (uncited, a sign against the rule, a figure in the text, the router's facts-only floor): the
--                 reader sees "Insufficient evidence" above the v1 card
--   lint_failed   the linter found advice words in the built card (never shown)
-- A trigger keeps the record: only the review fields can change after a row is written, and a row is removed only by the 400-day retention.
CREATE TABLE IF NOT EXISTS impact_cards (
    id              bigserial   PRIMARY KEY,
    story_id        bigint      NOT NULL REFERENCES news_stories(id) ON DELETE CASCADE,
    story_version   integer     NOT NULL,
    engine_version  text        NOT NULL,
    provider        text,
    prompt_hash     text        NOT NULL CHECK (prompt_hash ~ '^[0-9a-f]{16}$'),
    evidence_ids    text[]      NOT NULL DEFAULT '{}',
    evidence        jsonb       NOT NULL DEFAULT '[]'::jsonb,
    answer          jsonb,
    output          jsonb       NOT NULL,
    lint            jsonb       NOT NULL DEFAULT '{}'::jsonb,
    lint_ok         boolean     NOT NULL,
    tier            text        CHECK (tier IS NULL OR tier IN ('high', 'medium', 'low')),
    top_tier        boolean     NOT NULL DEFAULT false,
    status          text        NOT NULL CHECK (status IN ('published', 'review', 'approved', 'rejected', 'insufficient', 'lint_failed')),
    reason          text        NOT NULL DEFAULT '',
    reviewer        text,
    reviewer_id     uuid,
    reviewed_at     timestamptz,
    review_reason   text        NOT NULL DEFAULT '',
    calls           smallint    NOT NULL DEFAULT 0,
    tokens          jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (story_id, story_version, engine_version, prompt_hash),
    CHECK (status <> 'rejected' OR length(review_reason) >= 4),
    CHECK (status NOT IN ('approved', 'rejected') OR (reviewer IS NOT NULL AND reviewed_at IS NOT NULL)),
    CHECK (status NOT IN ('published', 'review', 'approved') OR lint_ok)
);
CREATE INDEX IF NOT EXISTS impact_cards_story ON impact_cards (story_id, created_at DESC);
CREATE INDEX IF NOT EXISTS impact_cards_queue ON impact_cards (created_at) WHERE status = 'review';
CREATE INDEX IF NOT EXISTS impact_cards_recent ON impact_cards (created_at DESC);

CREATE OR REPLACE FUNCTION impact_cards_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.created_at < now() - interval '400 days' THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'impact_cards is an audit table: a card is removed only after 400 days';
    END IF;
    IF (NEW.id, NEW.story_id, NEW.story_version, NEW.engine_version, NEW.provider, NEW.prompt_hash, NEW.evidence_ids, NEW.evidence, NEW.answer,
        NEW.output, NEW.lint, NEW.lint_ok, NEW.tier, NEW.top_tier, NEW.reason, NEW.calls, NEW.tokens, NEW.created_at)
       IS DISTINCT FROM
       (OLD.id, OLD.story_id, OLD.story_version, OLD.engine_version, OLD.provider, OLD.prompt_hash, OLD.evidence_ids, OLD.evidence, OLD.answer,
        OLD.output, OLD.lint, OLD.lint_ok, OLD.tier, OLD.top_tier, OLD.reason, OLD.calls, OLD.tokens, OLD.created_at) THEN
        RAISE EXCEPTION 'impact_cards is an audit table: only the review fields change after a card is written';
    END IF;
    IF OLD.status <> 'review' OR NEW.status NOT IN ('approved', 'rejected') THEN
        RAISE EXCEPTION 'impact_cards: only a card waiting for review is approved or rejected, once';
    END IF;
    RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS impact_cards_audit ON impact_cards;
CREATE TRIGGER impact_cards_audit BEFORE UPDATE OR DELETE ON impact_cards FOR EACH ROW EXECUTE FUNCTION impact_cards_guard();

-- world_classify_runs: each run of the world-classify job (status ok, or waiting when the AI part could not run: the kill switch, the day's call
-- cap, no provider ready), with what it did, kept 90 days.
CREATE TABLE IF NOT EXISTS world_classify_runs (
    id            bigserial   PRIMARY KEY,
    run_at        timestamptz NOT NULL DEFAULT now(),
    status        text        NOT NULL CHECK (status IN ('ok', 'waiting', 'failed')),
    waiting       text        NOT NULL DEFAULT '',
    engine        text        NOT NULL,
    stories       integer     NOT NULL DEFAULT 0,
    by_rules      integer     NOT NULL DEFAULT 0,
    by_router     integer     NOT NULL DEFAULT 0,
    rules_only    integer     NOT NULL DEFAULT 0,
    dropped_ids   integer     NOT NULL DEFAULT 0,
    gated         integer     NOT NULL DEFAULT 0,
    cards         jsonb       NOT NULL DEFAULT '{}'::jsonb,
    calls         jsonb       NOT NULL DEFAULT '{}'::jsonb,
    tokens        jsonb       NOT NULL DEFAULT '{}'::jsonb,
    ms            integer     NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS world_classify_runs_at ON world_classify_runs (run_at DESC);

-- The AI router's new task (Part 23's table, edited in Console > AI quotas): impact_card, the gated reasoning. Each row that writes story cards
-- (the "card" task) serves it in the same place; a row's existing places are never changed.
UPDATE ai_providers SET priorities = priorities || jsonb_build_object('impact_card', priorities -> 'card')
WHERE priorities ? 'card' AND NOT priorities ? 'impact_card';

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON story_events, impact_cards, world_classify_runs TO finlit_api;
        GRANT UPDATE (status, reviewer, reviewer_id, reviewed_at, review_reason) ON impact_cards TO finlit_api;
    END IF;
END $$;
