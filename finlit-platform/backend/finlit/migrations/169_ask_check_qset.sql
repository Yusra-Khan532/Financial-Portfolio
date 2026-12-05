-- Task #538 (the team's Finance and Economics Question Bank, 4 Dec 2026): the Answer check (ask/check.py, Console > FinLit AI) asks either its 48
-- fixed questions ("fixed") or the question bank's frozen test set ("bank", ask/qbank.test_set), scored by bucket and intent (ask/bankcheck.py).
-- Earlier runs were all the fixed set.
ALTER TABLE ask_check_runs ADD COLUMN IF NOT EXISTS qset text NOT NULL DEFAULT 'fixed';
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ask_check_runs_qset_check') THEN
        ALTER TABLE ask_check_runs ADD CONSTRAINT ask_check_runs_qset_check CHECK (qset IN ('fixed', 'bank'));
    END IF;
END
$$;
