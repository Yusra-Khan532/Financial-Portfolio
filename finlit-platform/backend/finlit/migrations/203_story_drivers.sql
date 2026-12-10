-- Global Desk Part 10 (docs/WORLD.md, task #592; D73 to D76): story impact cards v1, rule-based. The `world-tag` job (world/impact.py) reads each
-- story's reports with the rules of world/tag_data.py and writes which world drivers the story is about, and why, into story_drivers; the impact
-- route (GET /api/world/stories/{id}/impact) shows each matched driver with the channel rules of Part 9 (migration 190) under it.
--
-- One row per story and driver. method: the strongest evidence (keyword, entity, provider or gdelt-theme); methods: every kind that matched;
-- terms: the headline phrases; entities: the names (Part 2's entity ids); themes: GDELT theme codes; providers: the register ids whose own topic
-- matched; score: 0 to 1 (the card shows a driver at 0.6 or more); items: the reports that matched; rule_version: the rules that read it;
-- story_version: the story's version when it was read. A story is read again when its version moves on or the rules change
-- (news_stories.tagged_version, tagged_rules, tagged_at).

CREATE TABLE IF NOT EXISTS story_drivers (
    story_id      bigint      NOT NULL REFERENCES news_stories(id) ON DELETE CASCADE,
    driver        text        NOT NULL,
    method        text        NOT NULL CHECK (method IN ('keyword', 'entity', 'provider', 'gdelt-theme')),
    methods       text[]      NOT NULL DEFAULT '{}',
    terms         text[]      NOT NULL DEFAULT '{}',
    entities      text[]      NOT NULL DEFAULT '{}',
    themes        text[]      NOT NULL DEFAULT '{}',
    providers     text[]      NOT NULL DEFAULT '{}',
    score         real        NOT NULL CHECK (score >= 0 AND score <= 1),
    items         integer     NOT NULL DEFAULT 0 CHECK (items >= 0),
    rule_version  text        NOT NULL,
    story_version integer     NOT NULL,
    tagged_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (story_id, driver)
);
CREATE INDEX IF NOT EXISTS story_drivers_driver ON story_drivers (driver, score DESC);

ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS tagged_version integer;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS tagged_rules   text;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS tagged_at      timestamptz;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON story_drivers TO finlit_api;
    END IF;
END $$;
