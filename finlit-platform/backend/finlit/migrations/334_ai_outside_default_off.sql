-- The owner, 22 Dec 2026 (PR #2163, through the coordinator): FinLit AI's answers come only from FinLit's own data and readers, so the global
-- switch `ai_outside` (finlit/ai_modes.py) is off by default. Only a row still at migration 286's default (on, never set by hand: updated_by is
-- empty) is switched off; a value an administrator set in Console > FinLit AI modes (updated_by names them) is never overridden. A missing row
-- is added as off. The row is marked as set by this migration, so running it again never undoes a later choice.
UPDATE feature_flags SET enabled = false, updated_at = now(), updated_by = 'migration 334'
 WHERE name = 'ai_outside' AND enabled = true AND updated_by IS NULL;
INSERT INTO feature_flags (name, enabled, updated_by) VALUES ('ai_outside', false, 'migration 334') ON CONFLICT (name) DO NOTHING;
