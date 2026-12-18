-- Task #791 (FinLit AI plan A12b, part of #790; the owner, 18 Dec 2026: "In the deep documents there should be also unlisted companies, not only
-- listed companies"): the unlisted companies of each industry and the figures they or their regulator REPORTED, each with its source. Filled by the
-- rule-based readers of finlit/unlisted/ (no outside AI model, free official sources only) and by the checked per-industry files of
-- docs/learn-deep/unlisted/<doc_id>.json; refreshed by the light night job `unlisted` (docs/JOBS.md). Nothing here is ever estimated, and nothing
-- here holds member data. Small: about a hundred companies and a few thousand figure rows a year.

-- unlisted_company: one row per company whose shares are not listed (private, foreign-owned, government, cooperative, subsidiary of a listed group,
-- IPO candidate; `ownership` may hold more than one, e.g. a public sector bank's fund house is government-owned and a listed group's subsidiary).
--   key            FinLit's own id ('tata-asset-management'), never reused
--   basic_industry NSE's basic industry name (finlit/data/nse_classification.json, FinLit's taxonomy); industry and doc_id follow from it
--   doc_id         the sub-industry document it belongs to ('A-B-financial-services--capital-markets--asset-management-company')
--   status         unlisted | listed (FinLit's own listed universe now holds it: kept for history, never shown as unlisted) | merged | closed
--   listed_symbol  the symbol when status is listed
--   basis          where the row's description and ownership come from (the editor's register, a per-industry file, MCA's master data)
CREATE TABLE IF NOT EXISTS unlisted_company (
    key             text PRIMARY KEY,
    name            text NOT NULL,
    cin             text,
    basic_industry  text NOT NULL,
    industry        text NOT NULL,
    doc_id          text NOT NULL,
    ownership       text[] NOT NULL DEFAULT '{}',
    parent          text,
    what            text NOT NULL DEFAULT '',
    aliases         text[] NOT NULL DEFAULT '{}',
    website         text,
    status          text NOT NULL DEFAULT 'unlisted' CHECK (status IN ('unlisted', 'listed', 'merged', 'closed')),
    listed_symbol   text,
    basis           text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (ownership <@ ARRAY['private', 'foreign_owned', 'government', 'cooperative', 'subsidiary_of_listed_group', 'ipo_candidate', 'not_checked']::text[])
);
CREATE INDEX IF NOT EXISTS unlisted_company_doc_idx ON unlisted_company (doc_id);
CREATE INDEX IF NOT EXISTS unlisted_company_aliases_idx ON unlisted_company USING gin (aliases);

-- unlisted_figure: one row per reported figure. A figure is never updated in place: a new value for the same company, measure, period and source
-- kind is a new row, and the old row gets superseded_at (both kept), so every change can be shown and checked. The store refuses a figure without
-- a link on its source family's hosts, an exact quote, a period, a value and a unit (finlit/unlisted/store.py; the columns below say the same).
--   measure       FinLit's measure key ('avg_aum_quarter', 'broadband_subscribers', 'revenue_from_operations'); label is its words
--   period        the period as the source writes it ('July - September 2026', 'October 2026', 'FY2026'); period_end its last day
--   source_kind   listed_debt_results | offer_document | regulator_table | industry_body | mca_master | annual_report | rating_rationale
--   source_name   the publisher in words ('AMFI, average AUM fund-wise'); link the address read; page its page in a PDF, NULL otherwise
--   quote         the exact words or table row the value was read from
--   source_sha    SHA-256 of the bytes read, so a later run can tell the source changed
CREATE TABLE IF NOT EXISTS unlisted_figure (
    id             bigserial PRIMARY KEY,
    company        text NOT NULL REFERENCES unlisted_company (key) ON UPDATE CASCADE,
    measure        text NOT NULL,
    label          text NOT NULL,
    period         text NOT NULL CHECK (length(period) > 0),
    period_end     date NOT NULL,
    value          numeric NOT NULL,
    unit           text NOT NULL CHECK (length(unit) > 0),
    source_kind    text NOT NULL CHECK (source_kind IN ('listed_debt_results', 'offer_document', 'regulator_table', 'industry_body', 'mca_master',
                                                        'annual_report', 'rating_rationale')),
    source_name    text NOT NULL,
    link           text NOT NULL CHECK (link LIKE 'https://%' OR link LIKE 'http://%'),
    page           integer,
    quote          text NOT NULL CHECK (length(quote) >= 3),
    source_sha     text,
    reader         text NOT NULL,                       -- the reader or file that wrote it ('amfi', 'trai', 'file:<doc_id>')
    fetched_at     timestamptz NOT NULL,
    superseded_at  timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS unlisted_figure_current ON unlisted_figure (company, measure, period_end, source_kind) WHERE superseded_at IS NULL;
CREATE INDEX IF NOT EXISTS unlisted_figure_company_idx ON unlisted_figure (company, period_end DESC);

-- unlisted_flag: a document to look at again because an unlisted figure in it is new or changed (as C1 flags a document whose figures moved).
-- The deep report builder reads the open flags of its doc_id and clears them (cleared_at) when it has rebuilt; nothing is removed.
CREATE TABLE IF NOT EXISTS unlisted_flag (
    id          bigserial PRIMARY KEY,
    doc_id      text NOT NULL,
    company     text NOT NULL,
    measure     text NOT NULL,
    period      text NOT NULL,
    kind        text NOT NULL CHECK (kind IN ('new', 'changed')),
    old_value   numeric,
    new_value   numeric NOT NULL,
    figure_id   bigint NOT NULL REFERENCES unlisted_figure (id),
    flagged_at  timestamptz NOT NULL DEFAULT now(),
    cleared_at  timestamptz
);
CREATE INDEX IF NOT EXISTS unlisted_flag_open_idx ON unlisted_flag (doc_id) WHERE cleared_at IS NULL;

-- unlisted_industry_total: an official count or total for a document's industry (the base of a "listed and unlisted" count or a market share:
-- RBI's number of commercial banks, AMFI's industry AUM), from the per-industry files' "totals" list (A12a). Official hosts only (no annual
-- report, no rating agency); never changed in place, like unlisted_figure.
CREATE TABLE IF NOT EXISTS unlisted_industry_total (
    id             bigserial PRIMARY KEY,
    doc_id         text NOT NULL,
    measure        text NOT NULL,
    label          text NOT NULL,
    period         text NOT NULL CHECK (length(period) > 0),
    period_end     date NOT NULL,
    value          numeric NOT NULL,
    unit           text NOT NULL CHECK (length(unit) > 0),
    source_kind    text NOT NULL CHECK (source_kind IN ('listed_debt_results', 'offer_document', 'regulator_table', 'industry_body', 'mca_master')),
    source_name    text NOT NULL,
    link           text NOT NULL CHECK (link LIKE 'https://%' OR link LIKE 'http://%'),
    page           integer,
    quote          text NOT NULL CHECK (length(quote) >= 3),
    source_sha     text,
    reader         text NOT NULL,
    fetched_at     timestamptz NOT NULL,
    superseded_at  timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS unlisted_industry_total_current ON unlisted_industry_total (doc_id, measure, period_end, source_kind)
    WHERE superseded_at IS NULL;

-- unlisted_source: one row per source family, its last read and what it gave, so the job asks each family only on its publication rhythm and the
-- Console and the scorecard can show freshness. state: ok | partial | failed | not_due | not_built (a family with no reliable reader yet, with why).
CREATE TABLE IF NOT EXISTS unlisted_source (
    family        text PRIMARY KEY,
    rhythm        text NOT NULL,
    state         text NOT NULL DEFAULT 'not_built',
    why           text,
    last_try      timestamptz,
    last_ok       timestamptz,
    last_period   text,
    last_link     text,                                  -- the newest document read (a TRAI release): not downloaded again while unchanged
    last_sha      text,
    figures       integer NOT NULL DEFAULT 0,
    companies     integer NOT NULL DEFAULT 0,
    unmatched     text[] NOT NULL DEFAULT '{}',          -- names the source gave that the register does not hold (for the editor; never guessed)
    updated_at    timestamptz NOT NULL DEFAULT now()
);

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON unlisted_company, unlisted_figure, unlisted_flag, unlisted_source, unlisted_industry_total TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE unlisted_figure_id_seq, unlisted_flag_id_seq, unlisted_industry_total_id_seq TO finlit_api;
    END IF;
END $$;
