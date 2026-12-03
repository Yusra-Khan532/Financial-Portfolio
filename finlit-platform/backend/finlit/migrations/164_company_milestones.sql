-- Task #496 (Chinmay Jain, 1 Dec 2026): the company history timeline in section 01 "Company description" of the company report.
-- Structured milestone data managed by the team in the Console (add, edit, remove, publish), never hard-coded cards and never written by a model:
-- the task's rule is "Never fabricate historical events, dates or achievements", so a milestone is shown only once a person publishes it, and it
-- can be published only with at least one source (finlit/milestones.py).
CREATE TABLE IF NOT EXISTS company_milestones (
    id            bigserial PRIMARY KEY,
    symbol        text NOT NULL,
    year          integer NOT NULL CHECK (year BETWEEN 1800 AND 2100),
    event_date    text,                                   -- an exact date when the source gives one (YYYY-MM-DD, YYYY-MM or free text such as "March 1977")
    category      text NOT NULL,                          -- Foundation, Expansion, Innovation, Transformation, ... (free text, short)
    title         text NOT NULL,
    summary       text NOT NULL,                          -- 20 to 35 words, shown on the card
    overview      text NOT NULL DEFAULT '',               -- 1. Historical Overview (the full description of the event)
    background    text NOT NULL DEFAULT '',               -- 2. Background and Context
    developments  jsonb NOT NULL DEFAULT '[]'::jsonb,     -- 3. Major Developments: [{"date": "...", "text": "..."}]
    achievements  jsonb NOT NULL DEFAULT '[]'::jsonb,     -- 4. Important Achievements: ["...", ...]
    significance  text NOT NULL DEFAULT '',               -- 5. Historical Significance
    images        jsonb NOT NULL DEFAULT '[]'::jsonb,     -- 6. [{"url", "caption", "credit"}]
    documents     jsonb NOT NULL DEFAULT '[]'::jsonb,     -- 6. [{"url", "title"}] archival documents and related links
    sources       jsonb NOT NULL DEFAULT '[]'::jsonb,     -- 7. [{"title", "url", "publisher", "date"}]: at least one to publish
    display_order integer NOT NULL DEFAULT 0,
    published     boolean NOT NULL DEFAULT false,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    updated_by    text
);
CREATE INDEX IF NOT EXISTS company_milestones_symbol ON company_milestones (symbol, published, display_order, year);
