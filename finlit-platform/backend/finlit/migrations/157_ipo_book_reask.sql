-- 157: ask again for every listed issue that has no subscription book by category. Before the InvestorGain fallback (PR #1114), an issue whose
-- NSE book could not be read could be marked as asked with no book, and an issue listed more than 30 days ago was never asked again. The
-- ipo-gmp job now asks NSE, then InvestorGain's subscription page, at most --nse-limit issues a run, newest first, so these fill over a few runs.
UPDATE ipo_gmp SET nse_checked_at = NULL WHERE nse_book IS NULL AND nse_checked_at IS NOT NULL;
