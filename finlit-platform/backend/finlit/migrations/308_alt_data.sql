-- Task #826 (FinLit AI plan A9): official alternate data by month (finlit/altdata/): GST collections (the GST Network's monthly release),
-- vehicle registrations (FADA's monthly retail data, compiled from VAHAN), mutual fund flows (AMFI's monthly report, FinLit's own copy) and
-- UPI (NPCI and RBI refuse automated readers: recorded in alt_source with the reason).
--
-- alt_point: one value per series, month and source link. A value is never changed in place: a release that revises a month adds a row and
--   sets superseded_at on the old one, so every figure FinLit showed stays on record. month is the first day of the month the figure is for;
--   published the date the source gives (else the day it was read); link the official page or file; checked the sum the reader verified.
-- alt_source: one row per family: its state (ok, refused, not_reachable, failed, waiting), why, the last try and success, the newest month and
--   link read, the links already read (so a release is fetched once).
-- Size: about 15 series x 12 months a year: a few hundred rows a year (kilobytes). Nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS alt_point (
    id            bigserial   PRIMARY KEY,
    series        text        NOT NULL,
    month         date        NOT NULL CHECK (extract(day FROM month) = 1),
    value         numeric     NOT NULL,
    unit          text        NOT NULL,
    family        text        NOT NULL,
    link          text        NOT NULL,
    published     date,
    checked       text,
    read_at       timestamptz NOT NULL DEFAULT now(),
    superseded_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS alt_point_current_idx ON alt_point (series, month) WHERE superseded_at IS NULL;
CREATE INDEX IF NOT EXISTS alt_point_series_idx ON alt_point (series, month DESC);

CREATE TABLE IF NOT EXISTS alt_source (
    family      text        PRIMARY KEY,
    state       text        NOT NULL CHECK (state IN ('ok', 'refused', 'not_reachable', 'failed', 'waiting')),
    why         text,
    last_try    timestamptz,
    last_ok     timestamptz,
    last_month  date,
    last_link   text,
    seen_links  text[]      NOT NULL DEFAULT '{}',
    points      integer     NOT NULL DEFAULT 0
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON alt_point, alt_source TO finlit_api;
    END IF;
END $$;
