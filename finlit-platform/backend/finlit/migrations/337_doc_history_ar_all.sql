-- Task #887, point 9 (A14; the coordinator's approval of 22 Dec 2026): the newest annual report of every listed company outside the 500 largest
-- (finlit/dochistory.py AR_*), read only from what is left of a doc-history run. Shipped OFF: it is turned on (Console > Feature switches) once
-- the live size stats and a measured memory peak are known, and only while the disk stays below 75% (the job also checks that itself).
INSERT INTO feature_flags (name, enabled) VALUES ('doc_history_ar_all', false) ON CONFLICT (name) DO NOTHING;
