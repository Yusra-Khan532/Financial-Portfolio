-- 3 Dec 2026 (owner): the FinEdge capture takes the NIFTY 500 verification set first: ratios, basic financials, financial metrics (growth), annual
-- price ratios and peers of every NIFTY 500 company, and the statements of the banks and lenders among them; then tier 3, then tiers 4 and 5.
-- Nothing is skipped or removed: only the order changes. The tiers (and their exports and manifests) stay as they are; `lane` 0 is the
-- verification set, 1 everything else. finedge_capture.mark_verification() sets it at the start of each run.
ALTER TABLE finedge_plan ADD COLUMN IF NOT EXISTS lane smallint NOT NULL DEFAULT 1;
CREATE INDEX IF NOT EXISTS finedge_plan_lane_queue ON finedge_plan (lane, tier, rank, req_key) WHERE state = 'pending';
