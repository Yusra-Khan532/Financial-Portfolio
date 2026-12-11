-- Task #621, pack 05 (What this number assumes): turn the p1_assume switch of 198 on, so the short folding panel shows under the result on
-- Stress Lab and beside it on Profit and revenue forecasting and Reverse valuation. Only while no administrator has set the switch
-- (updated_by IS NULL): a choice made in Console > Feature switches is kept.
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_assume' AND updated_by IS NULL;
