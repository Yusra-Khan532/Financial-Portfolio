-- Migration 343 (the number the FinLit AI coordinator gave KC-PLAN, 24 Dec 2026).
-- The Knowledge Centre (docs/finlit-ai/KNOWLEDGE-CENTRE.md): family K documents (K001-K199, /learn/knowledge/<category>/<slug>) are stored in `doc`
-- like the other Learn families. Migration 230 lists the families (A-E) and levels in two unnamed CHECKs (Postgres named them doc_family_check and
-- doc_level_check); this widens both, keeping every earlier value. Re-runnable: each constraint is dropped if it exists and added again.
ALTER TABLE doc DROP CONSTRAINT IF EXISTS doc_family_check;
ALTER TABLE doc ADD CONSTRAINT doc_family_check CHECK (family IN ('A', 'B', 'C', 'D', 'E', 'K'));
ALTER TABLE doc DROP CONSTRAINT IF EXISTS doc_level_check;
ALTER TABLE doc ADD CONSTRAINT doc_level_check CHECK (level IN ('macro', 'sector', 'industry', 'sub', 'economy', 'index', 'tool', 'event', 'knowledge'));
