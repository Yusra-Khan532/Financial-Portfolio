-- Task #566 (the 6 Dec 2026 head-to-head with Multibagg Iris): the Answer check gets a third set, "iris", the head-to-head's prompts
-- (ask/iris_h2h.json), scored with a pass / partial / fail per prompt next to that day's baseline (ask/irischeck.py).
ALTER TABLE ask_check_runs DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check;
ALTER TABLE ask_check_runs ADD CONSTRAINT ask_check_runs_qset_check CHECK (qset IN ('fixed', 'bank', 'iris'));
