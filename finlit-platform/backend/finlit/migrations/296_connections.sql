-- Task #811 (FinLit AI plan D4, the connection map, finlit/connections.py): links between a company and its industry, the raw materials, customer
-- groups, policies and indicators its own filings name, and an industry's links summed over its companies. Built nightly by rules (no model);
-- each filing link keeps up to two exact sentences with their document and page. Rebuilt in place (one row per link).
CREATE TABLE IF NOT EXISTS connections (
    a_kind     text        NOT NULL CHECK (a_kind IN ('company', 'industry')),
    a_id       text        NOT NULL,
    rel        text        NOT NULL,
    b_kind     text        NOT NULL CHECK (b_kind IN ('industry', 'raw_material', 'customer', 'policy', 'indicator', 'company')),
    b_id       text        NOT NULL,
    weight     int         NOT NULL DEFAULT 1,
    evidence   jsonb       NOT NULL DEFAULT '[]'::jsonb,
    source     text        NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (a_kind, a_id, rel, b_kind, b_id)
);
CREATE INDEX IF NOT EXISTS connections_b ON connections (b_kind, b_id);
