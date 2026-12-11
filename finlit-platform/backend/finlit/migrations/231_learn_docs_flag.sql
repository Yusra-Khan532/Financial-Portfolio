-- Task #640, FinLit Learn Phase 1: one switch for the Learn hub, the docs and their entry points (finlit/learn/flags.py), on for everyone from
-- the start (the public pages ship visible once the tests pass). Set enabled = false to give everyone but administrators today's site back
-- (no hub, no doc pages, no doc links on company pages, screeners, search or FinLit AI), without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('learn_docs', true) ON CONFLICT (name) DO NOTHING;
