-- Task #510 (team, 4 Dec 2026): "if a person already generated ai summary in concall for a specific company then with every login there is no need to
-- regenerate it untill he/she isnt satisfied with the summary / after generation of ai summary give a drop down to hide it and show it".
-- The calls whose AI summary a member has: on every login (any device) those rows show the stored summary at once, never written again unless the
-- member asks ("Write it again"); `shown` keeps whether the member left it shown or hidden.
CREATE TABLE IF NOT EXISTS concall_summary_mine (
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    link       text        NOT NULL,
    shown      boolean     NOT NULL DEFAULT true,
    opened_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, link)
);
CREATE INDEX IF NOT EXISTS concall_summary_mine_user ON concall_summary_mine (user_id, opened_at DESC);
