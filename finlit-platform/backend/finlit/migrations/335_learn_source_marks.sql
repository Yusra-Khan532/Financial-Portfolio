-- Task #890 (FinLit AI A14, layer L4): the off switch of the deep reports' filing marks (finlit/learn/sourcemarks.py), turned off in seconds
-- with no deploy (Console > Feature switches) if a mark is ever wrong. On by default: the marks were approved with their 20 hand checks.
INSERT INTO feature_flags (name, enabled) VALUES ('learn_source_marks', true) ON CONFLICT (name) DO NOTHING;
