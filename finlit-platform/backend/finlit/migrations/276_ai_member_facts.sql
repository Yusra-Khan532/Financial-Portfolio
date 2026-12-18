-- Task #781 (FinLit AI plan D18): the facts FinLit AI keeps about a member (finlit/ask/facts.py), in the member's own words, kept only when the
-- member says "remember ..." in the chat or adds one in Account > FinLit AI; shown there, editable and deletable one by one or all at once.
-- Used only in that member's own written answers. At most 30 per member, 200 characters each. Deleted with the account.
CREATE TABLE IF NOT EXISTS ai_member_facts (
    id          bigserial   PRIMARY KEY,
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text        text        NOT NULL CHECK (char_length(text) BETWEEN 2 AND 200),
    kind        text        NOT NULL DEFAULT 'other' CHECK (kind IN ('goal', 'horizon', 'risk', 'interest', 'avoid', 'other')),
    source      text        NOT NULL DEFAULT 'member' CHECK (source IN ('member', 'chat')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ai_member_facts_user_idx ON ai_member_facts (user_id, created_at);
