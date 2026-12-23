-- Task #884 (FinLit AI plan A8 gap: trade policy and tariffs): official trade-policy notices (finlit/tradepolicy/), one row per notice:
-- DGFT's notifications, public notices and trade notices (https://www.dgft.gov.in/CP/?opt=notification, public-notice, trade-notice).
-- CBIC's customs tariff notifications are recorded as refused in trade_source (its certificate chain does not verify; never got round).
--
-- trade_notice: one row per official notice, as published: its family (source), number and year, title, date of issue and the link to the
--   official document; the HS codes and chapters its title states, the Learn industries those chapters map to (finlit/tradepolicy/
--   hs_chapters.json; an unmapped chapter maps to none), when FinLit first saw it and the SHA-256 of the row's source cells. A notice is never
--   changed in place (the trigger below refuses an UPDATE); a corrigendum is its own row (kind 'corrigendum') naming the notice it corrects
--   (corrects: that notice's number) and linked to it (corrects_id) when that notice is held. New notices only: (family, number, year) once.
-- trade_source: one row per family: its state (ok, refused, not_reachable, failed, waiting), why, the last try and success, the list pages
--   read, the rows listed and refused on the last good read, and how many notices it has added.
-- Size: DGFT lists about 230 notifications and 180 public notices over three years (20 Dec 2026): a few hundred rows a year, kilobytes each
--   (docs/STORAGE.md). Nothing is removed.
CREATE TABLE IF NOT EXISTS trade_notice (
    id          bigserial   PRIMARY KEY,
    family      text        NOT NULL,
    kind        text        NOT NULL CHECK (kind IN ('notice', 'corrigendum')),
    number      text        NOT NULL CHECK (number <> ''),
    number_key  text        NOT NULL,
    year        text,
    year_key    text        NOT NULL,
    title       text        NOT NULL CHECK (title <> ''),
    issued      date        NOT NULL,
    link        text        NOT NULL CHECK (link LIKE 'https://%'),
    hs_codes    text[]      NOT NULL DEFAULT '{}',
    hs_chapters smallint[]  NOT NULL DEFAULT '{}',
    industries  text[]      NOT NULL DEFAULT '{}',
    corrects    text,
    corrects_id bigint      REFERENCES trade_notice (id),
    listed_at   timestamp,
    first_seen  timestamptz NOT NULL DEFAULT now(),
    source_sha  text        NOT NULL,
    UNIQUE (family, number_key, year_key)
);
CREATE INDEX IF NOT EXISTS trade_notice_issued_idx ON trade_notice (issued DESC, id DESC);
CREATE INDEX IF NOT EXISTS trade_notice_industries_idx ON trade_notice USING gin (industries);

CREATE OR REPLACE FUNCTION trade_notice_no_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'trade_notice rows are never changed in place (task #884): a corrigendum is its own row';
END $$;
DROP TRIGGER IF EXISTS trade_notice_no_update ON trade_notice;
CREATE TRIGGER trade_notice_no_update BEFORE UPDATE ON trade_notice FOR EACH ROW EXECUTE FUNCTION trade_notice_no_update();

CREATE TABLE IF NOT EXISTS trade_source (
    family       text        PRIMARY KEY,
    state        text        NOT NULL CHECK (state IN ('ok', 'refused', 'not_reachable', 'failed', 'waiting')),
    why          text,
    last_try     timestamptz,
    last_ok      timestamptz,
    links_read   text[]      NOT NULL DEFAULT '{}',
    rows_listed  integer     NOT NULL DEFAULT 0,
    rows_refused integer     NOT NULL DEFAULT 0,
    notices      integer     NOT NULL DEFAULT 0
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON trade_notice, trade_source TO finlit_api;
    END IF;
END $$;
