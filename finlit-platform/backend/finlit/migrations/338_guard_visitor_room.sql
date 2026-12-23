-- Task #720: the switch that gives visitors who share one IPv4 address more room in the model guard (finlit/modelguard.py). Off: today's numbers.
-- An administrator turns it on in Console > Feature switches. A row that is already there keeps its setting.
INSERT INTO feature_flags (name, enabled) VALUES ('guard_visitor_room', false) ON CONFLICT (name) DO NOTHING;
