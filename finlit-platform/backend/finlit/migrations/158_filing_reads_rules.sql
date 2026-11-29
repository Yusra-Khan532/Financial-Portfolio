-- 158 (task #469, 29 Nov 2026): which version of the lead rules (finlit/filing_text.LEAD_RULES) each filing's PDF lead was taken with. The first PDF
-- leads were often the cover letter's procedural sentences ("Pursuant to Regulation 30 ..., please find enclosed ..."), which read exactly 0.00
-- whatever the news. A filing whose PDF lead was taken with older rules (NULL here) is read again by the filing-text job, newest first, within its
-- unchanged limits (300 files and 20 minutes a run); its new lead changes the text hash, so news-sentiment scores it again by itself.
ALTER TABLE filing_reads ADD COLUMN IF NOT EXISTS rules text;
