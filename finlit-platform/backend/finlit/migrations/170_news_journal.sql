-- Task #535 (5 Dec 2026): the FinLit News Journal. World and market news posts written by the FinLit team (content creation), shown on
-- /news/journal beside the live exchange feed. Written and published by administrators in Console > News journal; never written by a model and
-- never seeded: a post is shown only once a person publishes it, and it can be published only with at least one dated source (finlit/newsjournal.py).
-- Not the Trading Lab's trading journal (table lab_journal, migration 145): a different feature with its own table.
CREATE TABLE IF NOT EXISTS news_journal_posts (
    id            bigserial PRIMARY KEY,
    slug          text NOT NULL UNIQUE,                   -- the address: /news/journal/<slug>; fixed once the post has been published, so links keep working
    title         text NOT NULL,
    summary       text NOT NULL DEFAULT '',               -- the standfirst shown on the card and as the page description
    body          text NOT NULL DEFAULT '',               -- Markdown, rendered on the server through an escape-first renderer (no raw HTML)
    region        text NOT NULL DEFAULT 'Global',         -- India, Global, Americas, Europe, Asia-Pacific, Middle East & Africa
    tags          jsonb NOT NULL DEFAULT '[]'::jsonb,     -- ["Rates", "Oil", ...], short words, at most 6
    sources       jsonb NOT NULL DEFAULT '[]'::jsonb,     -- [{"title", "url", "publisher", "date"}]: at least one with an https address and a date to publish
    author        text NOT NULL DEFAULT '',               -- the writer's name as shown under the title
    status        text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published')),
    published_at  timestamptz,                            -- the first time it was published; kept if it is taken down and put back
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    created_by    text,
    updated_by    text
);
CREATE INDEX IF NOT EXISTS news_journal_posts_published ON news_journal_posts (status, published_at DESC, id DESC);
