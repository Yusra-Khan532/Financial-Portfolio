-- Task #936: a copy of GATECHDVR's stored prices as they were, before they are corrected.
-- The provider gives GATECHDVR (a second share, ISIN INE224E01036) the NSE code of GATECH, so its stored prices are GATECH's. store.py now gives it its
-- own code when the companies are next stored; the nightly candle job (candles.py) then sees other prices and loads the share's own history over these.
-- This file runs before that: every release migrates before the website or a job starts. It only reads the three tables; where GATECHDVR is not stored
-- (a new database) it copies nothing. Copy and check are one transaction: a difference stops it, nothing is kept, and the start tries again.
--
-- To put the rows back (only together with taking the change to store.py out; otherwise the next night corrects them again):
--   BEGIN;
--   DELETE FROM daily_candles WHERE symbol = 'GATECHDVR';
--   INSERT INTO daily_candles SELECT r.* FROM second_share_copy_936 c, jsonb_populate_record(NULL::daily_candles, c.was) r WHERE c.src = 'daily_candles';
--   DELETE FROM price_daily WHERE symbol = 'GATECHDVR';
--   INSERT INTO price_daily SELECT r.* FROM second_share_copy_936 c, jsonb_populate_record(NULL::price_daily, c.was) r WHERE c.src = 'price_daily';
--   UPDATE companies SET nse_code = c.was ->> 'nse_code' FROM second_share_copy_936 c WHERE c.src = 'companies' AND companies.symbol = 'GATECHDVR';
--   COMMIT;
-- src 'check' holds what was counted: the rows copied, and how many days have the very close stored for GATECH (the copy then exists there too).
CREATE TABLE IF NOT EXISTS second_share_copy_936 (
    src       text        NOT NULL,
    key       text        NOT NULL,
    was       jsonb       NOT NULL,
    copied_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (src, key)
);

DO $$
DECLARE
    n_from bigint; n_copy bigint; sum_from text; sum_copy text; t text; same bigint; counted jsonb := '{}'::jsonb;
BEGIN
    IF EXISTS (SELECT 1 FROM second_share_copy_936) THEN
        RETURN;                                        -- made already: never written over
    END IF;
    INSERT INTO second_share_copy_936 (src, key, was) SELECT 'daily_candles', x.day::text, to_jsonb(x) FROM daily_candles x WHERE x.symbol = 'GATECHDVR';
    INSERT INTO second_share_copy_936 (src, key, was) SELECT 'price_daily', x.day::text, to_jsonb(x) FROM price_daily x WHERE x.symbol = 'GATECHDVR';
    INSERT INTO second_share_copy_936 (src, key, was) SELECT 'companies', x.symbol, to_jsonb(x) FROM companies x WHERE x.symbol = 'GATECHDVR';
    FOREACH t IN ARRAY ARRAY['daily_candles', 'price_daily', 'companies'] LOOP
        EXECUTE format('SELECT count(*), md5(coalesce(string_agg(j, E''\n'' ORDER BY j), '''')) FROM (SELECT to_jsonb(x)::text AS j FROM %I x WHERE x.symbol = ''GATECHDVR'') s', t)
            INTO n_from, sum_from;
        SELECT count(*), md5(coalesce(string_agg(c.was::text, E'\n' ORDER BY c.was::text), '')) INTO n_copy, sum_copy FROM second_share_copy_936 c WHERE c.src = t;
        IF n_from <> n_copy OR sum_from <> sum_copy THEN
            RAISE EXCEPTION 'task #936: the copy of % is not the same as its source (% rows, % copied); nothing was kept', t, n_from, n_copy;
        END IF;
        IF t = 'companies' THEN
            counted := counted || jsonb_build_object(t, jsonb_build_object('rows', n_copy, 'md5', sum_copy));
        ELSE
            EXECUTE format('SELECT count(*) FROM %I a JOIN %I b ON b.symbol = ''GATECH'' AND b.day = a.day AND b.close = a.close WHERE a.symbol = ''GATECHDVR''', t, t) INTO same;
            counted := counted || jsonb_build_object(t, jsonb_build_object('rows', n_copy, 'md5', sum_copy, 'sameCloseAsGATECH', same));
        END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM second_share_copy_936) THEN
        INSERT INTO second_share_copy_936 (src, key, was) VALUES ('check', 'GATECHDVR', counted);
    END IF;
    RAISE NOTICE 'task #936: copied %', counted;
END
$$;
