-- Task #840 (FinLit AI plan D7, "proof you can open"): a kept filing is opened at its page by a short id, the first 16 hex of its link's md5
-- (ask/figcheck.filing_id), from a figure of an answer; GET /api/filings/{id}/{page} finds it through this index. Only an index: no data changes.
CREATE INDEX IF NOT EXISTS document_pages_fid ON document_pages ((left(md5(link), 16)));
