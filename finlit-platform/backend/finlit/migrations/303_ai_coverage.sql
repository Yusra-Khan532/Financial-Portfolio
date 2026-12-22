-- FinLit AI plan A8 (task #823): the coverage table stored once a month by the job ai-coverage (finlit/ask/coverage.py), so the change from one
-- month to the next is visible. One small row a month (the summary and the per-family checks); nothing is pruned.
CREATE TABLE IF NOT EXISTS ai_coverage_runs (
    id        bigserial PRIMARY KEY,
    built_at  timestamptz NOT NULL,
    summary   jsonb NOT NULL,
    families  jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS ai_coverage_runs_at_idx ON ai_coverage_runs (built_at DESC);
