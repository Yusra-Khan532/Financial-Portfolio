-- Task #935, steps C2 and C4 (26 Dec 2026): the screener's and the lists' row remembers the day of the share count behind its market value, and a value
-- held back over a bonus or split (finlit/capmove.py), as a stored report does in its quote. Before, a new count could be replaced by an older stored
-- list's, a company the list gives no market value for had none, and on the day of a bonus the value fell with the price.
--   shares_day  the day of the provider's quote the count was taken from; NULL: not known (written before this column)
--   cap_hold    {since, cap, shares, why, notice} while the value is held back; market_cap is NULL then
-- Two nullable columns without a default: no table rewrite. Forward only, and safe to run again.
ALTER TABLE listing_quotes ADD COLUMN IF NOT EXISTS shares_day date;
ALTER TABLE listing_quotes ADD COLUMN IF NOT EXISTS cap_hold jsonb;
