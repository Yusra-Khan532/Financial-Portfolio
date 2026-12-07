-- Task #564: NSDL's own daily figures are kept beside the published ones, by NSDL's reporting date. NSDL dates a figure by the working day it was
-- reported, which holds the previous session's trades; NSE's provisional report is dated by the trade day. finlit/flows.py files each NSDL figure
-- under the session its trades were made, so a day taken from NSE and a day taken from NSDL never count the same session twice or skip one. The
-- nightly job writes these columns whatever source the published figure has (before, NSE's figure replaced NSDL's and NSDL's was lost).
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_fii_buy  double precision;
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_fii_sell double precision;
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_fii_net  double precision;
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_dii_buy  double precision;
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_dii_sell double precision;
ALTER TABLE flows_daily ADD COLUMN IF NOT EXISTS nsdl_dii_net  double precision;
UPDATE flows_daily SET nsdl_fii_buy = fii_buy, nsdl_fii_sell = fii_sell, nsdl_fii_net = fii_net WHERE fii_source = 'nsdl' AND nsdl_fii_net IS NULL;
UPDATE flows_daily SET nsdl_dii_buy = dii_buy, nsdl_dii_sell = dii_sell, nsdl_dii_net = dii_net WHERE dii_source = 'nsdl' AND nsdl_dii_net IS NULL;
