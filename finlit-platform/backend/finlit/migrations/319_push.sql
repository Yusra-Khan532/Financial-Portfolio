-- Task #854 (FinLit AI plan D15): web push on the installable app and reminders before a holding's results or call (finlit/push/).
--
-- push_subscriptions: one row per browser or phone a member switched notifications on for. endpoint is the browser's push address (only the
--   browsers' own push services are accepted: finlit/push/webpush.py endpoint_ok); p256dh and auth are the browser's public key and secret for
--   the message encryption (RFC 8291), not a password and useless without the browser. kinds: what this device gets ('alerts': the member's
--   alerts and FinLit's built-in alerts; 'reminders': the day before a result or a call of a company in the portfolio or a watchlist).
--   gone_at: the push service said the browser dropped it (404/410), or the member switched it off; the row is kept, never sent to again.
-- notifications.pushed_at: when a notice flagged for the browser (push = true) was handed to the push services (or found nothing to send to),
--   so each one is pushed once. push_tries counts failed attempts (at most 3).
-- push_reminders: one row per reminder made (member, company, what, the day), so the daily job never repeats one.
-- Size (estimate, not measured: nobody is subscribed at deploy): a few hundred bytes per device and per reminder; a few MB a year. Nothing is
-- removed (docs/STORAGE.md); a member's rows go with the account (ON DELETE CASCADE).
CREATE TABLE IF NOT EXISTS push_subscriptions (
    id            bigserial   PRIMARY KEY,
    user_id       uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    endpoint      text        NOT NULL UNIQUE,
    p256dh        text        NOT NULL,
    auth          text        NOT NULL,
    kinds         text[]      NOT NULL DEFAULT ARRAY['alerts', 'reminders'],
    label         text        NOT NULL DEFAULT '',
    created_at    timestamptz NOT NULL DEFAULT now(),
    last_ok_at    timestamptz,
    last_fail_at  timestamptz,
    last_detail   text,
    fails         integer     NOT NULL DEFAULT 0,
    gone_at       timestamptz
);
CREATE INDEX IF NOT EXISTS push_subscriptions_user ON push_subscriptions (user_id) WHERE gone_at IS NULL;

ALTER TABLE notifications ADD COLUMN IF NOT EXISTS pushed_at  timestamptz;
ALTER TABLE notifications ADD COLUMN IF NOT EXISTS push_tries integer NOT NULL DEFAULT 0;
-- the queue: notices flagged for the browser that are not pushed yet. Older notices stay unflagged in the queue's eyes: only those made after
-- this migration are sent (the job reads the last day only), so switching push on never sends a member last month's alerts.
CREATE INDEX IF NOT EXISTS notifications_push_queue ON notifications (created_at) WHERE push AND pushed_at IS NULL;

CREATE TABLE IF NOT EXISTS push_reminders (
    user_id   uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    symbol    text        NOT NULL,
    what      text        NOT NULL CHECK (what IN ('result', 'call')),
    on_date   date        NOT NULL,
    made_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, symbol, what, on_date)
);
