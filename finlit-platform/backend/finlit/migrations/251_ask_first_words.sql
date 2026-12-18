-- Task #761 (FinLit AI scorecard, docs/finlit-ai/PLAN.md "Speed: first words of an answer"): seconds from the question to the first words of a
-- fresh answer on the member's screen, beside `seconds` (the whole answer). NULL for answers written before this column, and for an answer whose
-- words came only at the end. Nothing else changes; the cost table's readers ignore it.
ALTER TABLE ask_cost_log ADD COLUMN IF NOT EXISTS first_seconds real;
