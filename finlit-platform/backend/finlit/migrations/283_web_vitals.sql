-- Real-visitor page speed (Core Web Vitals), task #672 (launch pipeline L6, part 1). Measured in the visitor's own browser by the website (frontend
-- lib/vitals.ts), for a sample of page loads, and kept here ONLY as daily counts: no single measurement is stored, so there is nothing raw to clear.
-- One row per India day, page type, screen size, measure, rating and value bucket, with how many page loads fell in it (finlit/vitals.py). The p75
-- (the value three in four page loads beat, as Google's Core Web Vitals report reads it) is worked out from these counts.
-- Nothing that identifies a person: no address, no query, no member id, no IP address, no browser string; only the page TYPE (home, company, fund,
-- glossary, ...), phone- or desktop-sized, the measure and its bucket.
CREATE TABLE IF NOT EXISTS web_vitals (
    day     date     NOT NULL,                                       -- India date (Asia/Kolkata)
    kind    text     NOT NULL,                                       -- page type: home, company, fund, glossary, sectors, ... (finlit/vitals.py kind_of)
    device  text     NOT NULL CHECK (device IN ('mobile', 'desktop')),
    metric  text     NOT NULL CHECK (metric IN ('lcp', 'inp', 'cls', 'fcp', 'ttfb')),
    rating  text     NOT NULL CHECK (rating IN ('good', 'needs-improvement', 'poor')),
    bucket  smallint NOT NULL,                                       -- value bucket (finlit/vitals.py bucket_of): about 7% wide
    n       integer  NOT NULL DEFAULT 0,                             -- page loads measured in this bucket
    PRIMARY KEY (day, kind, device, metric, rating, bucket)
);
CREATE INDEX IF NOT EXISTS web_vitals_day_idx ON web_vitals (day);
