-- Task #938 (the coordinator, 27 Dec 2026): whether a call filing's own words say the call is about the company's results or earnings for the
-- quarter ("earnings call", "to discuss the financial results for the quarter ended ..."). Naming the quarter, or "analyst / investor meet" alone,
-- is not enough (concall/parse.letter_earnings). NULL: not judged yet (filings read before this column; the `concalls` job fills them from the
-- text FinLit keeps, a batch each run). The Concall Monitor's results-call rule 1 picks a call only when this is true.
-- Adds one column only; safe to run twice. Undo: ALTER TABLE concall_docs DROP COLUMN IF EXISTS letter_earnings;
ALTER TABLE concall_docs ADD COLUMN IF NOT EXISTS letter_earnings boolean;
