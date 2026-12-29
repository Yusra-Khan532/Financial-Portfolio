-- Task #867: the Answer check's set "recheck": the owner's recheck questions that need no member's own data, graded by code (ask/recheck867.py).
ALTER TABLE ask_check_runs DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check;
ALTER TABLE ask_check_runs ADD CONSTRAINT ask_check_runs_qset_check CHECK (qset IN ('fixed', 'bank', 'iris', 'facts', 'indfin', 'members', 'recheck'));
