-- Task #821 (FinLit AI plan D9, the learning loop): "every thumbs-down and every unanswered question goes into the test sets and decides the next
-- documents." Each member's question stays only where it already is (ai_feedback, doc_question_log: administrators only); what the loop keeps is
-- counts by the team's question bank (bank ids, ask/qbank.py), never a member's words, so it can be shown and shared.
--
-- ai_learning_gap: one row per bank question a missed question was nearest to, the kind of miss and the Learn document FinLit's own search found
-- for it ('' when none: a question no document answers). Counts only.
--   source   thumbs_down (a down vote on a FinLit AI answer) | no_answer (a down vote with the reason "no answer") | unanswered (a question the
--            answer ladder could not answer, task #771 B7, when it lands)
--   reason   the vote's reason (wrong_data, outdated, no_answer, formatting) or '' when none was given
CREATE TABLE IF NOT EXISTS ai_learning_gap (
    bank_id     text        NOT NULL,
    bucket      text        NOT NULL,
    intent      text        NOT NULL,
    source      text        NOT NULL CHECK (source IN ('thumbs_down', 'no_answer', 'unanswered')),
    reason      text        NOT NULL DEFAULT '',
    doc_id      text        NOT NULL DEFAULT '',
    count       integer     NOT NULL DEFAULT 0,
    first_seen  timestamptz NOT NULL,
    last_seen   timestamptz NOT NULL,
    PRIMARY KEY (bank_id, source, reason, doc_id)
);
CREATE INDEX IF NOT EXISTS ai_learning_gap_doc ON ai_learning_gap (doc_id);

-- ai_learning_mark: how far each source has been read (the newest row id counted), so each vote is counted once.
CREATE TABLE IF NOT EXISTS ai_learning_mark (
    source      text        PRIMARY KEY,
    last_id     bigint      NOT NULL DEFAULT 0,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- The Answer check's new question set "members": the bank questions nearest to what members missed, the most missed first.
ALTER TABLE ask_check_runs DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check;
ALTER TABLE ask_check_runs ADD CONSTRAINT ask_check_runs_qset_check CHECK (qset IN ('fixed', 'bank', 'iris', 'facts', 'indfin', 'members'));

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON ai_learning_gap, ai_learning_mark TO finlit_api;
    END IF;
END $$;
