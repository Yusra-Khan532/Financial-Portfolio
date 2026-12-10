-- Task #621, pack 07 (FinLit AI card): advice questions answered with the fixed reply, kept for tuning the rule (finlit/ask/advice.py).
-- The words (at most 500 characters), the rule that matched, the plan, the company and the page. No e-mail and no member id.
CREATE TABLE IF NOT EXISTS ai_advice_refusals (
    id        BIGSERIAL PRIMARY KEY,
    asked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    question  TEXT NOT NULL,
    rule      TEXT NOT NULL,
    plan      TEXT,
    symbol    TEXT,
    page      TEXT
);
CREATE INDEX IF NOT EXISTS ai_advice_refusals_at ON ai_advice_refusals (asked_at DESC);

-- The card and the fixed reply go live with this release (the switch added off by 198_p1_flags.sql); an administrator who already set it keeps it.
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_ai_card' AND updated_by IS NULL;
