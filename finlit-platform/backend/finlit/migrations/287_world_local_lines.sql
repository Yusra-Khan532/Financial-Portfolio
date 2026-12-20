-- Task #852 (FinLit AI plan F3, world family, part 1; docs/finlit-ai/NO-API.md rows 16 and 17): the Global Desk's one-liners without an outside
-- model, kept beside the model's line so the switch to local mode is decided on measured numbers (finlit/world/local_lines.py).
--
-- world_local_lines: one row per story (feature 'story', item_id = news_stories.id, its newest version) and per official wire item (feature 'wire',
--   item_id = news_items.id, version 1). Shadow only: the Global Desk never reads this table.
--   local_line   the line made with no model (NULL when none passed the model line's own check); local_how says which headline gave it, or why none
--   model_line   the router's line of the same story version or wire item, when it has one (model_by: the provider)
--   recall       the share of the model line's words the local line also has; precision_ the share of the local line's words the model line has
--                (cluster.tokens: common words left out, light stemming); both NULL unless both lines exist
-- Size (estimate, not measured on the live desk): a few hundred stories and wire items a day, one row each (a story's row is replaced when its
-- version moves), about 400 bytes a row: some 50 MB a year with the indexes. Nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS world_local_lines (
    feature      text        NOT NULL CHECK (feature IN ('story', 'wire')),
    item_id      bigint      NOT NULL,
    version      integer     NOT NULL DEFAULT 1,
    local_line   text,
    local_how    text        NOT NULL DEFAULT '',
    model_line   text,
    model_by     text,
    recall       real,
    precision_   real,
    local_words  integer,
    model_words  integer,
    made_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (feature, item_id)
);
CREATE INDEX IF NOT EXISTS world_local_lines_made ON world_local_lines (feature, made_at DESC);
