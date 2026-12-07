-- Global Desk Part 5 (docs/WORLD.md, task #579): GDELT coverage and tone.
--
-- The world-gdelt job (world/coverage.py) reads GDELT 2.0's 15-minute Global Knowledge Graph files (English, and translingual: machine-translated
-- from 65 languages), streamed, and links each article to Part 2's entities and drivers (the matcher on the page title, GDELT's organisation names,
-- the article's main country, the drivers' GDELT themes and title phrases). Per entity or driver and IST day it keeps how many articles, from how
-- many outlets (sources: distinct web domains), and the article tone (GDELT's machine score of the wording) as a sum and a sum of squares, so the
-- average and the spread (standard deviation) come out exactly however many files were added. Nothing of the articles themselves is kept.

CREATE TABLE IF NOT EXISTS world_coverage_daily (
    kind        text             NOT NULL CHECK (kind IN ('entity', 'driver')),
    key         text             NOT NULL,                 -- an entities.id (co:RELIANCE, cty:IN ...) or a world_drivers.code (crude-oil ...)
    day         date             NOT NULL,                 -- the IST day of the 15-minute file
    articles    integer          NOT NULL DEFAULT 0,
    articles_tl integer          NOT NULL DEFAULT 0,       -- of which from the translingual file (written in another language)
    sources     integer          NOT NULL DEFAULT 0,       -- distinct outlets (web domains) that day
    tone_sum    double precision NOT NULL DEFAULT 0,
    tone_sq     double precision NOT NULL DEFAULT 0,
    tone_avg    double precision GENERATED ALWAYS AS (CASE WHEN articles > 0 THEN tone_sum / articles END) STORED,
    tone_sd     double precision GENERATED ALWAYS AS (CASE WHEN articles > 1 THEN sqrt(greatest(tone_sq / articles - (tone_sum / articles) ^ 2, 0)) END) STORED,
    updated_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, key, day)
);
CREATE INDEX IF NOT EXISTS world_coverage_daily_day ON world_coverage_daily (day, kind);

-- The outlets behind each row's `sources`, for the two days still open (today and yesterday, IST); older days are cleared by the job, their count
-- stays in world_coverage_daily.
CREATE TABLE IF NOT EXISTS world_coverage_domains (
    kind    text NOT NULL,
    key     text NOT NULL,
    day     date NOT NULL,
    domain  text NOT NULL,
    PRIMARY KEY (kind, key, day, domain)
);
CREATE INDEX IF NOT EXISTS world_coverage_domains_day ON world_coverage_domains (day);

-- Every 15-minute file counted, once: the job adds a file's articles in the same transaction that records it here, so a file is never counted twice
-- and a day can say how many of its 96 files were read.
CREATE TABLE IF NOT EXISTS world_gdelt_slices (
    lane     text        NOT NULL CHECK (lane IN ('en', 'tl')),
    slice_at timestamptz NOT NULL,
    day      date        NOT NULL,                         -- the IST day it was counted under
    rows     integer     NOT NULL,                         -- articles in the file
    linked   integer     NOT NULL,                         -- articles linked to at least one entity or driver
    keys     integer     NOT NULL,                         -- entities and drivers it added to
    bytes    integer     NOT NULL,                         -- size of the zip as downloaded
    ms       integer     NOT NULL,                         -- download and count time
    read_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (lane, slice_at)
);
CREATE INDEX IF NOT EXISTS world_gdelt_slices_day ON world_gdelt_slices (day, lane);

-- The DOC 2.0 API's own daily count and average tone for each driver's search (the last 3 months; the enrichment ported from the Trading Lab's
-- lab-global-tone work). Counted by GDELT over its full-text index, so it is never mixed with the file counts above: it gives a driver its 90-day
-- context from the first day, until the files have 30 days of their own.
CREATE TABLE IF NOT EXISTS world_tone_doc (
    driver   text             NOT NULL,
    day      date             NOT NULL,                    -- GDELT's day (UTC)
    articles integer,
    tone     double precision,
    read_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (driver, day)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON world_coverage_daily, world_gdelt_slices, world_tone_doc TO finlit_api;
    END IF;
END $$;
