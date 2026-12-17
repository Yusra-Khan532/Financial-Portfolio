-- Known issue "cz" (15 Dec 2026, docs/forecast/API.md): the model each accuracy row measures. Yearly net profit moved from "the latest year held flat"
-- (naive) to "revenue estimate x recent net margin" (rev_margin), so the API must tell the rows of the new model from rows stored before it: a row
-- without a model is of the models shown before this column (finlit/forecast/accuracy.py LEGACY_SHOWN), and the API uses only the rows of the model it
-- shows now (accuracy.current). Written by the nightly job forecast-calibrate, which replaces every row in one transaction. Nullable, no default: adding
-- it rewrites nothing (about 72 rows). No member data.
ALTER TABLE forecast_calibration ADD COLUMN IF NOT EXISTS model text;
