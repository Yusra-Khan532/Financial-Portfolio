-- Task #775 (FinLit AI plan D16): actions from chat. Every action FinLit AI proposes (add to or remove from a watchlist, set an alert, save a
-- screen) and what the member did with it: proposed when the button is shown, then done, cancelled, failed (the site's own route refused it,
-- `code` says why: plan_limit, duplicate ...) or undone. The action itself runs through the site's own routes from the member's browser; this
-- table only records it. Scoped to the member, deleted with the account, rows older than 180 days removed on the member's next proposal.
CREATE TABLE IF NOT EXISTS ask_actions (
    id          text        PRIMARY KEY,
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind        text        NOT NULL CHECK (kind IN ('watch_add', 'watch_remove', 'alert_set', 'screen_save')),
    detail      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    status      text        NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'done', 'cancelled', 'failed', 'undone')),
    code        text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    decided_at  timestamptz
);
CREATE INDEX IF NOT EXISTS ask_actions_user_idx ON ask_actions (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ask_actions_created_idx ON ask_actions (created_at);
