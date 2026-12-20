-- WhatsApp alerts (owner's chat request of 20 Dec 2026: alerts on WhatsApp for paid members, free, through a self-hosted WAHA gateway).
-- A member opts in from their account: FinLit gives a one-time code, the member sends "START <code>" to FinLit's WhatsApp number, and only then
-- does FinLit ever message them. "STOP" switches it off at once. Nothing here holds a secret: the WAHA keys live only in /opt/finlit/.env.aws.

CREATE TABLE IF NOT EXISTS whatsapp_links (
    user_id       uuid        PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    code          text        UNIQUE,                     -- the one-time opt-in code (pending only; cleared once used)
    code_expires  timestamptz,
    state         text        NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'active', 'stopped')),
    chat_id       text,                                   -- the WhatsApp chat FinLit replies to ("...@c.us" or "...@lid"), from the member's own message
    number        text,                                   -- +91XXXXXXXXXX when WhatsApp shows the number, else NULL
    via           text        CHECK (via IN ('code', 'mobile')),   -- how it was connected: START + code, or the sign-up mobile (the member's button press)
    auto          boolean     NOT NULL DEFAULT true,      -- also forward automatic alerts (portfolio, saved screens, baskets), not only alerts set to WhatsApp
    last_sent_id  bigint      NOT NULL DEFAULT 0,         -- the last notifications.id already considered for this member
    verified_at   timestamptz,
    stopped_at    timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE whatsapp_links ADD COLUMN IF NOT EXISTS via text CHECK (via IN ('code', 'mobile'));   -- for a database that ran this file before the column
CREATE UNIQUE INDEX IF NOT EXISTS whatsapp_links_chat ON whatsapp_links (chat_id) WHERE state = 'active';

-- Every message in or out, for the daily caps, the Console counts and the audit trail. Bodies are kept 30 days (prune).
CREATE TABLE IF NOT EXISTS whatsapp_log (
    id          bigserial   PRIMARY KEY,
    user_id     uuid        REFERENCES users(id) ON DELETE SET NULL,
    chat_id     text,
    direction   text        NOT NULL CHECK (direction IN ('in', 'out', 'status')),
    body        text        NOT NULL DEFAULT '',
    status      text        NOT NULL DEFAULT 'ok',       -- ok, failed, ignored
    error       text,
    wa_id       text,                                     -- WAHA's event id (incoming) to drop repeated webhook deliveries
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS whatsapp_log_wa_id ON whatsapp_log (wa_id) WHERE wa_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS whatsapp_log_day ON whatsapp_log (direction, created_at DESC);
CREATE INDEX IF NOT EXISTS whatsapp_log_user ON whatsapp_log (user_id, created_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_links, whatsapp_log TO finlit_api;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO finlit_api;
    END IF;
END
$$;
