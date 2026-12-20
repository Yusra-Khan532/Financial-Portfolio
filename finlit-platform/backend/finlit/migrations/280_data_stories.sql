-- Task #787: FinLit's monthly data stories (finlit/datastory.py). One row per story: its figures, worked out once from the stored scores on the first
-- read and kept, so the page, its CSV and its Markdown copy say the same thing all month. Nothing here is ever deleted by the code.
CREATE TABLE IF NOT EXISTS data_stories (
    slug         text        PRIMARY KEY,
    computed_at  timestamptz NOT NULL DEFAULT now(),
    figures      jsonb       NOT NULL
);
