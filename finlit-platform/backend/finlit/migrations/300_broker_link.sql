-- Task #816 (FinLit AI plan D14): broker import, read-only. Nothing is stored for it: the broker's access token is used once to read the member's
-- holdings and never written anywhere, and the holdings go into the member's own Equity portfolio through the page's import review. This only adds
-- the switch, off until the team has registered FinLit's app with the broker and set its key and secret in /opt/finlit/.env.aws
-- (BROKER_UPSTOX_API_KEY, BROKER_UPSTOX_API_SECRET): Console > Data health > Features, "broker_link".
INSERT INTO feature_flags (name, enabled) VALUES ('broker_link', false) ON CONFLICT (name) DO NOTHING;
