-- 160: read every listed NSE issue's corporate actions again. The split and bonus reader missed NSE's short and long wordings
-- ("FVSPLT FRM RS 10 TO RS 2", "Bonus Issue In The Ratio 1:1"), so a split or bonus written that way was counted as no action and the
-- "since IPO" return of that issue compared unlike prices. The ipo-prices job asks again at most 150 issues a run, oldest check first.
UPDATE ipo_gmp SET ca_checked_at = NULL WHERE listed AND nse IS NOT NULL AND ca_checked_at IS NOT NULL;
