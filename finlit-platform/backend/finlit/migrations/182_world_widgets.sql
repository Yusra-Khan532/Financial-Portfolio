-- Global Desk Part 25 (docs/WORLD.md, 6 Dec 2026): the widget layer. The register's widget rows (kind 'widget': the TradingView Ticker Tape, Market
-- Overview and Economic Calendar) carry their symbol map here: which slot of the page each fills (strip, board, calendar), the custom element, its
-- fixed attributes, the symbols with FinLit's own labels, the board's sections, and the keys of FinLit's own global-markets rows that stand in as the
-- fallback tile. Written by the start-up sync from world/register_data.py (world/register.py), like every configuration column; NULL for every
-- source that is not a widget. Served by GET /api/world/widgets.
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS widget jsonb;
