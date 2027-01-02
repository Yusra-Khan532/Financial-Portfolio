-- The day of an IPO's last close, where a holiday was stored (task #952, 28 Dec 2026). On a weekday holiday NSE answers with the previous trading day's file
-- under the holiday's name, and ipo-prices went by the name. Checked on 28 Dec 2026: the file named 24-11-2026 holds rows of 23-Nov-2026, the one named
-- 25-12-2026 rows of 24-Dec-2026. The prices are right and stay; only these two days are set to the one the file's rows say. finlit/ipobhav.py now reads that
-- day itself. Safe to run twice.
--
-- The old day of every row changed is kept first. To put them back (a row that has had a newer close since is left alone):
--   UPDATE ipo_gmp g SET last_px_date = k.old_date FROM ipo_last_close_day_360 k WHERE k.ig_id = g.ig_id AND g.last_px_date = k.new_date;
CREATE TABLE IF NOT EXISTS ipo_last_close_day_360 (
    ig_id    integer     PRIMARY KEY,
    old_date date        NOT NULL,
    new_date date        NOT NULL,
    kept_at  timestamptz NOT NULL DEFAULT now()
);
INSERT INTO ipo_last_close_day_360 (ig_id, old_date, new_date)
    SELECT ig_id, last_px_date, last_px_date - 1 FROM ipo_gmp
    WHERE last_px_date IN ('2026-11-24', '2026-12-25') AND last_px_src = 'NSE' AND last_px IS NOT NULL
    ON CONFLICT (ig_id) DO NOTHING;
UPDATE ipo_gmp g SET last_px_date = k.new_date FROM ipo_last_close_day_360 k
    WHERE k.ig_id = g.ig_id AND g.last_px_date = k.old_date AND g.last_px_src = 'NSE' AND g.last_px IS NOT NULL;
