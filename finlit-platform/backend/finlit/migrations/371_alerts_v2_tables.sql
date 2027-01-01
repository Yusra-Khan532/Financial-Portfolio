-- Task #958 (Alerts), step 2: the tables of the developer pack (3-spec/database.sql), with the types of this database: members are uuid, and a name is kept
-- as its kind and FinLit's own code (share and ETF symbol, fund scheme code, index code) beside the ISIN, because shares, watchlists and filings are keyed
-- by symbol here and not every share has an ISIN in our lists. Nothing that exists is changed: the old table `alerts` stays as it is.
-- Undo: finlit/alerts2/undo.sql (tested in tests/test_alerts_v2_958.py). Size: see docs/STORAGE.md.

CREATE TABLE IF NOT EXISTS alert_rules (                       -- alerts the member added
    id            bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target        text        NOT NULL CHECK (target IN ('all_stocks', 'all_funds', 'one')),
    kind          text        CHECK (kind IN ('stock', 'fund', 'etf', 'index')),
    code          text,                                        -- FinLit's own code of the name
    isin          text,                                        -- when our lists have one; an index has none
    alert         text        NOT NULL,                        -- id from alerts.json, ready_made
    value         numeric(14, 2),
    frequency     text        NOT NULL,
    channel       text        NOT NULL CHECK (channel IN ('whatsapp', 'dashboard')),
    status        text        NOT NULL DEFAULT 'on' CHECK (status IN ('on', 'off', 'sent')),
    note          text,                                        -- a note carried over from the old alert
    push          boolean     NOT NULL DEFAULT false,          -- the old alert also showed in the browser: kept
    old_id        uuid        UNIQUE,                          -- the row of `alerts` it was copied from
    last_sent_at  timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    deleted_at    timestamptz,                                 -- kept 30 days, so Undo and Sent still work
    CHECK ((target = 'one') = (kind IS NOT NULL AND code IS NOT NULL))
);
-- the same alert cannot be on twice
CREATE UNIQUE INDEX IF NOT EXISTS alert_rules_no_copy ON alert_rules (user_id, target, coalesce(kind, ''), coalesce(code, ''), alert, coalesce(value, -1))
    WHERE status = 'on' AND deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS alert_rules_check ON alert_rules (alert, kind, code) WHERE status = 'on' AND deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS alert_rules_member ON alert_rules (user_id);

CREATE TABLE IF NOT EXISTS alert_rule_state (                  -- where each name of a rule stood at the last check, so a crossing is seen once
    rule_id       bigint      NOT NULL REFERENCES alert_rules(id) ON DELETE CASCADE,
    kind          text        NOT NULL,
    code          text        NOT NULL,
    armed         boolean     NOT NULL DEFAULT true,           -- false while the condition is still true, so it cannot fire twice
    last_value    numeric(18, 4),
    last_fired_at timestamptz,
    checked_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (rule_id, kind, code)
);

CREATE TABLE IF NOT EXISTS alert_automatic (                   -- only the changes a member makes; no row means the default of alerts.json
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    alert      text        NOT NULL,
    frequency  text        NOT NULL,
    channel    text        NOT NULL CHECK (channel IN ('whatsapp', 'dashboard')),
    is_on      boolean     NOT NULL DEFAULT true,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, alert)
);

CREATE TABLE IF NOT EXISTS alert_settings (
    user_id      uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    quiet_from   time DEFAULT '20:00',                         -- null means no quiet hours
    quiet_to     time DEFAULT '08:00',
    weekly_at    text NOT NULL DEFAULT 'sat_0900' CHECK (weekly_at IN ('fri_1900', 'sat_0900', 'sun_1800')),
    paused_from  timestamptz,
    paused_until timestamptz,                                  -- 'infinity' means until the member turns it on
    community_tapped_at timestamptz
);

CREATE TABLE IF NOT EXISTS whatsapp_contacts (
    user_id         uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    phone_enc       text        NOT NULL,                      -- the number, encrypted with the server's key
    phone_hash      text        NOT NULL,                      -- a keyed hash, to find the account of a number without reading it
    phone_end       text        NOT NULL,                      -- the last 4 digits, the only part ever shown
    confirmed_at    timestamptz,
    agreed_text     text        NOT NULL,                      -- the exact words the member agreed to
    agreed_at       timestamptz NOT NULL,
    stopped_at      timestamptz,
    code_hash       text,
    code_expires_at timestamptz,
    code_tries      integer     NOT NULL DEFAULT 0,
    meta_user       text,                                      -- Meta's own id of the person: a STOP can come without the number
    changed_at      timestamptz,                               -- the last confirmation, STOP or START, by Meta's clock: an older event that comes late changes nothing
    told_at         timestamptz                                -- the last "This number only sends alerts" answer: at most once a day
);
-- one number belongs to one account; only a confirmed number holds it, so nobody can block a number by typing it
CREATE UNIQUE INDEX IF NOT EXISTS whatsapp_contacts_number ON whatsapp_contacts (phone_hash) WHERE confirmed_at IS NOT NULL;

CREATE TABLE IF NOT EXISTS alert_events (                      -- Sent alerts. Written first, before anything is sent
    id              bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rule_id         bigint      REFERENCES alert_rules(id) ON DELETE SET NULL,
    alert           text        NOT NULL,
    kind            text,
    code            text,
    isin            text,
    title           text        NOT NULL,
    body            text        NOT NULL,
    link            text,
    facts           jsonb       NOT NULL DEFAULT '{}',         -- the figures of the message, for the WhatsApp template
    channel         text        NOT NULL DEFAULT 'dashboard' CHECK (channel IN ('whatsapp', 'dashboard')),
    dedupe_key      text        NOT NULL,                      -- for example rule:12:INFY:2026-12-24
    notification_id bigint,                                    -- its row in the bell
    read_at         timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS alert_events_list ON alert_events (user_id, id DESC);

CREATE TABLE IF NOT EXISTS alert_messages (                    -- one WhatsApp message, which can hold many events
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    group_key   text        NOT NULL,                          -- what it waits together with (a rule and a day): one open message for each
    template    text        NOT NULL,
    variables   jsonb       NOT NULL DEFAULT '[]',
    status      text        NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'held', 'sending', 'sent', 'delivered', 'read', 'failed', 'skipped')),
    reason      text,                                          -- why it was held, skipped or failed
    meta_id     text        UNIQUE,
    tries       integer     NOT NULL DEFAULT 0,
    counts      boolean     NOT NULL DEFAULT true,             -- false for the two plan alerts
    send_after  timestamptz NOT NULL DEFAULT now(),          -- the next time it is looked at
    due_at      timestamptz NOT NULL DEFAULT now(),          -- when it was meant to go: more than a day later it is not sent
    created_at  timestamptz NOT NULL DEFAULT now(),
    sent_at     timestamptz,
    UNIQUE (user_id, group_key)
);
CREATE INDEX IF NOT EXISTS alert_messages_queue ON alert_messages (send_after) WHERE status IN ('waiting', 'held', 'sending');
CREATE INDEX IF NOT EXISTS alert_messages_month ON alert_messages (user_id, sent_at) WHERE sent_at IS NOT NULL;

CREATE TABLE IF NOT EXISTS alert_message_events (
    message_id bigint NOT NULL REFERENCES alert_messages(id) ON DELETE CASCADE,
    event_id   bigint NOT NULL REFERENCES alert_events(id) ON DELETE CASCADE,
    PRIMARY KEY (message_id, event_id)
);
CREATE INDEX IF NOT EXISTS alert_message_events_event ON alert_message_events (event_id);

CREATE TABLE IF NOT EXISTS alert_weekly (                      -- what waits for the weekly message: alerts set to "Once a week", and late shareholding filings
    id         bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rule_id    bigint      REFERENCES alert_rules(id) ON DELETE CASCADE,
    alert      text        NOT NULL,
    kind       text,
    code       text,
    line       text        NOT NULL,                           -- "Deccan Midcap Fund: NAV down 3.4% in a week"
    channel    text        NOT NULL CHECK (channel IN ('whatsapp', 'dashboard')),
    dedupe_key text        NOT NULL,
    event_id   bigint      REFERENCES alert_events(id) ON DELETE SET NULL,  -- the weekly message it went into
    sent_at    timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS alert_weekly_waiting ON alert_weekly (user_id) WHERE sent_at IS NULL;

CREATE TABLE IF NOT EXISTS company_news (                      -- one row for one piece of news, however many exchanges carry it
    id           bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    symbol       text        NOT NULL,
    isin         text,
    kind         text        NOT NULL,                         -- one of the 10 kinds, or not_sure
    guess        text        NOT NULL DEFAULT '',              -- the kind it may be: the same news on two exchanges is matched on it
    headline     text        NOT NULL,
    size_value   numeric(18, 2),
    size_percent numeric(8, 2),
    size_basis   text,                                         -- sales, profit, market_value or company
    filed_at     timestamptz NOT NULL,
    filed_exact  boolean     NOT NULL DEFAULT true,            -- false: the exchange's time is not known, filed_at is when FinLit first had it
    sources      jsonb       NOT NULL DEFAULT '[]',            -- [{id, title, link, source}]: the filings it was read from
    why          text,                                         -- why it is in the review list (the size could not be read, ...)
    review       text        NOT NULL DEFAULT 'waiting' CHECK (review IN ('waiting', 'approved', 'rejected')),
    changed      boolean     NOT NULL DEFAULT false,           -- the team member changed the kind or the words before approving
    reviewed_by  text,
    reviewed_at  timestamptz,
    sent_at      timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_news_match ON company_news (symbol, guess, filed_at);
CREATE INDEX IF NOT EXISTS company_news_review ON company_news (review, filed_at DESC);

CREATE TABLE IF NOT EXISTS company_news_filings (              -- each filing is sorted once; kept 120 days for the counts on the review page
    feed_id   bigint      PRIMARY KEY,
    sorted    text        NOT NULL,                            -- a kind, left_out, not_sure, or to_read (the file itself still has to be read)
    why       text,
    tries     smallint    NOT NULL DEFAULT 0,
    next_try  timestamptz,
    sorted_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_news_to_read ON company_news_filings (feed_id) WHERE sorted = 'to_read';

CREATE TABLE IF NOT EXISTS community_posts (
    id         bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind       text        NOT NULL CHECK (kind IN ('ipo', 'close', 'insight')),
    dedupe_key text        NOT NULL UNIQUE,                    -- one text for one event
    title      text        NOT NULL,
    body       text        NOT NULL,                           -- worked out again until it is posted
    note       text,                                           -- for the team member, not part of the text
    ready_at   timestamptz NOT NULL,
    due_at     timestamptz NOT NULL,                           -- late after this
    posted_at  timestamptz,
    posted_by  text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS alert_options (                     -- the settings ("open decisions" and every value marked (setting)); no row means the starting value
    name       text        PRIMARY KEY,
    value      jsonb       NOT NULL,
    updated_by text,
    updated_at timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON alert_rules, alert_rule_state, alert_automatic, alert_settings, whatsapp_contacts, alert_events, alert_messages,
            alert_message_events, alert_weekly, company_news, company_news_filings, community_posts, alert_options TO finlit_api;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO finlit_api;
    END IF;
END $$;
