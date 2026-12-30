-- Company answers first (29 Dec 2026): the explained answers' second release switch, for questions about a listed company only (finlit/ask/
-- explainswitch.py), off as it ships. With ask_explain off, turning this one on in Console > Data health > Feature switches gives the new answers
-- to company questions and leaves every other question as today; set enabled = false to undo it, without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('ask_explain_company', false) ON CONFLICT (name) DO NOTHING;
