-- Task #663 (search pipeline S3, 13 Dec 2026): the compact facts a company page's crawler HTML shows (seo.company_facts, about 2 KB a company), kept
-- on their own so every company page carries its figures, not only the companies whose full report is stored. Written by finlit/seofacts.py whenever
-- a company's report is built (full or slim) and just before the nightly prune drops a stored report; read by the company page only when the company
-- has no stored report. Figures a visitor who is not signed in may see, each with its own date; no member data.
CREATE TABLE IF NOT EXISTS seo_facts (
    symbol     text        NOT NULL,
    statement  text        NOT NULL,
    facts      jsonb       NOT NULL,
    built_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, statement)
);
