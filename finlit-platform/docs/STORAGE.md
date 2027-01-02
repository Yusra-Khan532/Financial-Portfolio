# Server storage

The production server has one 40 GB disk for everything: the database, its backups, the app's data folders, the system, the Docker images and the swap file.

## Record of changes to the server's storage

Every change to what the server keeps is written here: what changed, what was removed, what moved, and where it is now (the owner's rule of 11 Dec 2026: nothing goes missing, nothing goes wrong; `CLAUDE.md`).

**11 Dec 2026** (disk 86% full, 5.6 GB free, before; 63%, 15 GB free, after):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The deploy check's history copy (`/opt/finlit/state/git-cache`, 3.6 GB) | removed by hand | rebuilds itself (about 0.2 GB); capped at 300 MB since PR #1468 | nothing to undo |
| Database backups 4 to 11 Dec (8 files, about 5 GB) | removed here **after** each was copied and its SHA-256 compared | the FinData server, `ubuntu@54.66.237.222:/srv/finlit-backups` (all 10, each with a `.sha256` note); the newest 2 stay here | `deploy.sh offsite fetch FILE` copies one back |
| Every new backup | copied every hour by `auto-deploy.sh` (PR #1465) | the newest 2 here, 7 days on the FinData server (`BACKUP_REMOTE_KEEP_DAYS=7`) | remove `BACKUP_REMOTE` from `.env.aws` and backups stay here only |
| Older FinEdge capture exports | only the newest of each tier kept (PR #1463) | the answers stay in the database (`finedge_raw`); the newest export file stays | a new export can be made at any time |
| Old system log entries | `journalctl --vacuum`, 12 MB | (logs) | none needed |
| Saved index histories in Redis (`idx:val`, `idx:px`) | kept compressed, about a fifth of the size (PR #1472) | Redis (a cache; nothing is lost if it is emptied) | revert the PR |
| Compressed swap (`/etc/default/zramswap`) | `PERCENT=50` to `PERCENT=100`, used from the next restart | the server's settings | set it back to 50 and restart |
| Access between the servers | key `~/.ssh/finlit_backup` on the website server, its public half in the FinData server's `authorized_keys`; FinData's Lightsail firewall opens port 22 to 54.253.190.17 only (and Lightsail's browser SSH) | both servers | remove the key line and the firewall entry |

**12 Dec 2026, AI feature costs** (a new database table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ai_cost_log` (migration 244): one row per paid model call of the concall AI summary, the portfolio AI summary and the document search (feature, provider, model, tokens, dollars; no member or document text) | new table; about 100 bytes a row; how many rows a day is not measured yet (it follows how many summaries are written and documents and questions embedded) | the database | `DROP TABLE ai_cost_log` and revert the PR; no other table reads it |

**12 Dec 2026, task #657** (database rows, no disk change; runs at the first deploy of this change, `worker migrate`, then with every nightly company-list import):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Company names the data provider cut at 35 characters (about 15 of 5,900, e.g. "Sri Lakshmi Saraswathi Textiles (Ar") | completed from the depository's ISIN list (`finlit/company_names.py`), only where one issuer matches the cut name word for word; a name it cannot be sure of is left as sent and listed by the data audit | the full name in `companies.name` and the screener's copy in `scores.name`; **the provider's own name kept** in the new column `companies.provider_name` (migration 241) | `UPDATE scores s SET name = c.provider_name, changed_at = now() FROM companies c WHERE c.symbol = s.symbol AND c.provider_name IS NOT NULL AND s.name = c.name;` then `UPDATE companies SET name = provider_name, provider_name = NULL WHERE provider_name IS NOT NULL;` |

**13 Dec 2026, task #663** (a new database table, nothing removed or moved; created at the first deploy of this change, `worker migrate`; measured first: disk 64.4% used, database 5,872 MB, from `/api/jobs/status` at 07:45 IST):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `seo_facts` (migration 245): each company's compact facts record, the figures its page shows to search engines and AI crawlers (`finlit/seofacts.py`), one row per company and basis | new table; measured 1,298 bytes a row as stored (1,717 characters of JSON) for a large company on the test database, so about 8 MB for about 5,900 companies, under 0.2% of the database; filled by the nightly `score` job (at most 1,500 companies a night; it scores each company again once its score is 7 days old, so every listed company has a row within about a week) and by every full report build, and written for each company just before the `prune` job drops its stored report, in the same commit | the database (`seo_facts`); figures a visitor who is not signed in may see, each with its own date, no member data | drop the table and revert the PR: the company pages go back to reading stored reports only |
| Rows of companies that leave the symbol list | kept (a few KB each); the page reads a row only for a company in `companies` | `seo_facts` | none needed |

**13 Dec 2026, task #664** (two columns and a new small table, nothing removed or moved; created at the first deploy of this change, `worker migrate`; measured first: disk 64.7% used, database 6,024 MB, from `/api/jobs/status` at 19:36 IST):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `seo_facts.facts_hash` and `seo_facts.changed_at` (migration 247): a digest of the company's figures that do not move with the price, and when it last changed (`finlit/seofacts.py`) | two new columns, no default (added without rewriting the table); 65 bytes for the digest and 8 for the date a row, so under 1 MB for every company; the digest is filled as each record is next kept; the date stays empty until a later build brings different figures | the database (`seo_facts`); no member data | drop the two columns and revert the PR: nothing else reads them |
| `indexnow_sent` (migration 247): each public address told to IndexNow and when (`finlit/indexnow.py`) | new table; measured 1.3 MB on the test database for the live sitemap's 11,027 addresses (13 Dec 2026), and it grows only with the sitemap | the database (`indexnow_sent`); addresses only, no member data | drop the table and revert the PR: the next run would send every address once more |
| Redis `seo:company-days:v1` (each company page's sitemap day, about 5,850 short entries), `seo:sitemap:v8:last` (the last good sitemap index with its parts, about 1.7 MB, beside the hour's copy of the same size) and the short lock `seo:sitemap:v4:building`; `seo:sitemap:v3:last`, the flat one from before part 3, goes by itself within 7 days (task #664, `finlit/sitemapdays.py`, `web.py`) | new keys, replaced in place, never more than one of each | Redis; public addresses and dates only; kept 30 and 7 days | delete the keys: the days come back with the next `indexnow` run, the copy with the next sitemap built |

**13 Dec 2026, task #678 part 3** (new Redis keys, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `crawl:day:YYYY-MM-DD` (`finlit/crawlers.py`): one hash a day of crawler visits, per bot name, kind of address and answer class; no address, path or User-Agent | new keys; each expires 100 days after its last write. Measured on the test Redis: a day with every listed bot, every kind and every answer class is 264 fields, 6,216 bytes, so 100 days is at most about 0.6 MB | Redis (counts only; nothing is lost elsewhere if they are emptied) | revert the PR; the keys expire by themselves |

**18 Dec 2026, task #672 part 1** (a new table, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `web_vitals` (migration 283, `finlit/vitals.py`): real-visitor page speed as daily counts only, per India day, page TYPE, phone or desktop, measure (LCP, INP, CLS, FCP, TTFB), rating and value bucket; no address, query, member id, IP address or browser string, and no single measurement is ever stored | new table; counts older than 180 days are deleted when an administrator opens the report (no job). Measured on the test database: 146 bytes a row with its indexes; a busy day (20 page types x 2 screens x 5 measures x 20 buckets = 4,000 rows) is about 0.6 MB, so 180 days stay under about 105 MB at most, and at today's traffic (one page load in five measured) a few MB | Postgres (aggregates only; nothing elsewhere depends on them) | revert the PR; `DROP TABLE web_vitals` and delete its `schema_migrations` row `283_web_vitals` only if the table must go |

**18 Dec 2026, task #672 part 2** (new Redis keys, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `errs:day:YYYY-MM-DD`, `errs:info:YYYY-MM-DD`, `errs:last:YYYY-MM-DD` (`finlit/errortrack.py`): the day's errors by fingerprint (server answers of 500 or more by route, browser errors by kind and page type), with the cleaned message, the place in the code and first and last time; no address with its query, IP address, browser string, member id or e-mail address | new keys; each expires 30 days after its last write; at most 300 fingerprints a day (more fold into one "other" row). Measured on the test Redis: a full day of 300 fingerprints is 126,704 bytes, so 30 days stay under about 4 MB | Redis (counts only; nothing elsewhere depends on them) | revert the PR; the keys expire by themselves |

**14 Dec 2026, task #723** (the Learn docs of the analysts' pack v44; files in the app image, no server folder touched; the doc tables are refilled by the nightly `learn-docs` job, as before):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The 610 written views of the 383 Learn docs (18.95 MB of JSON as given) | stored as one xz file, 929,576 bytes, plus its manifest (`docs_manifest.json`, about 61 KB, with the file's SHA-256), made by `backend/scripts/learn_pack_build.py` | `backend/finlit/learn/data/docs.jsonl.xz` in the repository and the image | revert the PR |
| The 6 sample docs of pack v1 (`backend/finlit/learn/data/samples/*.stored.json`, 319,013 bytes) | removed from the tree: v44 replaces them in full | git history, commit a0b894a15 (`git show a0b894a15:finlit-platform/backend/finlit/learn/data/samples/ad.stored.json`) | `git checkout a0b894a15 -- finlit-platform/backend/finlit/learn/data/samples` |
| Rows of `doc`, `doc_section`, `doc_change` and the FinLit AI doc chunks | rewritten by the next `learn-docs` run (383 docs, 590 views) because the content hash changed; how many rows is not measured on the live database | the database | revert the PR; the next run writes the old docs back |

**18 Dec 2026, task #844** (FinLit AI plan B2: no new table, nothing removed or moved; the Learn loader rewrites `ai_piece` at the next nightly refresh as it always does):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ai_piece`: the risk and driver sections that are one table are cut into one piece per row | about 2,110 more rows (12,931 -> 15,041), a few hundred bytes each; their own vectors (`own_vectors`, src learn) are made by the own-embed job for the changed pieces only (measured: 25 s for 2,898 pieces) | the database | revert the code; the next refresh writes the pieces as before and own-embed drops the vectors of pieces that are gone |
| `mf_meta` `doc-search-history` and each doc-search-test run gain `learn` (the Learn measure) | a few numbers a week | the database | none needed |

**18 Dec 2026, task #763** (FinLit AI plan A2: two new database tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`; filled by the new `doc-kpis` job):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `company_kpis` (migration 253): industry KPIs by company, period and measure; from filings (with document, page and quote) and from the yearly statements (cash flow, capex, net debt of every company) | new table; measured on a local copy filled to full coverage (510 companies of the five industries with six years of quarters and 12 measures each, plus 5,000 companies with 8 years of the three statement measures: 266,880 rows): 82 MB with its indexes. The statement rows are written afresh once a day (about 120,000 rows replaced; autovacuum reclaims the old ones) | the database | `DROP TABLE company_kpis` (the filing values are read again by the job, at its daily cap; the statement rows are made again the same day) |
| `doc_kpi_reads` (migration 253): one row a document read for its KPIs (status, why values were dropped, cost) | new table, a few hundred bytes a document (at most the kept documents of the five industries) | the database | `DROP TABLE doc_kpi_reads` (every document would be read again) |
**18 Dec 2026, task #807** (FinLit AI plan A4: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Table `company_docs` (migration `271_company_docs.sql`): one document per company with a page, rebuilt nightly by the job `company-docs` | new table; a few KB a company (about 2,000 companies: about 10 to 20 MB) | the database | `DROP TABLE company_docs` (rebuilt by the next night's run; nothing in it is written by hand) |

**20 Dec 2026, task #887** (UPGRADE-PLAN.md L1a, the Industry KPI registry, Banks pilot: two new database tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`; filled by the new `kpi-registry` job, rules only, no model):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `kpi_rule_values` (migration 324): KPI values read by rules from the tables an industry must file (first: the analytical ratios of each bank results filing: CRAR, CET1, % gross and net NPA, RoA), each with its document, page, line, column date and basis | new table; about 15 rows (a few hundred bytes each) per bank results filing, at most the kept results filings of the 41 listed banks (8 quarters each): under 5,000 rows | the database | `DROP TABLE kpi_rule_values` (the job reads the filings again) |
| `kpi_rule_reads` (migration 324): one row a document read by a rule reader (status, what was dropped and why) | new table, a few hundred bytes a document | the database | `DROP TABLE kpi_rule_reads` (every filing would be read again) |

**21 Dec 2026, task #889** (UPGRADE-PLAN.md section 3 point 5, a company's revenue by segment and geography from its results filings: two new database tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`; filled by the job `company-mix`, docs/finlit-ai/COMPANY-MIX.md)

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `company_segment_values` (migration 330, task #889): a company's revenue by segment and by geography read by rules from each results filing's segment table, one row a segment, period and document, with its share, page, line, column date and basis | new table; about 16 rows (a few hundred bytes each) per results filing of a company with segments: at most the kept results filings (about 10,000) x 16, under 200,000 rows (about 60 MB at most) | the database | `DROP TABLE company_segment_values` (the job reads the filings again) |
| `company_segment_reads` (migration 330): one row a results filing read by the segment reader (status, blocks not read and why) | new table, a few hundred bytes a document | the database | `DROP TABLE company_segment_reads` (every filing would be read again) |

**22 Dec 2026, task #923, B5** (the Gold market and fundamentals pages keep their last good answers so that after FinEdge's feed ends a member sees them with their date, never an error; `backend/finlit/premium.py`; nothing removed or moved):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Redis `prem:kept` (hash of compressed answers), `prem:kept:idx` (time index), `prem:kept:bytes` (byte count) | new keys, written at each good premium fetch; a hard total of 8 MB and 800 copies, 128 KB a copy, the oldest dropped first, every key with a 120-day TTL; worst case under 9 MB of the 256 MB `maxmemory` | Redis (no persistence: gone at a restart, filled again from the table below) | revert the PR; the keys expire by themselves |
| `premium_kept` (migration 336): one row a premium view, its last good answer gzip-compressed with its sha256 and fetch time | new table; written only when the answer changed or a day after the last write; at most 400 rows and 4 MB of answers, 128 KB a row, the oldest pruned first; measured at its caps on Postgres 16: 350 rows, 4.19 MB of answers, 5.76 MB on disk | the database, so also in the nightly dumps | `DROP TABLE premium_kept` after the code is reverted |

**21 Dec 2026, task #907** (for #907: a period whose figures are exactly an earlier period's is served blank with its reason, `docs/DUPLICATE-PERIODS.md`; no table, no migration, nothing removed or moved, the provider's raw answers in `finedge_raw` left exactly as they are):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The stored `financials` section (`snapshots` and its Redis copy) gains a `blanked` list in a table that holds a copy (`yearly.pl`, `yearly.bs`, `yearly.cf`, `quarterly.pl`), and the copy's column is stored null | written at each report build from the deploy on; a few hundred bytes in about 2% of companies; reports built before keep their row unchanged and are blanked when read (`store.get_section`, `screener/compute`) until the nightly refresh rebuilds them | the database and Redis, as before | remove the `duplicates` call from `normalize/statements._table` and `store._guarded`; the next build stores the figures again (they were never removed from `finedge_raw`) |
| The stored `summary` section's `dataQuality` gains `duplicatePeriods` | added field only, the same entries | the database and Redis, as before | as above |
| `ingest_runs.errors` gains `duplicatePeriods` (one line per refused period) | added key in the existing jsonb column; rows are pruned after 30 days as before | the database | as above |

**21 Dec 2026, task #896** (for #896: the EPS each company reported in its own filings, kept beside the provider's figure: two new database tables and two new fields in the stored financials section, nothing removed or moved, the provider's EPS left as it is; created at the first deploy of this change, `worker migrate`; filled by the new `reported-eps` job, rules only, no model; docs/finlit-ai/REPORTED-EPS.md):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ops_reads` (migration `331_ops_reads.sql`, task #887, A14): one row a document the generic operating-figures reader (`kpireg/ops_results.py`, reader `ops-generic-1`) read, keyed by link and reader, with what came of it and what was dropped; its values go to `kpi_rule_values` with its own reader id | new table; one small row (a few hundred bytes) per kept annual report, presentation or results release of a company no registry reader covers, at most the kept documents of `document_pages`; values about 2 to 12 rows a document | the database | `DROP TABLE ops_reads` and `DELETE FROM kpi_rule_values WHERE reader = 'ops-generic-1'` (the job reads the documents again) |
| `feature_flags` row `doc_history_nse_ar` (migration `332_doc_history_nse_ar.sql`, task #887, A14), off; `flows_meta` key `doc-history:nse-ar` (the NSE listing probe's structure and when each company's listing was last read) | one row, and one small JSON value (about 30 bytes a company, at most the 500 largest) | the database | `DELETE FROM feature_flags WHERE name = 'doc_history_nse_ar'`; `DELETE FROM flows_meta WHERE key = 'doc-history:nse-ar'` |
| `feature_flags` row `doc_history_ar_all` (migration `337_doc_history_ar_all.sql`, task #887 point 9, A14), off; `flows_meta` key `doc-history:ar-cursor` | added, off: with it on, the newest annual report of every listed company outside the 500 largest (at most 1,200, largest first) is read from what a doc-history run leaves after the 500 largest and the registry companies, only while the disk is below 75% | `document_pages` (one document a company, the prune's two-newest rule bounds it); turned on only once the live size stats (`/api/jobs/doc-history` sizes) and a measured memory peak are known | turn the switch off: nothing more is read; the kept reports go with the usual prune |
| `reported_eps` (migration `327_reported_eps.sql`): the EPS a company printed in its own results filing or annual report (basic, diluted, consolidated or standalone, year or quarter), each with its document, page, line and the check it passed; never updated in place (a trigger refuses it), a new reading adds a row and supersedes the old | new table; about 5 to 10 rows (a few hundred bytes each) per results filing and up to 30 per annual report, at most the kept results filings and annual reports (`document_pages`, about 400 days): measured 560 rows from 120 documents on a local copy | the database | `DROP TABLE reported_eps` (the job reads the filings again) |
| `reported_eps_reads` (migration 327): one row a document read (status, values kept, values not read by reason) | new table, a few hundred bytes a document | the database | `DROP TABLE reported_eps_reads` (every filing would be read again) |
| `filing_statement_rows` (migration `333_filing_statements.sql`, task #923): the quarterly profit and loss read by rules from a company's own results filing, one row per company, basis and quarter, in FinEdge's field names, with source `filing`, the document, page, role (current or comparative) and the fields that change a quarter the provider copy holds (`overrides`); never updated in place (a trigger refuses it), a new reading adds a row and supersedes the old | new table; up to 6 rows (about 1 KB each) per results filing (3 quarters, consolidated and standalone): measured 396 rows from 120 filings in the session's container | the database | `DROP TABLE filing_statement_rows` (the job reads the filings again; reports built meanwhile use the provider copy only) |
| `filing_statement_reads` (migration 333): one row a document read (status, figures kept and dropped, the reasons counted) | new table, a few hundred bytes a document | the database | `DROP TABLE filing_statement_reads` (every filing would be read again) |
| `filing_statement_changes` (migration 333): every field of a quarter the provider copy holds that a filing's own column gives differently (both figures, the document, the reader); append only | new table, expected rare (0 in the 120 filings measured) | the database | keep: it is the record of what changed and why |
| The stored `financials` section (`snapshots` and its Redis copy) gains `epsReported` and `epsBasis` | added fields only, about 1 to 3 KB a company; written at each report build and by the job for each company it read (`store.save_sections`; Redis refreshed only for a company already cached) | the database and Redis, as before | remove `repeps.attach` from `worker._build_sections`; the next build drops the fields |

**18 Dec 2026, task #814** (FinLit AI plan F6, our own writer: three new tables and one Redis key a day, nothing removed or moved; created at the first deploy of this change, `worker migrate`; migration `297_own_writer.sql`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Table `own_writer_packs`: the night's questions (bank wording or the head-to-head set's), the lines of FinLit's own data on each (read as the Free plan sees FinLit) and the reads behind them, the share of the question's words they hold | new table, at most 150 rows, about 0.5 MB, replaced each night in one transaction | the database | `DROP TABLE own_writer_packs` (the next night rebuilds it) |
| Table `own_answers`: every answer the runner sent, kept or dropped with the reason, its figures and traced figures, sources | new table, at most about 150 rows a night, kept 14 days (deleted by the results write) | the database | `DROP TABLE own_answers`; nothing reads it for members yet |
| Table `own_writer_scores`: the drill's daily score of the kept answers against outside mode | new table, one row a day | the database | `DROP TABLE own_writer_scores`; the live gate then reads "not ready" |
| Redis `ask:bankhits:<day>`: how often each bank question was the nearest to a question asked (the bank id and a count only; never a member or their words) | one small hash a day, expires after 20 days | Redis | `DEL` the keys; the most-asked order then falls back to the bank's own order |

**18 Dec 2026, task #804** (FinLit AI plan D5, research on demand: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Table `research_reports` (migration `270_research_reports.sql`): each member's research reports (kind, subject, plan, day, the report as JSON) | new table; a report is a few KB; at most 30 a member a day | the database (removed with the member's account) | `DROP TABLE research_reports` (the page then builds every report afresh) |

**18 Dec 2026, task #811** (FinLit AI plan D4: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Table `connections` (migration `296_connections.sql`): the connection map's links (company or industry to industry, raw material, customer group, policy, indicator), each with up to two sentences and their pages | new table; tens of thousands of small rows at most (a few MB) | the database | `DROP TABLE connections` (rebuilt by the next night's run; nothing in it is written by hand) |

**18 Dec 2026, task #794** (FinLit AI plan F2: one new table and one switch row, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Table `ai_feature_modes` (migration `286_ai_feature_modes.sql`): one row per AI feature whose mode was set in the Console (outside / local / off) | new table, at most about 21 rows | the database | `DROP TABLE ai_feature_modes` (every feature then runs outside, as before) |
| `feature_flags` row `ai_outside` (on) | new row; off forces every AI feature to local | the database | `DELETE FROM feature_flags WHERE name = 'ai_outside'` (read as on) |
| `ask:drill:last` / `ask:drill:<day>` gain `correct` and `outsideCallsRefused` | a few more numbers in existing JSON | Redis | none needed |

**18 Dec 2026, task #771** (FinLit AI plan B7, never a dead end: new Redis keys only, no table, no migration, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Redis `ask:failed:<day>` (`finlit/ask/ladder.py` `count()`): one hash a day (India time): `total`, `reason:<code>`, `rung:<rung>` of every FinLit AI failure and the rung that answered instead | new keys, a few hundred bytes a day, kept 120 days | Redis (counts only: no member, no question, no answer text) | the keys expire on their own; `DEL` removes one |
| Redis `ask:served:<day>` gains the field `fallback` (answers from FinLit's data without a model) | one more number in an existing hash | Redis | none needed |
| Redis `ask:quota:owed:<kind>:<month>:<user>`: questions answered while Postgres did not answer, settled into `ai_usage` / `ai_summary_usage` by the member's next question | exists only during a Postgres outage; one small number per member, kept 40 days | Redis | settled and removed (`GETDEL`) by the next question; `DEL` drops it (in the member's favour) |
| Redis `ask:alert:key:<engine>`: a refused API key alerted within the last 6 hours | one tiny key per engine, expires after 6 hours | Redis | expires on its own |
| Redis `ask:drill:last` and `ask:drill:<day>` (job `ai-never-dead-end`, `finlit/ask/drill.py`): the drill's counts by rung, seconds and peak memory | one small JSON a day (kept 120 days) plus the newest | Redis (counts only) | `DEL` the keys; the scorecard then says the drill has not run |
| `admin_alerts` key `ask:key_refused:<engine>` and its bell notification (existing tables, `jobs/alerts.Notifier`) | a row when an engine's key is refused | the database | resolved as any alert |

**18 Dec 2026, task #762** (FinLit AI plan B4: one switch row and one Redis key a day, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `feature_flags` row `ask_figure_check_hold` (migration 252) | new row, off: when on, FinLit AI leaves out a point whose figure was not found in what the answer read | the database | `DELETE FROM feature_flags WHERE name = 'ask_figure_check_hold'` (the code reads a missing row as off) |
| Redis `ask:figcheck:<day>` (a hash: answers, figures, found, notFound, cut) | one key a day, five numbers, kept 120 days | Redis (counts only: nothing personal, no question or answer text) | `DEL` the keys; nothing else reads them yet |
| The figure check kept with a cached answer (`figureCheck` in the existing `ask:*` answer cache) | at most 40 figures and their page names, a few KB, in keys that already exist and expire as before | Redis | none needed (the cache rebuilds itself) |
**18 Dec 2026, task #761** (the FinLit AI scorecard; a new column and new Redis keys, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ask_cost_log.first_seconds` (migration `251_ask_first_words.sql`): seconds to the first words of each fresh answer, beside `seconds` | new column, empty for older rows; one real (4 bytes) per fresh answer | the database, in the cost table | `ALTER TABLE ask_cost_log DROP COLUMN first_seconds` (nothing reads it but the scorecard) |
| `ask:served:YYYY-MM-DD` (`finlit/ask/api.py` `served()`): one hash a day (India time) counting answers by how they were served (fresh, cached, computed, guard, refusal) and the figure lines of fresh answers (figures, cited); no question, member or answer text | new keys; each expires 120 days after its last write, like `ask:usage:*`; a few hundred bytes a day | Redis | the keys expire on their own; `DEL` removes one at once |

**18 Dec 2026, task #839** (FinLit AI plan D3; a new table and a Redis key, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `promise_claims` (migration `313_promise_claims.sql`): each guidance or margin point of a checked call-transcript article as a claim, with its quote, page, date, the measure, range and period read by rules, and what the company reported next; no member data | new table, rebuilt each night by `promise-tracker`; size not measured on the live database (a few hundred bytes a claim; at most the guidance and margin points of the kept transcripts, 8 quarters) | the database | `DROP TABLE promise_claims` (nothing else reads it but `/api/stocks/{symbol}/promises` and FinLit AI's company section "promises") |
| `promises:last`: the job's last counts | one key, kept 8 days | Redis | expires on its own |

**18 Dec 2026, task #840 part 2** (FinLit AI plan D7, replay; two new tables, off by default, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

Measured first (18 Dec 2026, the tools' own output from the live site's public routes, 20 large companies; compressed with zlib level 6): company card
7.6 KB raw / 2.9 KB kept, ratios 4.2 / 1.3 KB, financials 3.9 / 1.9 KB, shareholding 2.4 / 1.0 KB, quote 0.6 / 0.4 KB, India economy 11.7 / 3.9 KB; a
filing read is a reference, about 100 bytes a page. A typical answer (two company cards, ratios, financials, the economy page) keeps about 13 KB
before sharing (the same read by two answers is kept once). Answers a day are not readable from outside the server (the cost table), so the growth
is given per rate: 100 answers a day about 39 MB a month, 300 a day about 117 MB, 1,000 a day about 390 MB, at most 30 days kept (the table stops
growing after 30 days). Above 50 MB a month at about 130 answers a day, so it stays **off** until the team switches it on (Console > Features).

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ask_trace` (migration `316_ask_trace.sql`): one row per kept answer (question, answer, engine, the reads as references or shas; no member id) | new table, empty while the switch is off; rows older than 30 days pruned as answers are written | the database | `DROP TABLE ask_trace, ask_trace_blob` |
| `ask_trace_blob`: each distinct read once, zlib | new table; a blob no trace uses is pruned after a day | the database | as above |
| `feature_flags` row `ask_trace`, off | one row | the database | `DELETE FROM feature_flags WHERE name = 'ask_trace'` |
| `ask:trace:pruned` | one key, an hour | Redis | expires on its own |

**18 Dec 2026, task #840** (FinLit AI plan D7; one index, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `document_pages_fid` (migration `315_document_pages_fid.sql`): an index on the first 16 hex of each kept filing's link md5, so `/api/filings/{id}/{page}` finds it | new index; size not measured on the live database (16 bytes and a pointer a filing) | the database | `DROP INDEX document_pages_fid` |

**18 Dec 2026, task #827** (FinLit AI plan E1; a new switch row and new Redis keys, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `feature_flags` row `ai_cards_open` (migration `314_ai_cards_open.sql`), off | one row | the database | `DELETE FROM feature_flags WHERE name = 'ai_cards_open'` (the route then stays closed) |
| `ask:open:v:<day>:<hash>`: a visitor's answer cards of the day, by a keyed hash of address, browser and day; the address is never stored | new keys, a few bytes each, kept 2 days | Redis | expire on their own |
| `ask:open:m:<month>:<user id>`: a Free member's answer cards of the month | new keys, a few bytes each, kept 40 days | Redis | expire on their own |
| `ask:served:YYYY-MM-DD` gains `open_card` | one more number in the daily hash | Redis | expires with the hash |

**18 Dec 2026, task #767** (FinLit AI plan B3, answer cards; new Redis keys and new fields in an existing hash, nothing removed or moved, no database change; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ask:card:c1:<tier>:<hash>` (`finlit/ask/cards.py`): an answer card built from the Glossary or the Learn docs, by the Learn access tier (`free` or `paid`) and a hash of the question's words; the card's text, links and kind only, never the question, the member or their plan beyond the tier | new keys, written by the nightly `ask-cards` job (kept 36 hours) and when a member's question is answered by such a card (kept 6 hours); measured 984 to 1,624 bytes a key in Redis (18 Dec 2026, local copy of the full library); at most about 1,000 keys from the job (500 questions, 2 tiers), so about 1.6 MB at most, plus the asked ones | Redis (a cache: an empty Redis builds them again) | they expire on their own; `redis-cli --scan --pattern 'ask:card:*' \| xargs redis-cli del` removes them at once |
| `ask:cards:last`: the nightly job's last summary (counts by tier and kind, the share answered, where the questions came from; no question text) | one key, kept 8 days, a few hundred bytes | Redis | expires on its own |
| `ask:served:YYYY-MM-DD` gains two fields, `card` (answers given as a card, also counted in `computed`) and `card_ms` (their milliseconds from the question to the card, added up) | two more numbers in the existing daily hash | Redis | expires with the hash (120 days) |

**18 Dec 2026, tasks #759 and #760** (FinLit AI plan B1 and B2: two new database tables, nothing removed or moved; created at the first deploy of these changes, `worker migrate`; the live database was 6.4 GB and the disk 68.4% used on 17 Dec 2026, `/api/jobs/status`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ai_piece` (migration 250, task #760): the Learn sections cut at their sub-headings for FinLit AI's search, rebuilt by the loader with the section chunks (`ai_chunk`) at every `learn-docs` run | new table; measured on a local copy of the whole library: 12,921 rows, 23 MB compacted with its indexes (`ai_chunk`: 8 MB); between two runs about twice that until autovacuum reclaims the old rows, as for `ai_chunk` | the database | drop the table and remove migration 250 (the loader then fails its insert, so revert the PR, not the table alone) |
| `own_vectors` (migration 249, task #759): our own vectors, one row a window (384 bytes) | new table; measured locally: the 12,921 Learn pieces make 13,277 rows, 8.7 MB; a filing passage takes 1 to 2 rows, about 0.7 KB each with the index (the live count of passages is not measured here) | the database | `DELETE FROM own_vectors` (they are made again by the night job) |

**18 Dec 2026, task #768** (FinLit AI plan C2, filing-day updates: one new database table and new rows in existing tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `filing_day` (migration 257): one row per new results filing, presentation or transcript the evening job `filing-day` handled, with the time of each step (filed on the exchange, stored by FinLit, kept, meaning, article, What changed line) and the read's outcome; no member data, no document text | new table; about 250 bytes a row; a few hundred rows on a results-season evening (about 60,000 a year, about 15 MB; estimate, not measured live yet); never pruned | the database | drop the table and remove the job (its lines in `doc_change` stay, kind `filing`) |
| `doc_change` rows of kind `filing` (line key `filing:<symbol>:<fy>Q<q>`): one line per company and quarter in its industry's and sub-industry's Learn doc | new rows, rewritten in place when the quarter's figures arrive or another filing of the quarter is kept (never a second row); the Learn loader leaves them alone (it writes only the pack's own lines) | the database | `DELETE FROM doc_change WHERE kind = 'filing'` after a copy |
| The filings' pages, passages and articles (`document_pages`, `doc_passages`, `doc_articles`, `doc_history`) | the same rows doc-history, doc-index and doc-articles write, only earlier in the evening; measured on 30 real filings of 12 companies: 923 pages kept | the database | as for those jobs |
| `flows_meta` keys `filing-day:cursor` (the newest feed id read) and `filing-day:last` (the last run's summary) | two small rows | the database | delete the rows: the next run starts from the last 48 hours |

**18 Dec 2026, task #764** (FinLit AI plan A5: two new database tables and one switch; nothing removed until the switch is turned on; created at the first deploy, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `doc_figures` (migration 254): each deep report's price-moved figures, worked out from the stored scores by every `learn-docs` run | new table; 5 rows (one per deep report), about 10 to 60 KB of JSON each (measured locally) | the database | drop the table and remove migration 254 with the PR (the page then shows the figures as written) |
| `doc_figures.figures` (task #766): each night also reads every industry company's last four quarters of net profit from `snapshots` (financials section, read only) and adds `pe_ttm` per company, `median_pe_ttm`, `with_pe_ttm`, `total_value_cr_gross` and `left_out` to the same JSON; the group sums leave out the companies `finlit/learn/measures.py` OVERLAP names | no new table; a few hundred bytes more per row | the database | revert the PR (the next night writes the JSON without the new keys) |
| `doc_figures` by level (task #776): a deep report of a macro sector, sector or sub-industry reads its own group's companies (`finlit/learn/groups.py`; before, `industry = <name>`); the `industry` column holds `<level>:<name>` for those (an industry doc keeps its name) | no new table; one row per deep doc as before. Measured from the 18 Dec universe: the largest row (Consumer Discretionary, 1,500 companies) about 274 KB, all 227 docs about 4.2 MB once all are deep, each row overwritten nightly | the database | revert the PR (a sub-industry doc then reads its parent industry again; macro and sector docs show their figures as written) |
| `doc_section_archive` (migration 254): the copies of old Learn section versions taken out of `doc_section` | new table, empty until the switch is on; each batch of up to 500 versions is gzip-compressed NDJSON of every column as stored, with its SHA-256 and row count | the database | `finlit.learn.versions.restore(conn, id)` writes a batch back (it refuses a batch whose SHA-256 does not match) |
| Old Learn section versions (`doc_section`, not current) | measured every night (flows_meta `learn:versions`, `GET /api/admin/learn/versions`); **removed only while `learn_version_trim` is on** (off at deploy), at most 10,000 a night, each batch only after its copy in `doc_section_archive` is read back and its SHA-256 and count match, in the same transaction. Kept always: the current version, the newest 5 of each section, the newest of each calendar quarter, and every version of the last 30 days | the copies in `doc_section_archive`; also the nightly backups (14 days on the FinData server) | switch `learn_version_trim` off (Console > Data health > Features); restore any batch as above |
| The 5 deep reports (`finlit/learn/data/deep/*.json`) | their price-moved figures wrapped in marks (`<span class="lv" data-lv="…">`); the text is unchanged except 2 wordings ("rose 53.9%", "15 of the 40"), and 39 of the 46 ranking sentences kept as written now say "(prices of 17 Dec 2026)" (the other 7 already named their date); the next `learn-docs` run writes one new version of each changed section | the repository and the database | revert the PR; the next run writes the old text back |

**18 Dec 2026, task #791** (FinLit AI plan A12b: five new database tables; nothing removed; created at the first deploy, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `unlisted_company` (migration 292): the unlisted companies (the editor's register, `finlit/unlisted/register.json`, 43 rows; the per-industry files of `docs/learn-deep/unlisted/` replace rows they hold) | new table; about 50 rows, a few KB | the database | drop the five tables and remove migration 292 with the PR |
| `unlisted_figure` (migration 292): every reported figure with its link, page, quote, period and source SHA-256; a figure is never changed in place (a new value supersedes the old row, both kept) | new table; measured locally on the live sources of 18 Dec 2026: 248 rows on the first run (AMFI's last three quarters for 40 fund houses, TRAI's October 2026 tables), about 80 + 8 more a month; under 1 MB a year | the database | as above |
| `unlisted_flag` (migration 292): a document to rebuild because a newest-period or changed unlisted figure arrived | new table; measured locally: 176 rows on the first run, about 180 a month; cleared (never removed) by the builder | the database | as above |
| `unlisted_industry_total` (migration 292): an industry's official counts and totals from A12a's per-industry files ("totals"), the base of a listed-and-unlisted count or a market share; official hosts only, never changed in place | new table; a few rows per document (empty until A12a's files land) | the database | as above |
| `unlisted_source` (migration 292): one row per source family (13), its last read, period, link, SHA-256, counts and unmatched names | new table; 13 rows | the database | as above |
| `unlisted_figure` and `unlisted_industry_total`, task #797 (A12b part 2): the General Insurance Council's and FADA's monthly figures | no new table; measured locally on the November 2026 releases: 157 figure rows and 8 industry totals a month (under 1 MB a year) | the database | revert the PR (the rows stay, marked by `reader` 'gic' and 'fada') |
| `unlisted_source.seen_links` (migration 293, task #801): the offer documents already tried, read or refused, so each is downloaded once | new column; a few hundred addresses a year | the database | `ALTER TABLE unlisted_source DROP COLUMN seen_links` and remove migration 293 with the PR |
| `unlisted_figure`, task #801 (A12b part 3): restated figures from SEBI's draft abridged prospectuses | no new table; measured: 61 rows for 3 documents (about 20 a document) | the database | revert the PR (the rows stay, marked by `reader` 'sebi') |
| `entities` and `entity_aliases`, task #806: one entity `unl:<key>` per unlisted company (about 117) and its names of two words or more (about 2 each), written by the `world-entities` job | no new table; a few hundred rows | the database | revert the PR; the next `world-entities` run retires the `unl:` entities (they are no longer built) |
| The image: `docs/learn-deep/unlisted/` copied to `/app/finlit/unlisted/files/` (Dockerfile) | one folder of small JSON files (now only its README) | the image | remove the Dockerfile line |
| TRAI's release PDF (about 6 MB), since task #797 GI Council's (450 KB) and FADA's (740 KB), since task #801 SEBI's abridged prospectuses (under 1 MB) | streamed to a temporary file while it is read (the first 6 pages), deleted when the read ends; never kept in Redis | the jobs container's temporary folder, for seconds | nothing to undo |

**18 Dec 2026, task #816** (FinLit AI plan D14, broker import read-only; migration 300):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The switch `broker_link` (feature_flags) | one new row, off | the database | delete the row and remove migration 300 with the PR |
| A linked broker's holdings | held 10 minutes in Redis (`broker:import:<member>:<nonce>`), this member only, read once then deleted; the broker's token is never stored anywhere | Redis, for minutes | nothing to undo (they expire by themselves) |

**18 Dec 2026, task #821** (FinLit AI plan D9, the learning loop; migration 302):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ai_learning_gap`: counts of missed questions by bank id, kind of miss, reason and Learn document; never a member's words | new table; measured locally: 1,000 votes on 10 different questions made 46 rows (one per bank question, reason and document); a few thousand rows a year at most | the database | drop the table and remove migration 302 with the PR |
| `ai_learning_mark`: how far the votes have been read | new table, 1 row | the database | as above |
| `ask_check_runs` constraint: the question set "members" allowed | the check constraint recreated with one more value; no rows changed | the database | recreate it without 'members' |

**18 Dec 2026, the server's RAM** (the server swapped every minute: 157 to 274 MB of RAM free, 1.6 GB of swap used, compressed swap `zram0` 950 of 953 MB full, the disk busy 85 to 99%, a page's first byte 13.2 s; measured with `/api/jobs/status` and the owner's read-only commands at 08:40 to 09:20 IST):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The second website container `app-b` (build 774ec79, left by the handover of 06:44 to 06:59 IST that was cut off; 46 MB RAM and 334 MB swap) | retired by hand at 09:25 IST, the deploy script's own way (`deploy.lock` held, marked as leaving for Caddy, stopped with 30 s to finish, removed); Caddy no longer sent visitors to it | nothing kept: a container holds no data | the next deploy makes app-b again when it hands over |
| The website container `app` (about 870 MB: 434 MB of its own memory in RAM and its whole 500 MB of swap) | restarted at 09:41 IST with `deploy.sh restart app` (a zero-downtime handover, ready after 59 s); it came back on the image already marked current, build 774ec79, whose changes against 0abe85c are Learn files only (no migration) | the same container, about 200 MB after the start | nothing to undo (`deploy.sh rollback` goes back a build) |
| Automatic deploys | paused at 09:34 IST by someone else; every deploy since 06:44 IST was stopped by systemd after 45 minutes (`TimeoutStartSec`) while its database backup was still running in the swap; resumed by the owner at 09:59 IST | `/opt/finlit/state` (`auto_paused` removed) | `auto-deploy.sh pause` |
| What the website loads at start | pandas, scipy (#1730), the AI libraries and numpy (#1733) on first use only: 278 MB to 134 MB at start, measured locally | the code | revert the PRs |
| The website's own memory | every host sample now carries it (`webRssMb`, `webSwapMb`, `webCgMb`, `webCgSwapMb`, `webAnonMb`, `pyBlocksK`, `webUpMin`) and, since 23 Dec 2026, the website's last heap trim (`trimFreedMb`, `trimMs`, `trimTotalMb`, `trims`; finlit/memtrim.py, nothing stored besides these figures) and, since 24 Dec 2026, `webCgMaxMb` and `webCgSwapMaxMb` (the website container's real ceilings, `memory.max` and `memory.swap.max`, so a changed default is seen applied) and `webCgLowMb` and `webLowEvents` (the website container's `memory.low`, the protection `deploy/aws/web-protect.sh` sets, and how often the kernel had to go below it; two numbers) and `jobs`: the names of the jobs the supervisor reported running that minute (read from its own heartbeat in Redis, only while it is fresh; names only) and, hourly, its 12 biggest in-memory holders by code name (`/api/jobs/status` "webMemory", Redis `hostwatch:holders`, 48 snapshots, a few KB), to find what grows (finlit/webmem.py) | Redis (a cache) | revert the PR; `DEL hostwatch:holders` |

**21 Dec 2026, where the website's memory lives** (the owner's readings at 22:12 UTC: the website 434.5 of its 500 MiB in RAM plus about 400 MB in swap, so about 800 MB in all; compressed swap `zram0` 874 MB of pages in 271 MB of RAM, 892 of 953 MB full; the swap file 516 MB used. The hourly holders name under 100 MB of it. Read-only figures, nothing removed or moved):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The hourly snapshot of the website's memory (Redis `hostwatch:holders`, 48 kept, shown in `/api/jobs/status` "webMemory") | each snapshot also carries `heavy` (which heavy libraries a feature has loaded since the start, module names only) and `modules` (how many), `heavyBy` (22 Dec 2026: for each heavy library, the route template and the FinLit module name that first loaded it, and when; never a path, symbol, query or member), `smaps` (the process's memory by kind: heap, anonymous, mapped files, stack, swap; the biggest anonymous mappings' sizes) and `pymalloc` (Python's small-object pools: arenas and bytes in use), numbers only; a few hundred bytes more per snapshot | Redis (a cache) | revert the PR; `DEL hostwatch:holders` |
| Console: `GET /api/admin/memory[?deep=1]` and `POST /api/admin/memory/trace?seconds=` (administrators with their authenticator code only) | the same split plus the biggest mapped files by base name; with `deep=1` the 12 biggest holders measured exactly (every object each reaches, counted once, at most 3 million objects); and an on-demand tracemalloc window (10 to 300 s, one at a time, written to the audit log) naming the code lines that allocated in it; kept only in the website process until the next restart | the website process | revert the PR |

**21 Dec 2026, memory headroom (PR #2028)** (MemAvailable 259 MB at 13:45 UTC, the owner's `free -m`; the jobs gate keeps 250 MB, so results (190 MB) could not start. `/api/jobs/status` at 13:38 UTC: MemAvailable 208 MB, swap 1224 MB used, swap-in 79.5 pages/s, the website 277 MB in RAM plus 247 MB in swap. Nothing removed or moved; no data touched):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Postgres's and Redis's memory settings (`shared_buffers`, `effective_cache_size`, `work_mem`, `maintenance_work_mem`, `max_connections`, Redis `maxmemory`) | read from `/opt/finlit/.env.aws` (`PG_SHARED_BUFFERS`, `PG_EFFECTIVE_CACHE_SIZE`, `PG_WORK_MEM`, `PG_MAINTENANCE_WORK_MEM`, `PG_MAX_CONNECTIONS`, `REDIS_MAXMEMORY`); the defaults are the old values, so the merge restarts neither db nor redis (same `docker compose config --hash`; `backend/tests/test_memory_headroom.py`) | `deploy/aws/docker-compose.aws.yml`; the steps are in `deploy/aws/README.md`, "Memory settings" | revert the PR (nothing changes while `.env.aws` has no such line) |
| `PG_SHARED_BUFFERS=128MB` (**applied 21 Dec 2026, 22:41 UTC**) | added to `/opt/finlit/.env.aws` by the owner (a copy first: `/opt/finlit/.env.aws.bak-shared-buffers`, both sha256 `1bbd5fc6…ab3cd8`), `CHECKPOINT`, then db alone recreated (`up -d --no-deps --force-recreate db`; started 22:41:18 UTC, `/api/health` 200 within 15 s). Checked: no long job running (the `calendars` run began at 22:41:26, after the db was back). `SHOW shared_buffers` = 128MB. Measured (owner's readings, before 22:12 → after 22:50 → after 23:17 UTC): Shmem 258,480 → 146,388 → 145,956 kB (**−110 MB, lasting**); db container 343.6 → 206.4 → 281.4 MiB (its connections and cache warming again, inside the smaller buffers); MemAvailable 305 → 484 → 355 MB (the middle figure is flattered by an unrelated website restart at 22:36 UTC) | the server's `.env.aws` | `sudo cp -p /opt/finlit/.env.aws.bak-shared-buffers /opt/finlit/.env.aws` (checksums must match), then `CHECKPOINT` and recreate db again, in a quiet moment |
| What the website does after a start, measured with the malloc setting live (both website processes show `MALLOC_MMAP_THRESHOLD_=131072`) | the website restarted at 22:36 UTC; 41 minutes later it held 386.7 MiB in RAM plus 238 MiB in swap (cgroup `memory.swap.current`), about 625 MiB against its 500 MiB limit, the same growth as before the setting (about 524 MB at 38 minutes and 653 MB at 43 minutes up, 21 Dec host samples). So the growth is data the process keeps, not memory the allocator holds back: the next step is to measure which holders (`/api/admin/memory?deep=1`) and cap them. Compressed swap `zram0` 895 of 953 MB used (879 MB of pages in 278 MB of RAM), the swap file 205 MB | (a reading, nothing changed) | — |
| Byte caps on the website caches that grow with distinct requests (`finlit/bytecap.py`): deals pages (`dealsapi`, 16 MB besides 300 entries), advanced-chart tables (`advanced/table`, 16 MB besides 256), superinvestor traits (`p2_traits`, 8 MB besides 400) | each entry's size recorded when stored (exact for text and bytes, webmem's estimate for nested results); past the cap the oldest go first, never the one just stored. The launch rule: no web cache grows with distinct requests without an entry cap and a byte cap (`results` quarters: #2186) | the website process | `CACHE_CAP_DEALS_MB`, `CACHE_CAP_ADVANCED_MB`, `CACHE_CAP_P2_TRAITS_MB` in `.env.aws`, or revert the PR |
| ONNX Runtime's memory arena, every model session (`ask/ownvec.py`, `ask/ownrank.py`, `world/embed.py`, `sentiment.py`; `finlit/ortopts.py`) | off: the largest working memory a run needed is no longer kept for the life of the session. Measured 22 Dec with the image's bge-small: after a batch of five 512-token windows 200 MB kept instead of 323 MB; a question vector 3 ms either way; vectors and scores identical bit for bit (`tests/test_onnx_arena.py`) | the code | `ORT_CPU_ARENA=on` in `.env.aws` (no code change), or revert the PR |
| Autovacuum's memory (`autovacuum_work_mem=32MB`, `autovacuum_max_workers=2`; PR #2660, **applied 30 Dec 2026**) | new `-c` flags in the db command (env `PG_AUTOVACUUM_WORK_MEM`, `PG_AUTOVACUUM_MAX_WORKERS`): the peak goes from 3 x 64 MB to 2 x 32 MB. The deploy that brings them restarts the database, so the PR is merged only inside the quiet gap | `deploy/aws/docker-compose.aws.yml` | revert the PR, also inside a quiet gap (the revert restarts the database again) |
| Autovacuum caps checked live (PR #2660, merged 30 Dec 2026 21:51 IST with no long job running; deployed as `1ac7786` by 22:54 IST, inside the quiet gap) | the deploy recreated the database once; the owner's read-only check on the server (`psql ... pg_settings`): `autovacuum_max_workers = 2`, `autovacuum_work_mem = 32MB`, `shared_buffers = 128MB` | the database | revert PR #2660 inside a quiet gap, or `PG_AUTOVACUUM_WORK_MEM=-1` and `PG_AUTOVACUUM_MAX_WORKERS=3` in `.env.aws` and recreate db |
| glibc's mmap threshold for every Python process (`MALLOC_MMAP_THRESHOLD_=131072`, next to `MALLOC_ARENA_MAX=2`) | `deploy/start.sh` (website, site backend, migrations) and `deploy/jobs.sh` (supervisor and every job); a freed block of 128 KB or more goes back to the kernel at once. Synthetic burst, measured locally: 185 MB held after the free by default, 13 MB with it. Gain on the server not measured yet | the image; the website gets it at its normal zero-downtime deploy, the jobs at their next `deploy.sh jobs` | revert the PR |

**18 Dec 2026, task #773** (FinLit AI plan C0, the filing feed after FinEdge: two new database tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `gov_schemes`, `gov_scheme_releases`, `gov_scheme_candidates`, `gov_scheme_state` (migration 304, task #825): the central schemes, each PIB release that names one (title, date, link, the amount and period it states), releases announcing an unlisted scheme, and the last release read; no member data | new tables; about 32 schemes, a few hundred releases a year (about 300 bytes each): under 1 MB a year; never pruned | the database | drop the tables and the job |
| `ai_cost_log` columns `route`, `outcome` and `ai_cost_daily` (migration 284, task #780): every outside AI call, counts only (feature, provider, model, route, tokens, seconds, cost, outcome; no prompt, answer, question, member or document text), and its daily sum per feature | about 100 bytes a call; estimated 2,000 to 10,000 calls a day across articles, KPIs, checks, the re-ranker, Gemini and the AI router: 0.2 to 1 MB a day, 70 to 365 MB a year (measured live from the first week); the rollup a few hundred rows a month. Kept: no 90-day delete (the owner's rule of 11 Dec 2026); a prune, after a verified copy, is the team's decision | the database | drop the columns and the table; the features are unchanged |
| `ai_coverage_runs` (migration 303, task #823): the FinLit AI coverage table once a month (summary and the checks of each data family; no member data) | new table; one row a month of about 10 KB: about 120 KB a year; never pruned | the database | drop the table and the job |
| `training_pairs` (migration 285, task #782, plan F1): each distinct input and reply of an outside model for a feature whose input is public (filing articles, KPIs, company briefs, the mutual fund summary, the AI router's public tasks), zlib-compressed, with the checks' verdict and counts and where the input came from; no member id, nothing a member wrote or owns | about 300 to 500 KB a year per 1,000 small replies; the large ones are the filing prompts (up to 400,000 characters each, about 25% after compression): at about 300 articles and 300 KPI reads a day roughly 5 to 10 MB a day, 2 to 4 GB a year (estimate; measured live by `GET /api/admin/ai-costs/pairs`, its 14-day growth, from the first day). Kept: nothing deleted (the owner's rule of 11 Dec 2026). Should go into the off-server backups (F1: "copied off the server with the backups"); a move of old pairs off the server, after a verified copy, is the team's decision. `PAIRS_STORE_CAP_MB` (default 3,000; confirmed by the coordinator 18 Dec): past it new pairs keep their reply and refs, not their input text; the Console card shows the table against the cap and warns from 80%; the team can raise it in `.env.aws` once the disk allows (the server decision is the owner's, task #542) | the database | drop the table; the features are unchanged |
| `ai_models` (migration 320, task #848, plan F7): one row per trained model, named by its SHA-256, with its manifest, its held-out eval and the features it may serve | a few KB per model; nothing deleted. The model files themselves never live on FinLit's server (made and kept on the free training machine and wherever the team keeps them) | the database | drop the table |
| `filing_feed_seen` (migration 272): each announcement once per source (FinEdge, the platform, FinLit's store) with its exchange time and when it was first seen; no text, no member data | new table; about 120 bytes a row; roughly 1,000 to 3,000 announcements a day for each source answering (three until FinEdge ends, then two): about 110 to 170 MB a year (estimate, measured live from the first evening); never pruned by the job (a prune, after a verified copy, is the team's decision) | the database | drop the table and the job |
| `filing_feed_daily` (migration 272): one row per day and source with the counts, delays and status | new table; three rows a day, kept | the database | drop the table |
| `flows_meta` key `filing-feed:last` | the last run's summary | the database | delete the row |
| `feature_flags` row `filing_feed_fill` (off) and, once on, the filings NSE lists that FinLit had not stored, added to `feed_items` as exchange filings | one row; then the missing filings only (de-duplicated by link) | the database | switch it off; the added rows are ordinary filings (source "Exchange filing") |

**18 Dec 2026, FinLit AI plan F3, local filing articles** (one new database table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `doc_articles_local` (migration 288): each kept document's article written from its own sentences (no model), its check report and its comparison with the model's article | new table; one row per kept document (about 7,000 today), a few KB each (estimate); never pruned | the database | drop the table and the job |

**18 Dec 2026, task #793** (FinLit AI plan C5, a line for every filing: five new nullable columns on `feed_items` and one partial index, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `feed_items.line`, `line_kind`, `line_rules`, `line_from_lead`, `line_at` (migration 278): each exchange filing's one-line summary and kind, made by rules | new nullable columns (adding them rewrites no row); then about 120 bytes a filing as the job fills them (estimate; the table's size is read in Console > Storage) | the database | drop the columns |
| `feature_flags` row `filing_feed_bse` (migration 321, off) and, once on, the filings of BSE-only companies FinLit had not stored, added to `feed_items` | one row; then the missing filings only (de-duplicated) | the database | switch it off; the added rows are ordinary exchange filings |
| `flows_meta` row `bse-filings:held` (task #946): up to which trading day the filings of BSE-only companies are held, the earlier holes, the last five days' counts | one row, under 2 KB, replaced at each `filing-feed-check` run | the database | delete the row: the next run writes it again, and until then pages say nothing about it |
| `feed_items_line_todo_idx`: the filings still without a line | a partial index, built at the migration like migration 237's `feed_kind_newest_idx` (writes to `feed_items` wait while it builds; the deploy runs in its window); it shrinks to nothing once the backlog is done | the database | drop the index |

**18 Dec 2026, the deploy run's time limit** (a server setting, no data removed or moved):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `finlit-auto-deploy.service` TimeoutStartSec, 45 minutes to 3 hours | measured first: the backup before the deploy of migrations 249 and 250 ran past 37 minutes, so the limit stopped the runs at 03:14 and 03:59 UTC before their deploy (journal), with one `pg_dump` running and no copy left behind (`docker top`); set by hand at about 04:10 UTC as the drop-in `/etc/systemd/system/finlit-auto-deploy.service.d/timeout.conf` (`systemctl show` printed `TimeoutStartUSec=3h`), and in `install-auto-deploy.sh` for any reinstall | the server's systemd settings | `sudo rm /etc/systemd/system/finlit-auto-deploy.service.d/timeout.conf && sudo systemctl daemon-reload` |

**18 Dec 2026, task #775** (FinLit AI plan D16, actions from chat: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `second_share_copy_936` (task #936, migration `347_second_share_copy.sql`): GATECHDVR's rows of `daily_candles`, `price_daily` and `companies` as they were on the day of the deploy, before the nightly candle job loads the share's own history over them (they held GATECH's prices), and one `check` row with the counts and checksums; and, from migration `349_second_share_codes.sql`, JISLDVREQS's rows of the same tables and GATECH's company row (`src` ends with the symbol) with a `check` row of their own. The same migration adds `companies.provider_codes` (the codes the data provider gave a share we had to correct; empty for all but three companies) | written once by the migration, about 1,100 small rows expected (not measured on the live database); never written again | the database | the way back is written in the migration file; once the corrected history has been checked against NSE's files and the owner agrees, `DROP TABLE second_share_copy_936` (the same closes are GATECH's own rows; the `check` row says for how many days) |
| `ask_actions` (migration `274_ask_actions.sql`): one row per action FinLit AI proposes (add to or take off a watchlist, set an alert, save a screen) and what the member did with it (proposed, done, cancelled, failed with the route's code, undone); the action itself runs through the site's own routes and is stored where it always was (`user_state.watchlist`, `alerts`, `user_state.screens`) | new table; a row is about 300 bytes (the details shown, capped at 4,000 characters); a member's rows older than 180 days are deleted on their next proposal; deleted with the account (`ON DELETE CASCADE`). Size on the live database not measured yet (empty at deploy) | the database | `DROP TABLE ask_actions` (only the record of proposals goes; every watchlist, alert and screen stays) |

**18 Dec 2026, task #838** (FinLit AI plan C3, rewrites on results season: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `doc_rewrite` (migration `312_doc_rewrite.sql`): each rewritten section of a flagged Full report, published (laid over the pack by the learn-docs run), held with its reasons (never shown) or superseded | new table; a few hundred sections a results season, a few KB each: well under 10 MB a year (estimate) | the database | `DROP TABLE doc_rewrite` and revert the PR: the pack's own text is shown again at the next learn-docs run |

**18 Dec 2026, task #781** (FinLit AI plan D18, memory and history: one new table, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ai_member_facts` (migration `276_ai_member_facts.sql`): the facts a member asked FinLit AI to remember, in their own words (at most 30 of 200 characters per member), shown and editable in Account > FinLit AI | new table; at most about 7 KB per member; deleted with the account (`ON DELETE CASCADE`) and by the member (one, or all). Size on the live database not measured yet (empty at deploy) | the database | `DROP TABLE ai_member_facts` (the members' facts go; take a copy first with `pg_dump -t ai_member_facts` and check its checksum) |
| `push_subscriptions`, `push_reminders` and `notifications.pushed_at` / `push_tries` (migration `319_push.sql`, task #854, FinLit AI plan D15): each browser or phone a member switched notifications on for (its push address on a browser push service and the browser's public key and secret for the message encryption; what it gets), one row per reminder made (member, company, result or call, day), and when each notice flagged for the browser was pushed | new tables and two columns; a few hundred bytes per device and per reminder, a few MB a year (estimate, not measured: nobody is subscribed at deploy). A device switched off or dropped by its browser is marked (`gone_at`), never deleted; a member's rows go with the account (`ON DELETE CASCADE`) | the database | `DROP TABLE push_subscriptions, push_reminders; ALTER TABLE notifications DROP COLUMN pushed_at, DROP COLUMN push_tries` and revert the PR (take a copy first with `pg_dump -t push_subscriptions -t push_reminders` and check its checksum) |

**18 Dec 2026, task #831** (FinLit AI plan D10, the morning brief: two new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `member_brief` (migration `310_member_brief.sql`): one row per member and weekday with something new: the brief's lines (companies, figures, source links; nothing the member typed) | new table; measured about 830 bytes a row stored (1,000 members, 21 lines each on a local copy); for 1,000 such members about 0.2 GB a year (not measured live) | the database | `DROP TABLE member_brief` and revert the PR |
| `alert_rules`, `alert_rule_state`, `alert_automatic`, `alert_settings`, `whatsapp_contacts`, `alert_events`, `alert_messages`, `alert_message_events`, `alert_weekly`, `company_news`, `company_news_filings`, `community_posts`, `alert_options`, `alert_testers` (migrations 380 and 381, task #958) | new tables, empty while the switch `alerts_v2` is off; about 1 kB for each sent alert; a removed alert goes after 30 days; a member's rows go with the account (`ON DELETE CASCADE`) | the database | `backend/finlit/alerts2/undo.sql`, by hand and after a backup; today's `alerts` table is never changed by it |
| Redis `alerts2:base:<day>`, `alerts2:done:<message>`, `alerts2:told:<cause>:<day>` | the 52-week range and usual volume of the names with an alert (about 150 bytes a name), and small marks | Redis | expire on their own (20 hours to 3 days) |
| `member_trend_alert` (same migration): one short row per member, company, quarter and measure already alerted | new table | the database | `DROP TABLE member_trend_alert` |
| `notifications` rows of kind `brief` and `trend` | one a member a morning, plus one per trend break | the existing bell table | the member clears them |

**18 Dec 2026, task #826** (FinLit AI plan A9, official alternate data: two new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `alt_point` (migration `308_alt_data.sql`): one value per series and month (GST collections, vehicle registrations, mutual fund flows, and since task #894 CEA's power generation, capacity and peak demand) with its official link, date and the line it was read from; a revised value adds a row and marks the old one superseded | new table; about 15 series x 12 months a year, a few hundred rows a year (kilobytes); a first live run stored 78. Task #894 adds 28 CEA series: 28 rows a month, about 340 a year (each row under 1 KB with its quoted line: well under 1 MB a year). Task #893 adds FADA's tractor growth and the listed makers' retail units and shares (54 maker series, family "vehicles"; no new table or migration): at most 55 rows a month, 53 in November 2026, about 660 a year (each row under 1 KB with its quoted table row: under 1 MB a year) | the database | `DROP TABLE alt_point` and revert the PR |
| `alt_source` (same migration): each family's state (ok, refused with the reason, ...) and the release links already read | new table; four rows | the database | `DROP TABLE alt_source` |

**20 Dec 2026, task #884** (FinLit AI plan A8 gap, trade policy and tariffs: two new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `trade_notice` (migration `323_trade_policy.sql`): one row per official trade-policy notice (DGFT's notifications, public notices and trade notices): family, number and year, title as published, date of issue, official link, the HS codes and chapters its title states and the Learn industries they map to, first seen, the SHA-256 of the row's source; never changed in place (a trigger refuses an UPDATE); a corrigendum is its own row linked to the notice it corrects | new table; measured on the test database with DGFT's two saved lists of 20 Dec 2026: 403 rows, 376 KB with its indexes (481 bytes a row on average); DGFT lists about 230 notifications and 180 public notices over three years, so a few hundred rows a year. Nothing is removed | the database | `DROP TABLE trade_notice; DROP FUNCTION trade_notice_no_update()` and revert the PR (take a copy first with `pg_dump -t trade_notice` and check its checksum) |
| `trade_source` (same migration): each family's state (ok, refused with the reason, ...), last try and success, the list pages read, the rows listed and refused | new table; four rows (32 KB with its index) | the database | `DROP TABLE trade_source` |

**18 Dec 2026, task #820** (FinLit AI plan A10, insider and SAST trades: two new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `insider_trade` (migration `301_insider_trades.sql`): one row per trade read from an insider-trading (Form C) or SAST (Regulation 29) filing already in `feed_items`, kept only when the form's own sum agrees; the person's name and category as filed, never a PAN, address or telephone number | new table; about 200 bytes a row with its indexes; some 100,000 rows a year (estimate: 150 to 300 such filings a day, 1 to 3 rows each; not measured on the live feed), about 40 MB a year | the database | `DROP TABLE insider_trade` and revert the PR; nothing else reads it but `/api/insider*` |
| `world_local_lines` (migration `287_world_local_lines.sql`, task #852, FinLit AI plan F3): one row per Global Desk story (its newest version) and per official wire item: the one-liner made with no model, the model's line of the same item when it has one, and how the two compare | new table; about 400 bytes a row with its index; a few hundred rows a day (estimate, not measured: the desk is not open yet), some 50 MB a year; a story's row is replaced when its version moves; nothing is removed | the database | `DROP TABLE world_local_lines` and revert the PR; only `/api/admin/world-local` reads it (the desk never does) |
| `insider_read` (same migration): one row per filing tried (ok, none, not a form, no text, failed with its retry date), so a file is never fetched twice | new table; one short row per filing | the database | `DROP TABLE insider_read` |

**18 Dec 2026, task #845** (FinLit AI plan C4, "Since you last read" and "tell me when": three new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `doc_read` (migration `306_learn_since_and_tell.sql`): per member, doc and view, the version of each section last read and when | new table; about 1 KB a row; for 1,000 members reading 50 docs each, about 50 MB (estimate) | the database | `DROP TABLE doc_read` and revert the PR; the page simply shows no "Since you last read" line |
| `learn_watch` (same migration): the companies and topics a member asked to be told about (at most 30 each) | new table; a few short rows a member | the database | `DROP TABLE learn_watch` |
| `learn_tell_state` (same migration): the learn-tell-me job's cursor and each doc's section-version signature | new table; one row per doc | the database | `DROP TABLE learn_tell_state` (the next run takes its bearings again and tells nothing old) |
| `notifications` rows of kind `learn` | one a member a night when something they follow changed | the existing bell table | the member clears them |

**20 Dec 2026, task #862** (FinLit AI plan A3-auto, step c, `docs/finlit-ai/A3-AUTO.md`: one new table and one switch, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `deep_auto_doc` (migration `322_deep_auto.sql`): one row per version of a deep report the pipeline wrote: its fact file, the writer's prose, the assembled report, the held slots with their reasons, the audit, the shadow scores, a SHA-256 of the report | new table, empty until the writer runs (steps b-d); about 250-400 KB a row; 227 docs with 5 versions each about 450 MB at most; nothing is removed (a newer published version marks the older one `superseded`) | the database | `DROP TABLE deep_auto_doc` (nothing reads it while nothing is published) |
| feature flag `deep_auto_publish` (same migration) | new row, **off**: nothing the pipeline writes is published (laid over the repo seed by the `learn-docs` run) until it is switched on after the shadow numbers pass | `feature_flags` | switch it off in Console > Features: the next `learn-docs` run writes the repo seed again |

**2 Jan 2027, what each release adds to the disk** (the admin bell: the disk read 78.2% at 10:29 IST and 83.3% from 10:58, and 76.0% at 11:17 once the cleaning had run; measured from the published images of ba002a71, e0eced64 and 36f3fd60, packed size):

| What | Before | After | How |
|---|---|---|---|
| New layers of each release's image | 437 MB of 730 MB | about 101 MB of about 512 MB | `Dockerfile`: no `chown -R finlit /app` (it stored a second copy of everything under `/app`, 218 MB); each COPY sets its owner; the four models (118 MB) come before the code, so a release that does not change them does not store them again |

Nothing was removed or moved on the server. The old images go with the usual cleaning, as before; until it has run the disk holds one image more, and the images now share most of their layers. The first release with this change still stores a whole new set. The files in the image, their owners and permissions are the same (compared file by file, 2,645 entries).

## Console > Storage (live, administrators only)

`/console?tab=storage` reads `GET /api/admin/storage` (`finlit/storage.py`) each time it opens and every five minutes while it stays open. It never changes anything.

| Section | What it shows | Where it comes from |
|---|---|---|
| Server disk | size, used (%), free, the 85% alert line | `statvfs("/")`, the same figure as the jobs status page and `df /` |
| What fills it | the database, its write-ahead log, the backups, the NSE daily files, sector pages and scores export, and the rest (system, Docker images, swap file, logs) | database functions, the `backups` volume mounted read-only at `/backups`, the mounted data folders; the rest is what is left of the used space |
| How fast it grows | disk and database change a day, days until the alert line and until full | table `storage_daily` (migration 141): one reading a day, refreshed at most hourly by the jobs watchdog and when the tab opens, kept 400 days |
| Inside the database | every table: total, data, indexes, large values (long text and JSON), rows, dead rows; grouped in plain words; TimescaleDB chunks compressed | `pg_total_relation_size`, `pg_stat_user_tables`, `hypertable_detailed_size` |
| Database backups | each dump, when taken, its size | `/backups` (read-only) |

## Backups

`deploy/aws/backup.sh` takes a backup every night at 02:00 IST and before an automatic deploy. Since 12 Dec 2026 a deploy that changes no stored data (none of `DATA_PATHS` in `auto-deploy.sh`: the SQL migrations, `store.py`'s `migrate()` and the start-up data steps it runs) reuses the newest saved copy when it is under `BACKUP_REUSE_MIN` minutes old (120; 0 = a new copy every time), and the log names that copy. A migration, a change to a start-up data step, a change that cannot be told, or no recent copy: a new copy, as before. Why: on 11 Dec 2026 the deploys took 15 full copies in 5.5 hours (3.5 minutes each when quiet, 8 to 24 under load), a copy ran 79 of the 134 minutes from 15:21 to 17:35 UTC, and about 20 jobs failed with TimeoutError behind them. **Today keeps its newest 3** (each deploy of the day can still be undone); **every earlier day keeps only its newest 1**; nothing older than 7 days stays; at most 14 in all; the newest is never removed. Checked by `deploy/aws/test-backup-prune.sh` (CI). The backups are copies for recovery only: nothing on the site or in the jobs reads them.

Off the server (11 Dec 2026): once `BACKUP_REMOTE` is set in `.env.aws`, `auto-deploy.sh` copies each dump to the other server within the hour, checks its SHA-256 there, and only then removes it here, always keeping the newest 2 here (`BACKUP_LOCAL_KEEP`). The other server keeps 14 days (the newest day up to 3 dumps, every earlier day its newest), about 14 GB. `deploy.sh offsite status` shows both sides; `deploy.sh offsite fetch FILE` brings one back for `deploy.sh restore`. Checked by `deploy/aws/test-backup-offsite.sh` (CI).

**In another region, and is it good? (22 Dec 2026, task #667; both off until the owner's settings are on the server, nothing removed or moved.)** `deploy/aws/backup-region.sh` sends one dump a night to an S3 bucket in another region or with another provider (`BACKUP_S3_ENDPOINT`), and `deploy/aws/restore-test.sh` loads the newest dump into a scratch database once a month (`deploy/aws/README.md`, the two sections of those names).

| What | Where | Undo |
|---|---|---|
| `restore-tests.jsonl` (the newest 24 results) and `region-copy.json` (the last upload), a few KB | the `backups` volume, beside the dumps; Console > Storage reads them | remove the setting; the files can stay |
| `region-sent` (one line per dump sent, with its SHA-256), `last_region_copy`, `restore_test_ok` and the like | `/opt/finlit/state` | as above |
| The dumps in the other place | the owner's bucket; only its own lifecycle rule removes them | the owner's decision |
| `region-upload.tmp.gpg`, only with `BACKUP_S3_PUBKEY`: the encrypted dump while it is sent, as large as the dump; `region-gpg/`, gpg's own small files, no private key | `/opt/finlit/state`; the first is removed after each upload | remove the setting |
| The scratch database | a throwaway volume, only while the test runs | goes with the container |

Measured before it was built, on a test database made with the site's own migrations and filled to about the live size (not on the server, 22 Dec 2026):

| | Small dump | Live-size dump |
|---|---|---|
| Database, dump file | not kept, 184 MB | 5,184 MB, 2,627 MB |
| Tables, rows loaded and counted | 9.4 million rows | 798 tables, 8,423,614 rows |
| Time at half a processor | 193 to 240 s | 780 to 847 s |
| Most disk used | 223 MB | 5,384 MB (its largest table was 3,817 MB there and 5,066 MB when restored) |
| Most memory used | 67 MB | 69 MB |

So the disk it needs is about 1.5 times the largest table, which is what it checks for. The upload was measured with a 1 GB stream: 18 MB of memory, 1.1 s of processor time. **Not measured:** either of them on the live server.

Where that server is (measured 13 Dec 2026, task #700): the FinData server, like the live server, is an EC2 server in Sydney (ap-southeast-2). Both addresses (54.66.237.222 and the live 54.253.190.17) are in AWS's published EC2 ranges for ap-southeast-2 (https://ip-ranges.amazonaws.com/ip-ranges.json). The privacy notice (/legal/privacy, "Where it is stored") says so, and `backend/tests/test_privacy_hosting_700.py` keeps the two in step.

**20 Dec 2026, Redis's leftover processes** (a container setting, no data removed or moved; measured with the owner's read-only commands at 09:11 to 09:30 IST: 83 zombie processes, all children of `redis-server`, PID 1442, up 25 days):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `init: true` on the `redis` service | Redis is PID 1 in its container and its health check runs a shell every 5 s; under swap pressure the check hits its 5 s timeout, Docker kills the shell and its `redis-cli`/`grep` children are handed to Redis, which never reaps them. A tiny init (as `app`, `jobs` and `app-b` have) reaps them | `deploy/aws/docker-compose.aws.yml`; the next deploy recreates Redis with it (`up -d ... redis`), emptying the cache once (it rebuilds itself) | remove the line; the next deploy recreates Redis without it |

Proven live 21 Dec 2026, 06:23 UTC (owner's read-only check, version 6e52bb5): `docker top finlit-redis-1` shows `/sbin/docker-init` as PID 1 with `redis-server` its child; 0 zombie processes on the host (83 before); Redis 19 MiB of 320 MiB. The host was not rebooted (up 26 days); the drop in swap at 18:05 UTC on 20 Dec was this deploy recreating Redis and restarting `app`.

**20 Dec 2026, WhatsApp alerts** (a new Docker volume, only once the owner sets `COMPOSE_PROFILES=...whatsapp`; nothing removed or moved):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The linked WhatsApp session of FinLit's own number (WAHA's login keys for that one number; a few MB). Members' data is not in it: their opt-ins and the message log are in Postgres (`whatsapp_links`, `whatsapp_log`, migration 309; the log is pruned after 30 days by the `whatsapp-send` job). | The `waha` container keeps the session here so a restart or deploy does not need a new QR scan. Losing it only means scanning the QR again in Console > WhatsApp. | named volume `finlit_waha_sessions`, mounted at `/app/.sessions` in `waha` only | Console > WhatsApp > Log out; remove `whatsapp` from `COMPOSE_PROFILES`; `docker compose ... stop waha`; then, after a copy (`docker run --rm -v finlit_waha_sessions:/s -v /opt/finlit/backups:/b alpine tar czf /b/waha_sessions.tgz -C /s .` and its checksum), `docker volume rm finlit_waha_sessions` |

**21 Dec 2026, 00:30 to 01:20 IST, task #899 (FinEdge ended) and the offload keys** (settings added and one copy made off the server; nothing removed; the owner ran each command in the server window and the result was read before the next; restarts done at 01:00 IST with no job running, the owner's exception to the 21:30-23:00 gap for that night):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `/opt/finlit/.env.aws` | backups first: `.env.aws.bak-20261221` (before the offload keys) and `.env.aws.bak-21dec` (before FINEDGE_ROUTE), each with a matching sha256. Added `OFFLOAD_GH_TOKEN` (93 characters), `OFFLOAD_SECRET` (a new random 64-character value, the same as the GitHub Actions secret, checked different from the token) and `FINEDGE_ROUTE=platform` (line 123). Checked by name and length only; no value was shown | the server's settings file; the two backups beside it | `sudo cp -p /opt/finlit/.env.aws.bak-21dec /opt/finlit/.env.aws` (or `.bak-20261221`), then `deploy.sh restart app` and `deploy.sh jobs force` |
| Website and jobs read the new settings | `deploy.sh restart app` (only 350 MB free, under the 400 MB `app-b` needs, so app restarted in place; Caddy held requests about 45 s, `/api/health` ok) and `deploy.sh jobs force` (no job running; the supervisor started 19:30 UTC). Console > Data health > Offloaded work then read both keys "set" | running containers | the undo above |
| The FinEdge export (`/data/exports/finedge_capture` in the `scores_export` volume: 642 MB, 128 files) | copied to the backup server (the FinData server, `ubuntu@54.66.237.222`) into `~/finedge_capture_20261221/` (outside `/srv/finlit-backups`, so the dump pruning never touches it), with the manifest `~/finedge_capture.sha256` (128 lines, made on the live server). There, `sha256sum -c` printed ALL-MATCH (642 MB, 128 files). The original stays on the live server | both servers; the manifest in `/home/ubuntu/finedge_capture.sha256` on the live server and beside the copy | nothing to undo; the copy can be removed there only by the owner's decision |
| Console > Data source: Announcements | Shadow → FinLit Data (00:43 IST, the switch log has the row); the other 17 datasets unchanged | Redis/database switch rows | Undo on the switch-log row |

**Corrected 26 Dec 2026 (#899):** this line said the stored copy of FinEdge's answers (`finedge_raw`) is in every nightly dump on the backup server. It is not: `deploy/aws/backup.sh` leaves `finedge_raw`'s rows out of every dump (`--exclude-table-data=finedge_raw`; its table and the plan are in them). The copies of the answers are the export files the capture writes on the live server (`/data/exports/finedge_capture`) and the one copy off it, the 21 Dec copy above (642 MB, 128 files); an answer stored after a tier's last export is only in the live database until that tier is exported again (`finedge_capture._due_tiers`, which since #899's fix of 26 Dec also exports a tier that can never read 0).

**13 Dec 2026, task #682** (a new Docker volume; nothing removed or moved; created at the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| The website's old build files (`/assets/*.js`, `*.css`, fonts). Measured before: 16.7 MB a build (503 files, no source maps); a build of a day earlier had 277 files (10.3 MB) the newer one does not. | Each website start copies its build's files in (only names not there yet). The website answers a missing `/assets` file from here. A file is removed 7 days after it left the live build; the whole archive is capped at 400 MB, oldest first; nothing is copied while the disk would keep under 2 GB free. These are copies of build output (the git history rebuilds them), the same for everyone, nothing personal. | named volume `finlit_asset_archive`, mounted at `/data/asset-archive` in `app` and `app-b` only (not `jobs`: its settings are unchanged, so no deploy replaces it for this) | remove the volume line and `ASSET_ARCHIVE_DIR` from `deploy/start.sh`, deploy, then `docker volume rm finlit_asset_archive` |

## The deploy check's history copy

`auto-deploy.sh` keeps a bare copy of the branch's last 20 commits in `/opt/finlit/state/git-cache` to choose the newest green commit. Each check (every 5 minutes) adds a pack of objects and git never tidies it, so by 11 Dec 2026 it had grown to **3.6 GB** (80 MB when new), a tenth of the disk. Since then the check reads its size once an hour and makes it again from nothing when it is over `HISTORY_CACHE_MAX_MB` (300, in `auto-deploy.conf`). `git-cache-root` is a copy left by a check run by hand with sudo; nothing reads it. Checked by `deploy/aws/test-auto-deploy.sh` section 13.

## Old build files (task #682)

`finlit/asset_archive.py`. A page Google fetched before a deploy and draws after it, or a tab left open, asks for the build files it was made with. Until 13 Dec 2026 those answered 404 once a deploy replaced them: 2% of Googlebot's requests in Search Console's crawl stats, many of them old chunks. The size is in the website's log line `asset archive: {...}` at each start (`deploy.sh logs app`). The cap is 400 MB, 1% of the disk.

**18 Dec 2026, S6 (task #666)** (new files inside the app image only; no volume, nothing on the server's disk outside the image; nothing removed or moved):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| A Brotli copy of each build script and style sheet (`/assets/<name>.br`, next to the file), written once by `frontend/scripts/precompress.mjs` in the image build. Measured 18 Dec 2026: 257 copies, 5.2 MB, beside 22.6 MB of plain files (their gzip would be 6.1 MB). | The website sends the copy, marked `Content-Encoding: br`, to a browser that takes br (`finlit/web.py` `precompressed`); every other browser gets the plain file, which Caddy compresses as before. The copies are build output, the same for everyone, nothing personal. They are not put in the old-build archive above (`asset_archive.servable` leaves `.br` out), so the archive's size does not change. | inside the image, `/app/web/assets` | remove the `precompress.mjs` line from the Dockerfile and deploy: the website then sends the plain files as before |

## Build cache

The app image is built on GitHub and pulled, so the server seldom builds. Keep the last stage of the `Dockerfile` in its order (what changes least first) and without a recursive chown: both decide how much each release stores (`tests/test_web.py`). The daily clean keeps `BUILD_CACHE_KEEP` (512mb, was 2gb) of build cache.

## Listings that no longer trade (task #789, 18 Dec 2026)
`listing_seen` (migration 311): one row per listed symbol: the last night the provider's whole-market quote list held it (`last_seen`), the first
day it was missing after that (`missing_since`, the day after its last stored close when FinLit holds one), that last close (`last_close`) and the
night it was first counted as not trading (`stopped_on`). Written by the `listing` job inside its own transaction (`screener/trading.py`
`record`); about 5,900 small rows, never pruned (a row is overwritten, never added twice). Nothing is deleted: a listing missing for more than 14
days is only left out of counts, sums, medians and screens, and comes back the night the list holds it again.

## Next steps (not done yet)

1. **Compress the price history.** `price_daily` is a TimescaleDB table with no compression. TimescaleDB compression usually makes past days 80–90% smaller and they read the same. It is not switched on yet because the price writer (`store._upsert_prices`) rewrites a company's whole six-year series on every report save, since splits and bonuses change past prices. With old days compressed, every save would unpack and repack them and slow the nightly jobs. First the writer must update only the recent days, rewriting old days only when the series changed (a split or bonus). Then a compression policy for days older than 30 days can be added.
2. **Store each daily price once.** The same daily prices are in `price_daily`, in `daily_candles` (Dhan, since 22 Nov 2026), and in each company's stored price section (`snapshots`, section `price`). Once `daily_candles` covers every company, keep one table and let the price section point at it.
3. **Copy backups off the server**: built on 11 Dec 2026 (`deploy/aws/backup-offsite.sh`, to another server over SSH; README "Backups on another server"). Once `BACKUP_REMOTE` is set, each dump is copied and checked there within the hour and the live server keeps only the newest 2 (7 GB of dumps on 11 Dec 2026 becomes about 1.8 GB). The S3 copy in another region (launch readiness item 2) is built (`deploy/aws/backup-region.sh`, task #667) and waits for the owner's bucket and key.
4. **Give back the space of dead rows** in the tables rewritten every day (the "Dead rows" column) with `pg_repack`, outside market hours.
5. **Clean up run logs** older than 180 days in tables with no clean-up rule (`ingest_runs`, `macro_run_log`, `macro_audit_log`, `digest_log`, `disclosure_runs`).

**18 Dec 2026, task #802** (FinLit AI plan C1: one new table, nothing removed; created at the first deploy, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `doc_facts` (migration 260): each Learn doc with a Full report, its facts worked out every night from FinLit's own database (`finlit/learn/nightfacts.py`), the fingerprint of the figures a report writes in words, and what moved | new table; one row per doc (227 at most), a few KB of JSON each (not measured live yet: read `GET /api/admin/learn/facts` after the first night); the step runs inside `learn-docs` with a 4-minute budget, the docs worked out longest ago first | the database | drop the table and remove migration 260 with the PR (nothing else reads it) |

**Task #720** (new Redis keys and one row, nothing removed or moved; written from the first deploy of this change):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `mg:day:YYYY-MM-DD` and `mg:seen:YYYY-MM-DD:<kind>` (`finlit/guardcount.py`): how often the model guard turned a reader away, by kind of reader and reason, and a HyperLogLog estimate of how many addresses; no address can be read back | new keys, written only when somebody is refused; each expires 100 days after its last write; at most 10 fields and five estimates of 12 KB a day (Redis's fixed largest size), so 100 days is at most about 6 MB, and far less while few are refused | Redis (counts only; nothing is lost elsewhere if they are emptied) | revert the PR; the keys expire by themselves |
| `feature_flags` row `guard_visitor_room` (migration 338), off | one new row | the database | delete the row with the PR's revert |

**23 Dec 2026, task #899** (FinEdge renewed to 22 Jan 2027: more files in the FinEdge export folder; nothing removed or moved by this change, no migration):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| Plan files: `finedge_plan_tier<t>_<stamp>.ndjson.gz` beside each tier export, one short line for each request of the tier (582,404 in all six on 23 Dec 2026) | written with every export from this change on; their size on the server is not measured yet (each manifest states it) | `/data/exports/finedge_capture` | revert the PR; the files can be made again at any time from the database |
| Interim exports, only when asked for by hand (`export-finedge-capture --all-tiers`) | one more export of a tier beside its newest complete one while requests are left to capture. The stored answers were 1.29 GB on 23 Dec 2026, so six interim exports can take about that much again; no file is started past 85% disk | the same folder; the newest interim export is kept until a complete export of its tier replaces it, and it never removes a complete one | delete by a new complete export |
| Superseded exports | as before, the newest complete export of each tier is kept; an older one now goes with its plan file | the answers stay in the database (`finedge_raw`) | a new export |
| `finedge_plan` | `finedge-ask-again --apply` sets chosen rows to pending and marks them in `meta` (`reask`, `reasked`); no row and no stored answer is removed | the database | the capture answers them; nothing to undo |

**26 Dec 2026, 22:20 to 22:40 IST, WhatsApp gateway switched on at fdp-1** (settings added on both servers, each after a copy; nothing removed; the owner ran each command and its result was read before the next; no restart of the live server, whose app and jobs read the new settings at the next deploy):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `WAHA_URL`, `WAHA_API_KEY`, `WAHA_HOOK_KEY` on the live server | appended to `/opt/finlit/.env.aws`; the two keys made by `openssl rand` on the server, never printed. Copy first: `/opt/finlit/.env.aws.bak-waha` (sha256 of file and copy both `5fb75a61394e5bd4…` before the append) | the live server's `.env.aws` | `sudo cp -p /opt/finlit/.env.aws.bak-waha /opt/finlit/.env.aws` |
| `WAHA_API_KEY`, `WAHA_HOOK_KEY`, `COMPOSE_PROFILES=whatsapp`, `WA_GW_FROM=54.253.190.17` on fdp-1 | the keys sent over the backup key's SSH login without printing them (fdp-1 counted 2), then the two switch lines; copy first: `/opt/fdp/.env.bak-waha`. `docker compose up -d waha caddy`: `fdp-waha-1` and `fdp-caddy-1` up | fdp-1's `/opt/fdp/.env`; the gateway's session in fdp-1's volume `waha_sessions` (finlitdata D312, SETUP.md section O) | on fdp-1: `docker compose ... stop waha && docker compose ... rm -f waha`, `sudo cp -p /opt/fdp/.env.bak-waha /opt/fdp/.env`, `docker compose ... up -d caddy` |
| Checked live | from the live server: `/wa-gw/api/sessions` with the key 200, without it 401 (the gateway's own refusal); from any other address 404 with an empty body (Caddy's closed route; `/wa-gw/x` and `/wa-gw/dashboard/` too); `https://data.finlitventures.com/healthz` ok, schema 079 | — | — |

Not done yet: the deploy that makes the live app read `WAHA_URL` (with PR #2660 in the 27 Dec quiet gap), the QR scan (Console > WhatsApp > Start) and the test message. The 20 Dec row above (volume `finlit_waha_sessions` on the live server) no longer applies: the gateway runs on fdp-1, and the live server's `COMPOSE_PROFILES` must not contain `whatsapp` (docs/WHATSAPP.md).

**1 Jan 2027, task #957** (My investments report: one new table and one switch row, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `report_copies` (migration `354_report_copies.sql`): one row per member and month, the member's whole report as of the month's last trading day, gzip; holds rupee amounts like the member's own lists, so it has the same rights and is in the nightly backup | new table; written by the job `report-copies` from the 1st of the month. Measured on a local copy with invented holdings: 54 KB a row for 150 shares, 3 ETFs and 1 fund in three views (6.5 KB a view for 9 holdings): 1,000 members with the largest lists would be about 650 MB a year, with ordinary lists 150 to 300 MB (not measured live). Never pruned: a copy goes only with the account or at the member's own word on Clear portfolio | the database | `DROP TABLE report_copies` and revert the PR (the copies already made are lost: copy the table first) |
| `feature_flags` row `my_report`, off | new row: while it is off only administrators get the report and the copies | the database | `DELETE FROM feature_flags WHERE name = 'my_report'` |

**1 Jan 2027** (task #961, fix 4; no file moved or removed):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `open_access` (migration `372_open_access_961.sql`): the companies whose Prism report is open to everyone, and whether Sector Pulse's all-sectors table is | new table, six short rows; changed with `PUT /api/admin/open-access`, no release needed | the database | `DROP TABLE open_access`: only the showcase company stays open |
| `plan_notices` (same migration): the address, plan, page and locked part of each "Notify me" | new table, one short row per address and plan; used for one email per plan; a signed-in member's row goes with the account | the database | `DROP TABLE plan_notices` once the emails are sent |

**1 Jan 2027, task #927** (offer documents of an IPO: three new tables, nothing removed or moved; created at the first deploy of this change, `worker migrate`):

| What | Done | Where it is now | Undo |
|---|---|---|---|
| `ipo_docs` (migration `371_ipo_docs.sql`): one row per link of an offer document: the address, its source, the type and date its own first page prints, when it was last checked and how that went. **The PDF is never stored**: not on the disk, not in the database, Redis, R2 or Cloudflare's cache (`Cache-Control: no-store`); it is streamed from its source while it is read | new table; about 4,900 rows once filled, under 3 MB | the database | `DROP TABLE ipo_docs` (the job finds the links again) |
| `ipo_doc_filings`: what SEBI's three public-issue lists named (company, type, day, address) | new table; 75 rows at first, a few a day | the database | `DROP TABLE ipo_doc_filings` |
| `ipo_doc_hunts`: when an issue's company and lead-manager websites were last looked through | new table; one row an issue at most | the database | `DROP TABLE ipo_doc_hunts` |
