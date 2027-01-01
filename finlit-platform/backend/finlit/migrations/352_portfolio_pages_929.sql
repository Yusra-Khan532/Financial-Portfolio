-- Task #929 (portfolio pages): the ETF portfolio gets its own AI summary, so a member's vote on one of its points is kept like the others.
ALTER TABLE swot_feedback DROP CONSTRAINT IF EXISTS swot_feedback_kind_check;
ALTER TABLE swot_feedback ADD CONSTRAINT swot_feedback_kind_check CHECK (kind IN ('mf', 'eq', 'combined', 'etf'));
-- "New for you": which items the member has opened. The items themselves are worked out from FinLit's data and are never stored; an id names only a
-- public fact (an industry and the day it changed, a company and its result), never a quantity or a price. Marks older than 120 days are cleared.
CREATE TABLE IF NOT EXISTS whats_new_read (
    user_id  uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item     text        NOT NULL CHECK (length(item) <= 120),
    read_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, item)
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON whats_new_read TO finlit_api;
    END IF;
END $$;
