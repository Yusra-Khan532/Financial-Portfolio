-- Task #460: stored daily history of every MCX commodity on the site (finlit/commodity_history.py, job `commodity-history`).
--
-- commodity_daily: one candle per commodity per MCX session, from Dhan's historical daily candles (segment MCX_COMM, instrument FUTCOM,
--   expiry code 0: the near-month series). Prices are in the exchange's own quote unit (GOLD: rupees per 10 g, SILVER: per kg, KAPAS: per 20 kg ...,
--   see finlit/commodity_specs.py); the API converts for display, the table never does.
--   contract     the near-month contract the day belongs to (DISPLAY_NAME, e.g. "GOLD FEB FUT"); NULL when the contract behind the day is not known
--   security_id  the Dhan contract that was asked for the series this candle came from
--   source       'dhan:near-month'  the candle comes from the series of `contract`, the contract that was nearest to expiry on that day
--                'dhan:continuous'  Dhan's near-month series, which joins one contract to the next at each expiry: the contract behind the day is not
--                                   recorded (the days before the first contract this table has seen expire), so the prices may be spliced across contracts
--   roll         true on the first day of a new contract (the stored day before it named a different contract): prices are not comparable across it
--   volume, oi   as Dhan reports them (contracts), oi the day's closing open interest
--   Why not commodity_snapshots (migration 054): that table holds ONE value per (day, symbol, kind) and is the international vendor's day close
--   (kind 'intl_usd', written by commodities.Worker._merge; empty while no metals.dev / MetalpriceAPI key is set). A futures candle needs open, high,
--   low, close, volume, open interest, the contract and the source, and must never be mixed with the vendor's spot closes, so it has its own table.
-- commodity_contracts_seen: every MCX contract the job has seen in Dhan's instrument file, kept after it expires, so a day can be tied to the contract
--   that was nearest to expiry on it. dhan_commodity_contracts is replaced at every load of the file and forgets expired contracts.
-- commodity_history_state: per commodity, when the job last asked Dhan and whether it worked (the job resumes from here and its probe reads it).
CREATE TABLE IF NOT EXISTS commodity_daily (
    code        text NOT NULL,
    day         date NOT NULL,
    contract    text,
    security_id text,
    open        numeric,
    high        numeric,
    low         numeric,
    close       numeric NOT NULL CHECK (close > 0),
    volume      bigint,
    oi          bigint,
    source      text NOT NULL CHECK (source IN ('dhan:near-month', 'dhan:continuous')),
    roll        boolean NOT NULL DEFAULT false,
    loaded_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (code, day)
);

CREATE TABLE IF NOT EXISTS commodity_contracts_seen (
    security_id  text PRIMARY KEY,
    symbol       text NOT NULL,
    display_name text NOT NULL,
    expiry       date NOT NULL,
    first_seen   date NOT NULL DEFAULT current_date
);
CREATE INDEX IF NOT EXISTS commodity_contracts_seen_symbol ON commodity_contracts_seen (symbol, expiry);

CREATE TABLE IF NOT EXISTS commodity_history_state (
    code      text PRIMARY KEY,
    last_try  timestamptz,
    last_ok   timestamptz,
    rows      integer NOT NULL DEFAULT 0,
    note      text
);
