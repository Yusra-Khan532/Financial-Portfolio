-- Task #814 (FinLit AI plan F6, docs/finlit-ai/NO-API.md): our own writer on free machines through the offload contract (world/offload).
-- own_writer_packs: tonight's questions and the lines of FinLit's own data on each (read as the Free plan sees FinLit: never a member's data or a
--   paid plan's figures), which go to the runner; the reads stay here for the figure check. Replaced each night in one transaction.
-- own_answers: every answer the runner sent, kept (every figure traced, the advice, judgement and direction checks passed) or dropped with the
--   reason; 14 days kept. Nothing here is shown to a member until the drill has scored the kept answers at least equal to outside mode.
-- own_writer_scores: the drill's daily score of the kept answers against outside mode (the bank's own code checks; no model grades).
CREATE TABLE IF NOT EXISTS own_writer_packs (
    key        text PRIMARY KEY,
    question   text NOT NULL,
    source     text NOT NULL CHECK (source IN ('asked', 'h2h', 'bank')),
    asked      integer NOT NULL DEFAULT 0,
    facts      jsonb NOT NULL,
    reads      jsonb NOT NULL,
    named      text[] NOT NULL DEFAULT '{}',
    facts_hash text NOT NULL,
    cover      real NOT NULL DEFAULT 1,   -- share of the question's own words the facts hold; below writer.COVER the model never sees it
    as_of      date NOT NULL,
    built_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS own_answers (
    id             bigserial PRIMARY KEY,
    key            text NOT NULL,
    question       text NOT NULL,
    run_id         text NOT NULL,
    writer         text NOT NULL CHECK (writer IN ('model', 'facts')),
    model          text NOT NULL,
    prompt_version text NOT NULL DEFAULT '',
    text           text NOT NULL,
    status         text NOT NULL CHECK (status IN ('kept', 'dropped')),
    reason         text NOT NULL DEFAULT '',
    figures        integer NOT NULL DEFAULT 0,
    traced         integer NOT NULL DEFAULT 0,
    facts_hash     text NOT NULL,
    sources        jsonb NOT NULL DEFAULT '[]',
    seconds        real,
    tokens         integer,
    as_of          date NOT NULL,
    written_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, key)
);
CREATE INDEX IF NOT EXISTS own_answers_key_idx ON own_answers (key, written_at DESC);
CREATE INDEX IF NOT EXISTS own_answers_written_idx ON own_answers (written_at);

CREATE TABLE IF NOT EXISTS own_writer_scores (
    day         date PRIMARY KEY,
    answers     integer NOT NULL DEFAULT 0,
    overlap     integer NOT NULL DEFAULT 0,
    own         real,
    outside     real,
    gap         real,
    kept        integer NOT NULL DEFAULT 0,
    dropped     integer NOT NULL DEFAULT 0,
    outside_run integer,
    recorded_at timestamptz NOT NULL DEFAULT now()
);
