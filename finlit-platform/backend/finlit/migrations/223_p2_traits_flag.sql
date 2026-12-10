-- Phase 2, pack 03 (Stocks with similar traits on Superinvestor portfolios): its switch. Decided 9 Dec 2026: ship visible; the team can switch it
-- off here without a deploy (UPDATE feature_flags SET enabled = false WHERE name = 'p2_traits'). While it is off only administrators see the part.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_traits', true) ON CONFLICT (name) DO NOTHING;
