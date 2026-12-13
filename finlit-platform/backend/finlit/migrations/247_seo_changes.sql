-- Task #664 (search pipeline S4, part 1, 13 Dec 2026): when a company page's own figures last changed, and which addresses IndexNow was told about.
-- seo_facts.facts_hash is a digest of the facts that do not move with the price (finlit/seofacts.py digest: the latest quarter, five years, owners,
-- peers, dividend, identity and the statement-based ratios); changed_at moves only when that digest changes, so a report rebuilt every night with a
-- new price is not a change. A row kept before this migration has no digest: its first build after it learns the digest and keeps changed_at empty
-- (the date it last changed is not known; the first IndexNow run sends every address once anyway).
ALTER TABLE seo_facts ADD COLUMN IF NOT EXISTS facts_hash text;
ALTER TABLE seo_facts ADD COLUMN IF NOT EXISTS changed_at timestamptz;

-- One row per public address sent to IndexNow (finlit/indexnow.py), with when it was last sent. The job sends an address that is in the sitemap
-- and was never sent, or a company page whose facts changed after it was sent. Addresses only; no member data.
CREATE TABLE IF NOT EXISTS indexnow_sent (
    path     text        PRIMARY KEY,
    sent_at  timestamptz NOT NULL
);
