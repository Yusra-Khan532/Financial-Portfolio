-- Task #493 (developer file 42, 1 Dec 2026): the MF portfolio's lines and platforms.
--
-- A1/A4: saving the platform list (PUT /api/me/mf-portfolio/book) used to delete every buy and sale whose platform was not in the new list, and every
-- import filed its lines under 'main', which is not in the list once a member has any platform of their own. Members who had a platform list and lines
-- under an id outside it keep those lines: they are put into a platform called "My funds" (id 'main', the name the page gives it while the list is
-- empty), added to the member's list. When the list already holds 10 platforms, they go to the first one instead. Nothing is deleted.
--
-- B1: mf_holdings.first_bought, the first purchase date a holdings summary gives (Kuvera's "First Purchase Date"). It is shown, never used as a buy
-- date (a summary's date is only the first of what may be many SIP buys; XIRR uses buy dates from transaction-level files only).
ALTER TABLE mf_holdings ADD COLUMN IF NOT EXISTS first_bought date;

DO $$
DECLARE
    b record;
    ids text[];
    home text;
    nm text;
BEGIN
    FOR b IN SELECT m.user_id, m.portfolios FROM mf_books m WHERE jsonb_array_length(m.portfolios) > 0 LOOP
        ids := ARRAY(SELECT x ->> 'id' FROM jsonb_array_elements(b.portfolios) x);
        IF NOT EXISTS (SELECT 1 FROM mf_holding_lots l JOIN mf_holdings h ON h.id = l.holding_id WHERE h.user_id = b.user_id AND NOT (l.pf = ANY(ids))) THEN
            CONTINUE;
        END IF;
        IF 'main' = ANY(ids) THEN
            home := 'main';
        ELSIF array_length(ids, 1) >= 10 THEN
            home := ids[1];
        ELSE
            home := 'main';
            nm := 'My funds';
            IF EXISTS (SELECT 1 FROM jsonb_array_elements(b.portfolios) x WHERE lower(trim(x ->> 'name')) = 'my funds') THEN
                nm := 'My funds (earlier)';
            END IF;
            UPDATE mf_books SET portfolios = portfolios || jsonb_build_array(jsonb_build_object('id', 'main', 'name', nm)), updated_at = now()
             WHERE user_id = b.user_id;
        END IF;
        UPDATE mf_holding_lots l SET pf = home FROM mf_holdings h
         WHERE l.holding_id = h.id AND h.user_id = b.user_id AND NOT (l.pf = ANY(ids)) AND l.pf <> home;
    END LOOP;
END
$$;
