-- Task #655: the mutual fund red flags (the "Mutual Fund Red-Flag Rulebook", 12 Dec 2026). Flags sit beside the fund's score and never change it.
--
-- mf_flag_thresholds  every Amber / Red / Watch trigger and setting of the rulebook, one row per (flag ID, asset class, level, param). Filled once from
--                     finlit/mfflags/defaults.py (rows that exist are never overwritten), then tuned here without a code change.
-- mf_red_flags        each scheme family's flags from the latest nightly run: `flags` the triggered ones (ID, level, the fund's own value, data date,
--                     plain sentence, critical), `not_enough` the rules the fund is too young for ("Not enough history").
-- mf_flag_history     values FinLit did not keep before (direct TER, benchmark, managers, category, large / mid / small mix): one row each time a
--                     value is first seen or changes, from the first run on, for the rules that need a history (C3, C4, P10, M1, M4, M9, E2).
CREATE TABLE IF NOT EXISTS mf_flag_thresholds (
    flag_id     text NOT NULL,
    asset_class text NOT NULL,
    level       text NOT NULL CHECK (level IN ('amber', 'red', 'watch', 'param')),
    param       text NOT NULL,
    value       double precision NOT NULL,
    note        text,
    updated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (flag_id, asset_class, level, param)
);

CREATE TABLE IF NOT EXISTS mf_red_flags (
    fkey        text PRIMARY KEY,
    code        integer,                  -- the scheme the figures were read from (direct-plan growth where there is one)
    ckey        text,                     -- the SEBI sub-category key the fund was compared within
    flags       jsonb NOT NULL DEFAULT '[]'::jsonb,
    not_enough  jsonb NOT NULL DEFAULT '[]'::jsonb,
    n_red       integer NOT NULL DEFAULT 0,
    n_amber     integer NOT NULL DEFAULT 0,
    n_watch     integer NOT NULL DEFAULT 0,
    n_critical  integer NOT NULL DEFAULT 0,
    computed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mf_flag_history (
    fkey  text NOT NULL,
    kind  text NOT NULL,                  -- ter_direct | benchmark | managers | category | mix
    day   date NOT NULL,                  -- the day the value was first seen (mix: the portfolio's month-end)
    value jsonb NOT NULL,
    PRIMARY KEY (fkey, kind, day)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON mf_flag_thresholds, mf_red_flags, mf_flag_history TO finlit_api;
    END IF;
END
$$;
