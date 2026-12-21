-- FinLit AI plan A6 (task #825): central government schemes from official sources (finlit/schemes.py). The outlay and the period come only
-- from a Press Information Bureau release that states them, with that release as the source. Nothing is pruned: a few hundred rows a year.
CREATE TABLE IF NOT EXISTS gov_schemes (
    key            text PRIMARY KEY,
    name           text NOT NULL,
    ministry       text NOT NULL,
    what           text NOT NULL,
    industries     text[] NOT NULL DEFAULT '{}',        -- NSE basic industries (finlit/data/nse_classification.json)
    outlay_cr      numeric,                             -- only from a release that states it
    outlay_source  jsonb,                               -- {title, url, date, by}
    period         text,
    period_source  jsonb,
    origin         text NOT NULL DEFAULT 'list' CHECK (origin IN ('list', 'release')),
    added_at       timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS gov_scheme_releases (           -- each PIB release that names a scheme (title, date and link copied: the wire prunes after 180 days)
    scheme_key     text NOT NULL REFERENCES gov_schemes(key),
    news_item_id   bigint NOT NULL,
    published_at   timestamptz NOT NULL,
    title          text NOT NULL,
    url            text NOT NULL,
    outlay_cr      numeric,
    period         text,
    PRIMARY KEY (scheme_key, news_item_id)
);
CREATE INDEX IF NOT EXISTS gov_scheme_releases_at_idx ON gov_scheme_releases (scheme_key, published_at DESC);
CREATE TABLE IF NOT EXISTS gov_scheme_candidates (         -- a release announcing a scheme not in the list, for a person to add
    news_item_id   bigint PRIMARY KEY,
    published_at   timestamptz NOT NULL,
    title          text NOT NULL,
    url            text NOT NULL,
    outlay_cr      numeric,
    status         text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'added', 'not_a_scheme')),
    seen_at        timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS gov_scheme_state (
    key    text PRIMARY KEY,
    value  text NOT NULL,
    at     timestamptz NOT NULL DEFAULT now()
);
