-- Task #762 (FinLit AI plan, step B4): the switch that leaves out an answer's points whose figure was not found in what the answer read
-- (finlit/ask/figcheck.py). Off: every figure is still checked, shown under the answer and counted (Redis ask:figcheck:<day>); the switch is turned
-- in Console > Data health > Features once those counts show how often a worked-out figure would be caught.
INSERT INTO feature_flags (name, enabled) VALUES ('ask_figure_check_hold', false) ON CONFLICT (name) DO NOTHING;
