-- The owner's ask (24 Dec 2026): FinLit AI explains, not only states. One release switch for the explained answer shape (finlit/ask/
-- explainswitch.py: the composer and the answer cards), off as it ships. Console > Data health > Feature switches turns it on for everyone; set
-- enabled = false to give everyone today's answers back, without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('ask_explain', false) ON CONFLICT (name) DO NOTHING;
