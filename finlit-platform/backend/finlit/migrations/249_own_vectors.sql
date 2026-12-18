-- Task #759 (FinLit AI plan B1, the owner, 18 Dec 2026: "put all this data in vectors ... removing the API AI dependencies"): FinLit's own vectors.
-- One row per window of text (a passage longer than the model's 512 tokens is read in windows), made on our own server by the own-embed job with
-- the small open model already in the image (BAAI/bge-small-en-v1.5, int8 ONNX, scripts/export_embed_model.py), 384 signed bytes a window.
--   src    'passage' (doc_passages.id: a page of a company filing) or 'learn' (ai_chunk.chunk_id: a section of a FinLit Learn doc)
--   ref    that id, as text
--   win    the window's number in its text, from 0
--   model  the model's version tag (meta.json "version"): a new model never mixes with the old one's vectors
--   sha    for 'learn', the first 16 hex of the sha1 of the text embedded: a section rewritten by the loader is embedded again
-- Perplexity's vectors in doc_passages.emb stay until the weekly retrieval test shows ours are not worse (docs/finlit-ai/PLAN.md, B1). Nothing here
-- holds member data. A passage's rows go with it (the job also clears rows whose passage or Learn piece is gone).
CREATE TABLE IF NOT EXISTS own_vectors (
    src     text        NOT NULL CHECK (src IN ('passage', 'learn')),
    ref     text        NOT NULL,
    win     smallint    NOT NULL DEFAULT 0,
    model   text        NOT NULL,
    sha     text,
    emb     bytea       NOT NULL,
    made_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (src, model, ref, win)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON own_vectors TO finlit_api;
    END IF;
END $$;
