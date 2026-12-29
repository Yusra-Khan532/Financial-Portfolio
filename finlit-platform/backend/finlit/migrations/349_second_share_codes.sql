-- Task #936, second part. Two things, both only added:
-- 1. companies.provider_codes: what the data provider called a share whose code we had to correct ({"nse": ..., "bse": ...}), NULL for every other
-- company. store.py writes it with the company list; the quote of the provider is not used for these shares, because it can be the other share's.
-- 2. A copy of JISLDVREQS's stored prices and of the company rows of GATECH and JISLDVREQS as they were, in the table of migration 347 and by its rules:
-- made once, compared with the source by count and md5 in this transaction, an error when they differ. JISLDVREQS (ISIN IN9175A01010) was matched by
-- the BSE code of the ordinary share (500219); once it has its own codes the nightly candle job loads its own history over these rows.
--
-- To put JISLDVREQS's rows back (only together with taking the change to store.py out):
--   BEGIN;
--   DELETE FROM daily_candles WHERE symbol = 'JISLDVREQS';
--   INSERT INTO daily_candles SELECT r.* FROM second_share_copy_936 c, jsonb_populate_record(NULL::daily_candles, c.was) r WHERE c.src = 'daily_candles JISLDVREQS';
--   DELETE FROM price_daily WHERE symbol = 'JISLDVREQS';
--   INSERT INTO price_daily SELECT r.* FROM second_share_copy_936 c, jsonb_populate_record(NULL::price_daily, c.was) r WHERE c.src = 'price_daily JISLDVREQS';
--   UPDATE companies SET nse_code = c.was ->> 'nse_code', bse_code = c.was ->> 'bse_code', provider_codes = NULL
--     FROM second_share_copy_936 c WHERE c.src IN ('companies GATECH', 'companies JISLDVREQS') AND companies.symbol = c.was ->> 'symbol';
--   COMMIT;
DO $$
DECLARE
    pair text[]; n_from bigint; n_copy bigint; sum_from text; sum_copy text; name text; counted jsonb := '{}'::jsonb;
BEGIN
    FOREACH pair SLICE 1 IN ARRAY ARRAY[['daily_candles', 'JISLDVREQS'], ['price_daily', 'JISLDVREQS'], ['companies', 'JISLDVREQS'], ['companies', 'GATECH']] LOOP
        name := pair[1] || ' ' || pair[2];
        CONTINUE WHEN EXISTS (SELECT 1 FROM second_share_copy_936 WHERE src = name);           -- made already: never written over
        EXECUTE format('INSERT INTO second_share_copy_936 (src, key, was) SELECT %L, coalesce(to_jsonb(x) ->> ''day'', x.symbol), to_jsonb(x) FROM %I x WHERE x.symbol = %L',
                       name, pair[1], pair[2]);
        EXECUTE format('SELECT count(*), md5(coalesce(string_agg(j, E''\n'' ORDER BY j), '''')) FROM (SELECT to_jsonb(x)::text AS j FROM %I x WHERE x.symbol = %L) s', pair[1], pair[2])
            INTO n_from, sum_from;
        SELECT count(*), md5(coalesce(string_agg(c.was::text, E'\n' ORDER BY c.was::text), '')) INTO n_copy, sum_copy FROM second_share_copy_936 c WHERE c.src = name;
        IF n_from <> n_copy OR sum_from <> sum_copy THEN
            RAISE EXCEPTION 'task #936: the copy of % is not the same as its source (% rows, % copied); nothing was kept', name, n_from, n_copy;
        END IF;
        counted := counted || jsonb_build_object(name, jsonb_build_object('rows', n_copy, 'md5', sum_copy));
    END LOOP;
    IF EXISTS (SELECT 1 FROM second_share_copy_936 WHERE src LIKE '% JISLDVREQS' OR src = 'companies GATECH') THEN
        INSERT INTO second_share_copy_936 (src, key, was) VALUES ('check', '349', counted) ON CONFLICT (src, key) DO NOTHING;
    END IF;
    RAISE NOTICE 'task #936: copied %', counted;
END
$$;

ALTER TABLE companies ADD COLUMN IF NOT EXISTS provider_codes jsonb;
