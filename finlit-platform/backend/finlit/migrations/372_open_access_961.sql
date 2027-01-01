-- Task #961, fix 4 (the founders' decision B, 1 Jan 2027): what a visitor may open without an account, in one list a founder changes without a release
-- (PUT /api/admin/open-access, or one row here), and the addresses people leave to hear when a plan opens.
--
-- open_access: kind 'prism' (key = the company's NSE symbol, label = its short name on a lock card) opens that company's FinLit Prism report, and only that:
--   the rest of its company report follows the plan as before. kind 'sector_table' (key = 'all') opens Sector Pulse's all-sectors table.
-- plan_notices: one row per address and plan. Used only for the one email that says the plan is open.
-- Size: five or six rows; one short row per address. See docs/STORAGE.md.
CREATE TABLE IF NOT EXISTS open_access (
    kind       text        NOT NULL CHECK (kind IN ('prism', 'sector_table')),
    key        text        NOT NULL,
    label      text        NOT NULL DEFAULT '',
    position   integer     NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    updated_by text,
    PRIMARY KEY (kind, key)
);
INSERT INTO open_access (kind, key, label, position) VALUES
    ('prism', 'RELIANCE', 'Reliance Industries', 1), ('prism', 'HDFCBANK', 'HDFC Bank', 2), ('prism', 'INFY', 'Infosys', 3),
    ('prism', 'ITC', 'ITC', 4), ('prism', 'SUNPHARMA', 'Sun Pharma', 5), ('sector_table', 'all', 'Sector Pulse, all sectors', 1)
ON CONFLICT (kind, key) DO NOTHING;

CREATE TABLE IF NOT EXISTS plan_notices (
    email      text        NOT NULL,
    plan       text        NOT NULL,
    feature    text        NOT NULL DEFAULT '',   -- the locked part the button was on
    page       text        NOT NULL DEFAULT '',   -- the page's own path, without its question part
    user_id    uuid        REFERENCES users(id) ON DELETE CASCADE,   -- a signed-in member's row goes with the account
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (email, plan)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON open_access TO finlit_api;
        GRANT SELECT, INSERT ON plan_notices TO finlit_api;
    END IF;
END $$;
