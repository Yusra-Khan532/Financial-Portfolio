-- Task #617 (the owner, 7 Dec 2026: Multibagg's weekly test; "we are fail in lot of things"): the Answer check gains two correctness sets, scored for
-- being RIGHT rather than for shape: 'facts' (questions on the 20 largest companies, each answer checked against the figure FinLit's own data holds at
-- the time of the run) and 'indfin' (IndFin-Bench, 100 questions over BSE/NSE filings, read at the time of the run, evaluation only).
ALTER TABLE ask_check_runs DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check;
ALTER TABLE ask_check_runs ADD CONSTRAINT ask_check_runs_qset_check CHECK (qset IN ('fixed', 'bank', 'iris', 'facts', 'indfin'));
