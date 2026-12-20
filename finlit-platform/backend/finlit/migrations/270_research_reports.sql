-- Task #804 (FinLit AI plan D5, research on demand, finlit/research.py): each member's research reports (a company, a comparison or an industry),
-- built from FinLit's own data with no outside model and audited before they are shown. The same report asked again the same day (India time)
-- on the same plan is served from here. Kept with the member's account (removed with it).
CREATE TABLE IF NOT EXISTS research_reports (
    id        bigserial   PRIMARY KEY,
    user_id   uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind      text        NOT NULL CHECK (kind IN ('company', 'compare', 'industry')),
    subject   text        NOT NULL,
    plan      text        NOT NULL,
    day       date        NOT NULL,
    report    jsonb       NOT NULL,
    built_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS research_reports_user ON research_reports (user_id, id DESC);
CREATE INDEX IF NOT EXISTS research_reports_same ON research_reports (user_id, kind, subject, plan, day);
