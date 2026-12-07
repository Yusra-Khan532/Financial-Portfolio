-- Global Desk Part 3 (docs/WORLD.md, task #578): the news core tables. The official wire (world/wire.py, job world-wire) writes one row per item
-- into news_items and links it to Part 2's entities in news_item_entities; Part 4 (the media lane) writes its items into the same table and groups
-- items into news_stories. Only what a reader of the source's own list sees is kept: the headline, the address, the time and who published it;
-- never an item's body text.
--
-- Items are kept 180 days (world/wire.py prune), unless they lead or anchor a story.

-- One story per event, from one or many items (Part 4 fills it; Part 3 creates the table so the item can point at it from the start).
CREATE TABLE IF NOT EXISTS news_stories (
    id            bigserial   PRIMARY KEY,
    title         text        NOT NULL DEFAULT '',
    first_seen    timestamptz NOT NULL,
    last_seen     timestamptz NOT NULL,
    region        text,
    importance    real        NOT NULL DEFAULT 0,
    coverage      integer     NOT NULL DEFAULT 1 CHECK (coverage >= 0),
    version       integer     NOT NULL DEFAULT 1,
    status        text        NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'merged', 'hidden')),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS news_stories_recent ON news_stories (last_seen DESC);

-- One row per item. dedup_hash is the SHA-256 of the item's key (its canonical address, or the source's own number: "fr:2026-24712" for a Federal
-- Register document, "pib:2346368" for a PIB release), so the same item read twice, or from two lists of one publisher, is one row.
-- kind: official (a central bank, regulator, ministry or exchange), filing (a company's filing with a regulator), press-release (an issuer's
-- release through a wire), news (Part 4's media items). time_precision: minute, or day when the publisher gives a date only (the page then prints
-- the date alone). summary: FinLit's own one-line summary, only when the AI router (Part 23) gave one that passed its checks; summary_label says so.
CREATE TABLE IF NOT EXISTS news_items (
    id              bigserial   PRIMARY KEY,
    source_id       text        NOT NULL REFERENCES world_sources(id),
    dedup_hash      text        NOT NULL UNIQUE CHECK (dedup_hash ~ '^[0-9a-f]{64}$'),
    dedup_key       text        NOT NULL,
    url             text        NOT NULL CHECK (url ~ '^https?://'),
    title           text        NOT NULL CHECK (length(title) BETWEEN 1 AND 600),
    title_simhash   bigint      NOT NULL,
    published_at    timestamptz NOT NULL,
    time_precision  text        NOT NULL DEFAULT 'minute' CHECK (time_precision IN ('minute', 'day')),
    fetched_at      timestamptz NOT NULL DEFAULT now(),
    language        text        NOT NULL DEFAULT 'en',
    country         text,
    region          text,
    kind            text        NOT NULL CHECK (kind IN ('official', 'filing', 'press-release', 'news')),
    display_class   text        NOT NULL DEFAULT 'headline' CHECK (display_class IN ('headline', 'internal')),
    tip_flag        boolean     NOT NULL DEFAULT false,
    tip_reason      text,
    sentiment       real        CHECK (sentiment IS NULL OR sentiment BETWEEN -1 AND 1),
    story_id        bigint      REFERENCES news_stories(id) ON DELETE SET NULL,
    linked_at       timestamptz,
    summary         text,
    summary_label   text,
    summary_by      text,
    summary_at      timestamptz,
    summary_tries   smallint    NOT NULL DEFAULT 0,
    extra           jsonb       NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS news_items_recent ON news_items (published_at DESC);
CREATE INDEX IF NOT EXISTS news_items_source ON news_items (source_id, published_at DESC);
CREATE INDEX IF NOT EXISTS news_items_story ON news_items (story_id) WHERE story_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS news_items_kind ON news_items (kind, published_at DESC);

ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS lead_item bigint REFERENCES news_items(id) ON DELETE SET NULL;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS anchor_item bigint REFERENCES news_items(id) ON DELETE SET NULL;

-- Which entities (Part 2) an item names. method: exact, normalised or fuzzy (the matcher), or publisher (the source's own entity: the RBI's
-- release names the RBI). Ambiguous and unmatched names go to unresolved_mentions, never here.
CREATE TABLE IF NOT EXISTS news_item_entities (
    item_id     bigint      NOT NULL REFERENCES news_items(id) ON DELETE CASCADE,
    entity_id   text        NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    method      text        NOT NULL CHECK (method IN ('exact', 'normalised', 'fuzzy', 'publisher', 'model')),
    confidence  real        NOT NULL CHECK (confidence > 0 AND confidence <= 1),
    PRIMARY KEY (item_id, entity_id)
);
CREATE INDEX IF NOT EXISTS news_item_entities_entity ON news_item_entities (entity_id);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON news_items, news_stories, news_item_entities TO finlit_api;
    END IF;
END $$;
