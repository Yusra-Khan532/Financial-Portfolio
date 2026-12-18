-- FinLit AI plan F3, filings part 2 (local modes; the owner, 18 Dec 2026: FinLit must not depend on outside AI): each document's industry KPIs read
-- by rules, without an outside model (finlit/ask/kpis_local.py), checked like the model's values (kpis.check) and compared with the model's
-- values of the same document (task #763's company_kpis), so the switch to local mode (plan F2) is decided on measured numbers.
--   vals     the values the rules kept: [{measure, period, periodEnd, value, unit, valueStd, unitStd, page, quote}]
--   checks   what kpis.check kept and dropped
--   rules    kpis_local.RULES; a change of rules reads the document again
--   compare  against the model's values where it read the document: found, agreeing within 0.5%, recall and agreement shares
-- Kept apart from company_kpis: the website's figures are unchanged until the team switches the feature to local mode. No member data; nothing
-- is removed (one row per document of the five industries, a few KB each, estimate).
CREATE TABLE IF NOT EXISTS doc_kpis_local (
    link      text        PRIMARY KEY,
    symbol    text,
    industry  text,
    kind      text,
    filed     date,
    vals      jsonb       NOT NULL,
    checks    jsonb       NOT NULL,
    rules     text        NOT NULL,
    compare   jsonb,
    made_at   timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_kpis_local TO finlit_api;
    END IF;
END $$;
