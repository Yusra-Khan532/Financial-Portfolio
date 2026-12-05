-- The founder, 5 Dec 2026: FinLit AI may run on Sonnet (or Opus) instead of Haiku. Console > FinLit AI > Engine now picks the Claude model, as it
-- already picks the ChatGPT one. '' = the server's ASK_MODEL (default claude-sonnet-5-5). The call summaries use the same model.
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS claude_model text NOT NULL DEFAULT '';
