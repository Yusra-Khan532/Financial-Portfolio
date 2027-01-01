-- Task #957 (My investments report): one copy of a member's report per month, kept as it was, and the switch that opens the report to members.
--
-- report_copies: written once by the job report-copies on the 1st of the month (finlit/myreport/copies.py), never changed and never pruned. body is the
--   whole answer (gzip JSON) made with every right and cut to the member's plan when it is read. Holds rupee amounts like the member's own lists: read only
--   by its member (/api/me/report?copy=), in the nightly backup, never in a log. Removed with the account, or when the member asks for it on Clear portfolio.
-- Size: see docs/STORAGE.md.
CREATE TABLE IF NOT EXISTS report_copies (
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    month      date        NOT NULL,            -- the 1st of the month it is about
    as_of      jsonb       NOT NULL,            -- {"shares": "2026-12-31", "etfs": ..., "funds": ..., "files": ..., "views": ["all", "eq", "fd"]}: the days of its prices, and which views it holds
    plan       text        NOT NULL,            -- the plan on that day
    scores     jsonb       NOT NULL,            -- {"scores": {name: score}, "rows": {symbol or scheme code: score}}, for the change marks
    body       bytea       NOT NULL,            -- {"views": {"all" | "eq" | "fd": answer}}, gzip
    version    integer     NOT NULL DEFAULT 1,  -- the shape of the answer, so an old copy can still be drawn
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, month)
);
INSERT INTO feature_flags (name, enabled) VALUES ('my_report', false) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, DELETE ON report_copies TO finlit_api;     -- the member's own: read, and removed only when the member asks (Clear portfolio)
    END IF;
END $$;
