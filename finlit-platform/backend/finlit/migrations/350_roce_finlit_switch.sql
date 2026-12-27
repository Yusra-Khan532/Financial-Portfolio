-- FinLit's own ROCE (27 Dec 2026, coordinator; finlit/roce_switch.py): one release switch, off as it ships. Off, every served ROCE stays the
-- provider's and FinLit's own is stored beside it. Console > Data health > Feature switches turns it on for everyone, which the server allows
-- only once 95% of companies above Rs 1,000 Cr carry FinLit's figure, 80% of those on the last four quarters, and the alerts remember a value's
-- basis (alerts.basis); the score rows move with it in one transaction and keep their old value beside. Switching off gives everyone the
-- provider's figure back, without a deploy. This file only adds the row and is safe to run again.
INSERT INTO feature_flags (name, enabled) VALUES ('roce_finlit', false) ON CONFLICT (name) DO NOTHING;
