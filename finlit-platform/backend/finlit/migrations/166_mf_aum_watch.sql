-- Task #497: the mutual fund AUM watch (the team's "AUM watch: unusual changes" brief of 1 Dec 2026).
--
-- mf_aum_month  month-end AUM of each scheme family, in rupees crore, from AMFI's fund-performance list ("Daily AUM") read for the last working day of
--               the month. One row per family and month; `grp` is AMFI's sub-category (maturity:category:sub-category id) and `grp_name` its name, the
--               "similar funds" the move is judged against. Filled by the portfolios job's aum-history step (finlit/mfaum.py).
-- mf_aum_watch  each family's verdict from the latest stored month: `flag` holds the alert (direction, since, how much, similar funds, its usual
--               month, still moving or moved then held) or is NULL; `why` says why a fund is not judged (too little history, too few similar funds,
--               too small) or that its AUM moved in line. Rewritten whole after every aum-history step.
CREATE TABLE IF NOT EXISTS mf_aum_month (
    fkey       text NOT NULL,
    month      date NOT NULL,                 -- first day of the month
    day        date NOT NULL,                 -- the day AMFI's figure is for (the month's last working day)
    aum_crore  double precision NOT NULL,
    grp        text NOT NULL,
    grp_name   text NOT NULL,
    name       text,                          -- AMFI's scheme name that month
    fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (fkey, month)
);
CREATE INDEX IF NOT EXISTS mf_aum_month_month_idx ON mf_aum_month (month);

CREATE TABLE IF NOT EXISTS mf_aum_months (
    month      date PRIMARY KEY,
    day        date,
    schemes    integer NOT NULL DEFAULT 0,
    families   integer NOT NULL DEFAULT 0,
    fetched_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mf_aum_watch (
    fkey        text PRIMARY KEY,
    asof_month  date NOT NULL,
    flag        jsonb,
    why         text,
    computed_at timestamptz NOT NULL DEFAULT now()
);
