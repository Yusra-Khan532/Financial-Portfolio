-- Task #621 part F (pack 02, "Basket change log and alerts", 8 Dec 2026): what changed in each saved Query builder basket (query_baskets, 055) after
-- every close, and the member's alert on it. Written by the `basket-changes` job (finlit/screener/basket_log.py; docs/JOBS.md), read by
-- /api/screener/baskets/{id}/changes, /seen and /alerts (finlit/screener/qapi.py). The page shows it behind the switch p1_baskets_log (198), which this
-- migration leaves OFF: RELEASE.md (pack 00) starts the diff job on day 0 with the switch off, so the log is not empty when the tabs are switched on.
--
-- basket_runs     one row a basket a trade date the job ran on: how many companies matched, how many joined and left, what kind of run it was
--                 ('start' the first run after the basket was saved, 'run' a run compared with the one before, 'rules' the first run after the member
--                 changed the query: a new start, nothing compared; 'locked' / 'invalid' the query could not run for the owner's plan), a fingerprint of
--                 the query (qsig) and, on the newest run only, every company's clause states (states: zlib JSON) so the next run can name which rule
--                 flipped. Kept 12 months, never back-filled.
-- basket_members  the companies in the basket's newest run (the "today's run" of the pack's contract); symbol is the site's key, isin when known.
-- basket_changes  each company that joined or left at a run, with every clause whose truth flipped and today's value:
--                 rules = [{"field": "pe", "op": "<", "limit": 15, "value": 15.4, "text": "P/E rose to 15.4 (rule: P/E < 15)"}]. Kept 12 months.
-- basket_seen     when the member last opened the Changes tab (unseen_changes on the list counts the changes after it).
-- basket_alerts   the member's alert on the basket: on_change (tell me when companies join or leave), where_to ('bell_email' | 'bell'), and the
--                 contract's two optional triggers size_delta (the basket's size moved by at least this many companies at one run) and drift_pts
--                 (a member's share of an equal-weight basket started on drift_from moved more than this many points from 1/N; drift_base holds
--                 the start closes). last_sent: at most one alert a day. An alert that is on counts as one of the plan's alerts (alertengine.ALERT_LIMITS).
CREATE TABLE IF NOT EXISTS basket_runs (
    basket_id  uuid        NOT NULL REFERENCES query_baskets(id) ON DELETE CASCADE,
    trade_date date        NOT NULL,
    kind       text        NOT NULL CHECK (kind IN ('start', 'run', 'rules', 'locked', 'invalid')),
    count      integer,
    joined     integer     NOT NULL DEFAULT 0,
    left_n     integer     NOT NULL DEFAULT 0,
    qsig       text        NOT NULL DEFAULT '',
    states     bytea,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (basket_id, trade_date)
);
CREATE INDEX IF NOT EXISTS basket_runs_date_idx ON basket_runs (trade_date);

CREATE TABLE IF NOT EXISTS basket_members (
    basket_id  uuid NOT NULL REFERENCES query_baskets(id) ON DELETE CASCADE,
    trade_date date NOT NULL,
    symbol     text NOT NULL,
    isin       text,
    PRIMARY KEY (basket_id, symbol)
);

CREATE TABLE IF NOT EXISTS basket_changes (
    id         bigserial   PRIMARY KEY,
    basket_id  uuid        NOT NULL REFERENCES query_baskets(id) ON DELETE CASCADE,
    trade_date date        NOT NULL,
    symbol     text        NOT NULL,
    isin       text,
    name       text        NOT NULL DEFAULT '',
    kind       text        NOT NULL CHECK (kind IN ('joined', 'left')),
    rules      jsonb       NOT NULL DEFAULT '[]'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (basket_id, trade_date, symbol)
);
CREATE INDEX IF NOT EXISTS basket_changes_basket_idx ON basket_changes (basket_id, trade_date DESC);
CREATE INDEX IF NOT EXISTS basket_changes_date_idx ON basket_changes (trade_date);

CREATE TABLE IF NOT EXISTS basket_seen (
    basket_id uuid        NOT NULL REFERENCES query_baskets(id) ON DELETE CASCADE,
    user_id   uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    seen_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (basket_id, user_id)
);

CREATE TABLE IF NOT EXISTS basket_alerts (
    basket_id  uuid        PRIMARY KEY REFERENCES query_baskets(id) ON DELETE CASCADE,
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    on_change  boolean     NOT NULL DEFAULT false,
    where_to   text        NOT NULL DEFAULT 'bell_email' CHECK (where_to IN ('bell_email', 'bell')),
    size_delta integer     CHECK (size_delta IS NULL OR size_delta BETWEEN 1 AND 10000),
    drift_pts  numeric     CHECK (drift_pts IS NULL OR (drift_pts > 0 AND drift_pts <= 100)),
    drift_from date,
    drift_base jsonb,
    last_sent  date,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS basket_alerts_user_idx ON basket_alerts (user_id);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON basket_runs, basket_members, basket_changes, basket_seen, basket_alerts TO finlit_api;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO finlit_api;
    END IF;
END
$$;
