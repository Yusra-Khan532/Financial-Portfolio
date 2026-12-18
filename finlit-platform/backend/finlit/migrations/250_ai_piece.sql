-- Task #760 (FinLit AI plan B2, "better pieces"): the Learn docs cut into pieces at their own sub-headings, for FinLit AI's search.
-- ai_chunk keeps one row per section (the keyword tool /api/learn/ai reads it as before). ai_piece cuts the same sections smaller: each <h3>/<h4>
-- part, each drop-down (a company profile, a question and its answer) and each run of about 220 words of a longer part is one row, a long table
-- cut every 12 rows with its header row again (finlit/learn/chunker.py pieces()). Each row keeps its doc, section, heading, access and as-of date,
-- so a search returns the one company snapshot or the one risk a question is about, and cites it exactly. The loader rebuilds a doc's rows in the
-- same transaction as its sections and chunks, with the same page version, so the page, the chunks and the pieces never disagree.
--   tsv      the words to search (english stemming): heading weight A, text B, table rows C, made by the loader
--   symbols  the NSE symbols the piece links to (/stocks/<symbol>), so a question about a company finds its snapshot
--   embed_sha  the sha of what our own model reads for the piece (its context line and text, chunker.embed_sha): the own-embed job (task #759)
--            makes a piece's vector again only when this changed
-- own_vectors rows with src 'learn' refer to ai_piece.piece_id from this migration on (the own-embed job, task #759).
-- Public Learn text only: nothing here holds member data. A doc's pieces go with it.
CREATE TABLE IF NOT EXISTS ai_piece (
    piece_id      text        PRIMARY KEY,                -- 'A-I-...:full#cos~3', 'B05#glance~1'
    chunk_id      text        NOT NULL,                   -- the section's ai_chunk row
    doc_id        text        NOT NULL REFERENCES doc ON DELETE CASCADE,
    view          text        NOT NULL DEFAULT 'quick',
    section_key   text        NOT NULL,
    piece_no      smallint    NOT NULL,
    heading       text        NOT NULL,
    access        text        NOT NULL CHECK (access IN ('free', 'paid')),
    as_of         timestamptz NOT NULL,
    text          text        NOT NULL,
    table_rows    text[]      NOT NULL DEFAULT '{}',
    symbols       text[]      NOT NULL DEFAULT '{}',
    tokens_est    integer     NOT NULL,
    page_version  integer     NOT NULL,
    embed_sha     text        NOT NULL,
    tsv           tsvector    NOT NULL
);
CREATE INDEX IF NOT EXISTS ai_piece_doc_idx ON ai_piece (doc_id, view);
CREATE INDEX IF NOT EXISTS ai_piece_tsv_idx ON ai_piece USING gin (tsv);
CREATE INDEX IF NOT EXISTS ai_piece_symbols_idx ON ai_piece USING gin (symbols);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON ai_piece TO finlit_api;
    END IF;
END $$;
