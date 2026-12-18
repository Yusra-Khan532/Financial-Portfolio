-- Task #827 (FinLit AI plan E1): answer cards (task #767, finlit/ask/cards.py) for visitors and the Free plan, POST /api/ask/card
-- (finlit/ask/opencards.py). Off until the team switches it on in Console > Features; administrators can always try it. The plans of 27 Nov are
-- unchanged while it is off: visitors and Free keep the listed questions, written answers stay on the paid plans either way.
INSERT INTO feature_flags (name, enabled) VALUES ('ai_cards_open', false) ON CONFLICT (name) DO NOTHING;
