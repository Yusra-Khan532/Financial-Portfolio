-- Task #562 (6 Dec 2026): NSDL's fortnightly sector-wise FPI report (finlit/flows_sectors.py, worker refresh-fpi-sectors, job fpi-sectors).
-- fpi_sector_reports: one row per fortnight FinLit looked for, with what happened (ok, missing: not posted or not listed yet, failed: the page
-- could not be read or did not add up), the reason in plain words and when it was checked, so a missing fortnight is shown with its reason.
-- fpi_sector_flows: the sectors of each report read, Rs crore and US$ million as NSDL prints them (net investment in the fortnight; the equity
-- holdings, AUC, at its end). NULL when NSDL prints no figure; never estimated.
CREATE TABLE IF NOT EXISTS fpi_sector_reports (
    fortnight_end   date        PRIMARY KEY,
    fortnight_start date        NOT NULL,
    status          text        NOT NULL CHECK (status IN ('ok', 'missing', 'failed')),
    reason          text,
    url             text,
    sectors         integer     NOT NULL DEFAULT 0,
    checked_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT fpi_sector_reports_span CHECK (fortnight_start <= fortnight_end)
);
CREATE TABLE IF NOT EXISTS fpi_sector_flows (
    fortnight_end     date             NOT NULL REFERENCES fpi_sector_reports (fortnight_end) ON DELETE CASCADE,
    pos               integer          NOT NULL,
    sector            text             NOT NULL,
    equity_net_cr     double precision,
    equity_net_usd_mn double precision,
    equity_auc_cr     double precision,
    total_net_cr      double precision,
    is_total          boolean          NOT NULL DEFAULT false,
    PRIMARY KEY (fortnight_end, sector)
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON fpi_sector_reports, fpi_sector_flows TO finlit_api;
    END IF;
END
$$;
