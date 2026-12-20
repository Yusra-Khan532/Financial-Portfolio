-- Task #797 part 3 (FinLit AI plan A12b, offer documents): the documents a source family has already tried, read or refused, so a document is
-- downloaded once (SEBI's abridged prospectuses: a refused one, e.g. a table drawn without text, is not fetched again every run). Small: a few
-- hundred addresses a year. Migration 292 may already be applied on the server, so this is its own migration.
ALTER TABLE unlisted_source ADD COLUMN IF NOT EXISTS seen_links text[] NOT NULL DEFAULT '{}';
