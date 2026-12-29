-- Task #887 (A14, the coordinator's approval of 21 Dec 2026): doc-history reads NSE's annual-report listing for the 500 largest companies only once
-- this switch is on (Console > Feature switches). Off: every run still asks the listing for the largest company once and records only the
-- answer's structure (/api/jobs/doc-history), so the parser can be checked against the real shape before the switch goes on.
INSERT INTO feature_flags (name, enabled) VALUES ('doc_history_nse_ar', false) ON CONFLICT (name) DO NOTHING;
