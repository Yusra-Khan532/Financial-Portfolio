-- Global Desk Part 4 (docs/WORLD.md, task #587; D53 to D56): the media lane, the advice filter and story clustering, on Part 3's news core
-- tables (migration 189).
--
-- The media lane (world/media.py, job world-news; and Part 5's world-gdelt job, which hands over the GDELT rows it already streams) writes media
-- items into news_items with kind 'media': the headline, the address, the time and the outlet, never an article's text. The clusterer
-- (world/cluster.py, job world-cluster) groups items into news_stories: one story per event, its lead item, its official anchor where an official
-- item is in it, how many items and outlets carry it, when it was first and last seen, and how many tip or brokerage-call headlines it holds.

-- 'media' joins the kinds (Part 3 reserved 'news' for Part 4; the lane's items are named for what they are: media coverage, kept apart from the
-- official wire's kinds). The check is replaced, never weakened: every earlier kind stays.
ALTER TABLE news_items DROP CONSTRAINT IF EXISTS news_items_kind_check;
ALTER TABLE news_items ADD CONSTRAINT news_items_kind_check CHECK (kind IN ('official', 'filing', 'press-release', 'news', 'media'));

-- outlet: the publisher's name for an item found through an aggregator (Google News names it; for a GDELT row, the outlet list in
-- world/media_data.py names its web domain); for a publisher's own feed, the register's name. outlet_domain: the registrable web domain of the
-- item's address (the outlet count of a story counts these). translated: found through machine translation (GDELT's translingual file); the
-- headline is the publisher's own, in `language`, and the page labels it. title_norm: the headline's words as the clusterer compares them.
-- cluster_how / cluster_score: which step put the item in its story and how close it was (near-duplicate, entities, embedding, anchor, first).
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS outlet        text;
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS outlet_domain text;
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS translated    boolean NOT NULL DEFAULT false;
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS title_norm    text;
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS clustered_at  timestamptz;
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS cluster_how   text CHECK (cluster_how IS NULL OR cluster_how IN ('first', 'near-duplicate', 'entities', 'embedding', 'anchor'));
ALTER TABLE news_items ADD COLUMN IF NOT EXISTS cluster_score real;
CREATE INDEX IF NOT EXISTS news_items_unclustered ON news_items (published_at) WHERE clustered_at IS NULL;
CREATE INDEX IF NOT EXISTS news_items_outlet_title ON news_items (outlet_domain, title_norm) WHERE kind = 'media';
CREATE INDEX IF NOT EXISTS news_items_tips ON news_items (published_at DESC) WHERE tip_flag;

-- The story's own figures, kept by the clusterer. coverage (Part 3) is the number of items shown; outlets the distinct outlets among them;
-- hidden_tips the tip or brokerage-call headlines that joined it and are never shown; official whether an official item anchors it.
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS outlets       integer NOT NULL DEFAULT 1 CHECK (outlets >= 0);
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS hidden_tips   integer NOT NULL DEFAULT 0 CHECK (hidden_tips >= 0);
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS official      boolean NOT NULL DEFAULT false;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS entities      text[]  NOT NULL DEFAULT '{}';
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS languages     text[]  NOT NULL DEFAULT '{}';
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary       text;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary_label text;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary_by    text;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary_at    timestamptz;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary_version integer;
ALTER TABLE news_stories ADD COLUMN IF NOT EXISTS summary_tries smallint NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS news_stories_open ON news_stories (last_seen DESC) WHERE status = 'open';

-- One vector per item for the clusterer's third step (world/embed.py: a small sentence-embedding model run on the server). Kept only while the
-- item can still join a story (the clusterer removes vectors older than 4 days).
CREATE TABLE IF NOT EXISTS news_item_vectors (
    item_id   bigint      PRIMARY KEY REFERENCES news_items(id) ON DELETE CASCADE,
    model     text        NOT NULL,
    vec       real[]      NOT NULL,
    at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS news_item_vectors_at ON news_item_vectors (at);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON news_item_vectors TO finlit_api;
    END IF;
END $$;
