-- Task #807 (FinLit AI plan A4, one document per listed company, finlit/company_docs.py): each listed company's document, built every night by
-- code from FinLit's public data (the D5 report builder, read as a visitor: the same for everyone), every figure traced, no outside model.
-- One row per company, replaced by each rebuild (the document is made again from data; nothing written by hand is kept here).
CREATE TABLE IF NOT EXISTS company_docs (
    symbol    text        PRIMARY KEY,
    title     text        NOT NULL,
    doc       jsonb       NOT NULL,
    figures   int         NOT NULL DEFAULT 0,
    traced    int         NOT NULL DEFAULT 0,
    built_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_docs_built ON company_docs (built_at);
