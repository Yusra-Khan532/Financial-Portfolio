-- Global Desk Part 13b (docs/WORLD.md D81-D84, task #638, 10 Dec 2026): cited extraction of company exposure figures from stored annual reports.
--
-- The job exposure-extract (finlit/world/exposure_extract.py) reads each annual report FinLit stores (document_pages, kind 'Annual report'), picks
-- the few pages most likely to carry an exposure disclosure by keyword and table cues (no model), and asks the AI router (Part 23, task 'extract')
-- for each figure with its page and the exact quoted span. Every quote is checked against the stored page (Part 13a's check); only figures whose
-- quote is found go into company_exposure, as figures waiting for review. Nothing here is a company fact until an administrator accepts it.
--
-- Three tables:
--   exposure_extract_runs     one row per run of the job: what it read, the calls and tokens it used, what it proposed, held and rejected, and why
--                             it waited when it did (the day's free calls used, no provider ready).
--   exposure_extract_reports  one row per report pass: the report, the pages chosen and why, the prompt and rule versions, the provider, the
--                             tokens and the outcome. The same pages are never sent twice for the same prompt and rule version (the unique key).
--   exposure_extract_items    one row per figure the model gave: what it said, the outcome (proposed, held, rejected, duplicate) and the reason,
--                             and the company_exposure row it became.

CREATE TABLE IF NOT EXISTS exposure_extract_runs (
    id              bigserial   PRIMARY KEY,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    status          text        NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'ok', 'waiting', 'failed')),
    waiting         text        NOT NULL DEFAULT '',          -- why it stopped early: the day's free calls used, no provider ready
    reports_read    integer     NOT NULL DEFAULT 0,           -- reports whose pages were chosen (with or without a call)
    reports_sent    integer     NOT NULL DEFAULT 0,           -- reports sent to a provider that answered
    no_pages        integer     NOT NULL DEFAULT 0,           -- reports with no page that carries a cue
    calls           integer     NOT NULL DEFAULT 0,
    tokens_in       integer     NOT NULL DEFAULT 0,
    tokens_out      integer     NOT NULL DEFAULT 0,
    proposed        integer     NOT NULL DEFAULT 0,
    held            integer     NOT NULL DEFAULT 0,
    rejected        integer     NOT NULL DEFAULT 0,
    duplicates      integer     NOT NULL DEFAULT 0,
    providers       jsonb       NOT NULL DEFAULT '{}'::jsonb, -- provider id -> calls answered in this run
    prompt_version  text        NOT NULL,
    rule_version    text        NOT NULL,
    note            text        NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS exposure_extract_runs_recent ON exposure_extract_runs (started_at DESC);

CREATE TABLE IF NOT EXISTS exposure_extract_reports (
    id              bigserial   PRIMARY KEY,
    link            text        NOT NULL,                     -- document_pages.link
    symbol          text        NOT NULL,
    fy              integer     NOT NULL CHECK (fy BETWEEN 2000 AND 2100),
    doc_read_at     timestamptz,                              -- document_pages.read_at when this pass read it (a re-stored report is looked at again)
    doc_pages       integer     NOT NULL DEFAULT 0,
    page_hash       text        NOT NULL,                     -- SHA-256 of the chosen pages' numbers and text
    prompt_version  text        NOT NULL,
    rule_version    text        NOT NULL,
    pages           integer[]   NOT NULL DEFAULT '{}',
    selection       jsonb       NOT NULL DEFAULT '[]'::jsonb, -- [{page, score, types, cues, table}] why each page was chosen
    state           text        NOT NULL CHECK (state IN ('done', 'no_pages', 'failed')),  -- a report that waited for quota has no row yet
    reason          text        NOT NULL DEFAULT '',
    attempts        integer     NOT NULL DEFAULT 0,
    provider        text,                                     -- ai_providers.id that answered
    provider_label  text,
    calls           integer     NOT NULL DEFAULT 0,
    tokens_in       integer     NOT NULL DEFAULT 0,
    tokens_out      integer     NOT NULL DEFAULT 0,
    tokens_estimated boolean    NOT NULL DEFAULT false,       -- the provider gave no count: about 4 characters a token
    proposed        integer     NOT NULL DEFAULT 0,
    held            integer     NOT NULL DEFAULT 0,
    rejected        integer     NOT NULL DEFAULT 0,
    duplicates      integer     NOT NULL DEFAULT 0,
    not_disclosed   text[]      NOT NULL DEFAULT '{}',        -- the types the model said the pages do not disclose
    tried           jsonb       NOT NULL DEFAULT '[]'::jsonb, -- the router's attempts: provider, outcome, detail (never the prompt or answer)
    run_id          bigint      REFERENCES exposure_extract_runs (id) ON DELETE SET NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (link, page_hash, prompt_version, rule_version)
);
CREATE INDEX IF NOT EXISTS exposure_extract_reports_link ON exposure_extract_reports (link, prompt_version, rule_version);
CREATE INDEX IF NOT EXISTS exposure_extract_reports_recent ON exposure_extract_reports (updated_at DESC);

CREATE TABLE IF NOT EXISTS exposure_extract_items (
    id              bigserial   PRIMARY KEY,
    report_id       bigint      NOT NULL REFERENCES exposure_extract_reports (id) ON DELETE CASCADE,
    run_id          bigint      REFERENCES exposure_extract_runs (id) ON DELETE SET NULL,
    symbol          text        NOT NULL,
    fy              integer,
    type            text        NOT NULL DEFAULT '',
    metric          text        NOT NULL DEFAULT '',
    value           numeric,
    value_text      text,
    unit            text        NOT NULL DEFAULT '',
    page            integer,
    quote           text        NOT NULL DEFAULT '' CHECK (length(quote) <= 2000),
    confidence      numeric     CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 1),
    outcome         text        NOT NULL CHECK (outcome IN ('proposed', 'held', 'rejected', 'duplicate')),
    reason          text        NOT NULL DEFAULT '',
    exposure_id     bigint,                                   -- company_exposure.id of the waiting figure it became (proposed or held)
    provider        text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS exposure_extract_items_report ON exposure_extract_items (report_id);
CREATE INDEX IF NOT EXISTS exposure_extract_items_exposure ON exposure_extract_items (exposure_id) WHERE exposure_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS exposure_extract_items_recent ON exposure_extract_items (created_at DESC, outcome);

-- Two more units for company figures: rupees in million and in lakh. Many annual reports print their notes in them; a figure is stored as the page
-- prints it, never converted (a converted figure would no longer be written in its quote). The check is replaced, never loosened otherwise.
ALTER TABLE company_exposure DROP CONSTRAINT IF EXISTS company_exposure_unit_check;
ALTER TABLE company_exposure ADD CONSTRAINT company_exposure_unit_check
    CHECK (unit IN ('pct', 'inr_cr', 'inr_mn', 'inr_lakh', 'usd_mn', 'count', 'text'));

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON exposure_extract_runs, exposure_extract_reports, exposure_extract_items TO finlit_api;
    END IF;
END $$;
