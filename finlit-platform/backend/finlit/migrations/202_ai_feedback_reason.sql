-- Task #628 (the team's chatbot review of 8 Dec 2026, issue 13): a thumbs down on a FinLit AI answer showed only "Thanks, noted", with no way to
-- say what was wrong. The panel now offers four reasons after a thumbs down; the one chosen is kept with the vote so the team can read it.
ALTER TABLE ai_feedback ADD COLUMN IF NOT EXISTS reason text
    CHECK (reason IS NULL OR reason IN ('wrong_data', 'outdated', 'no_answer', 'formatting'));
