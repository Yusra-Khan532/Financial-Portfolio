-- Task #654 (docs/WORLD.md D133-D137, 11 Dec 2026): each figure of a calendar row names its own source.
-- Number 233: the highest number on main was 232 (world_i18n).
--
-- A row's actual, consensus and prior used to share one source (values_source). Since task #654 a second, stand-in calendar (the ForexFactory
-- weekly calendar, register row ff-weekly-calendar) may give a consensus or a prior that Nasdaq left blank on a Nasdaq row, so the consensus
-- and the prior each carry their own source when it differs:
--   consensus_source / prior_source   the register id of that cell's figure; NULL means the row's values_source (every row before #654).
-- Nothing is filled in here: every existing row keeps its figures and their one source.

ALTER TABLE econ_events ADD COLUMN IF NOT EXISTS consensus_source text;
ALTER TABLE econ_events ADD COLUMN IF NOT EXISTS prior_source text;
