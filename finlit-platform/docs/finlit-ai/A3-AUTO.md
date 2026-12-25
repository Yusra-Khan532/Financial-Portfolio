# A3-auto: the pipeline writes the deep reports itself (task #862, 20 Dec 2026)

**The owner, 20 Dec 2026, 12:30 UTC:** "make the pipeline write the documents automatically in their vector format as whatever the techniques it
was decided to follow." **And at 12:35 UTC:** "continue to build those kind of deep reports ... many things are not there according to the
competitor. Please upgrade it time to time. Make strong documents, deep documents, everything should be covered so that the question user asks,
everything should cover."

Today the 227 deep reports of plan step A3 are written by Claude sessions from each industry's fact file (`docs/learn-deep/STANDARD.md`). This
note is the design of the pipeline that writes them by itself, keeps them current and makes them searchable in FinLit's own vector format, with
the techniques the plan already decided and **no outside AI** (`NO-API.md`, Track F) and nothing heavy on FinLit's 2 GB server.

Read with: `STANDARD.md` (the sections, words and rules every report meets), `A3-RANKING.md` (the order), `PLAN.md` (A3, A5, A11, A12, B1, B2,
C1-C3, F6) and `NO-API.md` (F6: the own writer on free machines).

## The one idea: code writes every figure, the model writes only the words between them
A small open model on a free machine's CPU writes fluent sentences but can drift on numbers. So the pipeline never lets it write one.

1. **Code fills every table, list and figure from the fact file** (`backend/finlit/learn/autowrite/sections.py`): the highlights, the split by
   the next level down, the group at a glance, the worked example, the five quarters' sums, the latest quarter company by company, the peer
   table with its medians, five quarters of margins and of profit, debt and returns, the KPIs from filings, five years of revenue, valuation
   against returns, a fact line per company, the next largest, the questions answered from the figures, the terms and the method with its
   "Not covered here, and why" list. Each figure is the fact file's own, written the way the audit expects, and a figure that moves with share
   prices carries its live mark (A5), so the nightly figures keep it current.
2. **The model writes connecting prose in named slots** (56 per report: a lead per section, the overview, the business model, the quarter's
   story, the four drivers, the five risks, the policy and watch tables' rows, a paragraph per company, two more questions). Each slot comes
   with a brief in the standard's words, its word range, the aspects (A11) it is the place for, and the **handles** it may use.
3. **A handle is a figure the model cannot change** (`autowrite/handles.py`): `{{c.MARUTI.pe}}`, `{{q.revenue_yoy|rose}}`,
   `{{p.full.drivers.3}}`. The model writes the handle; code fills it with the fact file's figure, its unit and its live mark. Handles cover the
   group's figures (`g.`), the quarter's sums (`q.`), the split (`s.`), every company's ratios and returns (`c.`), every results item (`r.`) and
   every figure and date in the team's pack text (`p.`, the dated official figures and the companies' own statements the fact file carries).
   Filters give the sign (`|signed`), the word that follows it (`|rose`, `|up`, `|grew`, `|higher`, `|widened`, `|gain`, `|above`, `|rise`) or
   the figure as of the fact file's day (`|fixed`).
4. **A digit typed by the model holds the slot** (`Registry.check`): any digit outside a handle, an unknown handle or filter, markup, a call
   (the site's own `checks.check_words`) or a judgement word (cheap, expensive, attractive, undervalued, target, best ...). A held slot is
   never shown as written prose; the section keeps its facts-only sentences and the doc does not publish (the C3 rule). So **untraced figures
   are zero by construction**, and the audit proves it again.
5. A sentence that ranks or compares companies on a price-moved figure ("the highest", "the largest at", "runs from") keeps its figures as
   written and says the day they are of, "(prices of 17 Dec 2026)", exactly as `scripts/deep_report_live.py` does for a hand-written report.

## The flow (each step its own pull request)
| Step | What | Where it runs | Status |
|---|---|---|---|
| a | This note; the code-filled section templates and the handle registry; tests on the 5 pilots | repo | this PR |
| b | The runner task: the writer fills the slots of 10 docs on the offload contract of F6 (#1818: GitHub Actions first, Kaggle second), measured: slots passing, words, time, peak memory | free machine | next |
| c | The server side: the queue, the checks again on the server, held sections, versioned storage over the repo seed, Learn pieces (B2) and own vectors (B1) on publish, the Console panel, the switch (off) | FinLit server, light | after b |
| d | Shadow run on the 65 session-written reports, numbers beside them | free machine + server | after c |
| e | Switch on for the not-started ranks (odd 145+, even 58+), flipped in Console by the team or the coordinator, recorded on #862 | Console | after d's numbers pass |
| f | The coverage loop, weekly in the quiet hours: questions as the test, the public comparison, gaps turned into aspects, facts or rewrites | server, light | after c |

### 1. The queue
Docs not yet deep, in `A3-RANKING.md` order, then rewrites flagged by C1 (a doc whose figures moved) and C2 (a filing-day line). Never a doc a
session is writing: on 20 Dec (13:10 UTC) the A3 sessions hold odd ranks to 143 and even ranks to 56 (`queue.SESSION_RANKS`; even moved to 78 on 21 Dec, 06:00 UTC, when data-even took ranks 58 to 72 and the spares 74 to 78; then to 226, every even rank, at 07:30 UTC, split between data-even, A3-even-2 and A12b, so the pipeline writes no even rank unless the coordinator frees one; at 12:00 UTC odd 145 to 195 went to A3-odd and 197 to 225
to A3-odd-2 but 219, named in `queue.SESSION_HOLDS`, so the queue is the 55 A3-extra docs: odd 219 and 227 are redirected sub-industries), and any rank with an open pull request or a branch from
the last day. The queue reads `A3-RANKING.md`, the deep files on main and the open A3 branches named on #796 before it takes a doc.

### 2. Facts on the server
`scripts/deep_report_facts.py`'s logic (it reads FinLit's own routes today) becomes a light step of a NIGHT job, reading the database as the
nightly live figures already do (`figures.ROWS_SQL`), peak memory measured with hostwatch and kept within the job weights before it ships. One
fact file per queued doc, kept beside the doc's sections.

### 3. Writing, off the server
The server exports, per queued doc, the writer's brief (`scripts/deep_report_skeleton.py` makes it today: each slot's id, brief, words,
aspects and handles with their figures and meanings) through the signed offload export of F6. The runner fills each slot with the model,
checks every slot itself (the same `Registry.check`), retries a failing slot once with the reasons, and posts the prose back through the signed
results route. Each slot is offered only the handles it needs, within the model's context (step b trims the catalogue: the companies the
slot is about, the pack sections it draws on; a macro sector's full catalogue runs to 24,590 handles). The model is F6's Qwen3 1.7B (Apache-2.0, official GGUF, pinned by SHA-256, llama.cpp on CPU: 12-16 tokens a second, 4.3 GB
peak on the Actions runner). Step b measures whether it is good enough; if not, it measures a bigger Apache-2.0 or MIT model that fits the
runner's 16 GB and the workflow's time limit, pinned the same way, and records the choice and the numbers in the step's pull request.

**Measured (step b, 20 Dec 2026, PR #1889):** F6's Qwen3 1.7B passed 32-44% of slots and misread comparisons; Qwen3 4B (Apache-2.0, the
official GGUF at Q4_K_M, pinned by revision bc640142 and SHA-256 7485fe6f…fdf5) passed 62%, about 2 hours a report on 4 CPU cores (an upper
bound), 5.8 GB peak. **The writer is Qwen3 4B; Kaggle's free GPU is the main writing route and GitHub Actions the fallback** (2 reports a run on
CPU against the 6-hour limit; F6's order, Actions first, is reversed for this task because of the report length). Until step d's shadow numbers
reach the sessions', the pipeline stays facts-plus-held: the code-filled tables and figures, prose sections held. The earlier estimate below was
made before the measurement.

A report has about 5,000 to 6,000 words of prose: at 12-16 tokens a second that is roughly 8 to 12 minutes of generation per report on one
runner, so one workflow run (200 minutes) writes about 10 to 15 reports. The 132 not-started ranks are about 10 to 13 nights.

### 4. Checks, twice
On the runner and again on the server: the handle rule, then the whole deep report audit (`scripts/deep_report_audit.py`: the site's
pre-publish checks, depth, every figure traced, live marks, bases and sums, the overlap, the aspect map) on the assembled report. A failing slot
is held with its reasons; a doc publishes only when every section passes. The reasons go to the Console panel and, counted, to task #862.
The server also builds the report's Quick view as the page does (`learn/quickview.py`, task #890) and holds the doc unless it reads in 8 to 12
minutes (`store.quick_minutes`). Each slot's prose is split at its sentence breaks into paragraphs of at most 70 words (`handles.split_long`;
the one-line answers stay whole), because the Quick view shows each section's opening paragraphs only. Measured on 21 Dec 2026 over the 70
fact files with writer-shaped prose: one paragraph per slot read in about 23 minutes; split, 8 to 9 minutes at half the slots' words and 10
at their most, none outside 8 to 12. A facts-only report reads in 5 to 7 minutes and is held for that too (it is held anyway).

### 5. Storage
Versioned sections in the database (`doc_section` with its versions and `doc_section_archive`, plan A5 and C3, PR #1850), overlaying the repo
seed: the repo's `data/deep/*.json` files stay the seed and the pipeline never commits to the repo. A version is trimmed only after a checked
copy (matching checksum) exists in the archive (the owner's rule of 11 Dec 2026). Migration 322 is reserved for this work if the queue or the
writer's records need a table.

### 6. The vector format
On publish the doc goes through the same path as every Learn doc: the chunker cuts it into Learn pieces at its sub-headings (B2:
`learn/chunker.py` `pieces`, each company snapshot, each driver and risk its own piece) and the own-embed job gives each piece our own vector
(B1: local bge-small, `ask/ownvec.py`, no API). FinLit AI's `search_documents` and the Learn search then read it at once by keyword, company
name and meaning. (Task #861 is giving own-embed its first live turn; step c waits for it.)

### 7. Kept current
Prices, P/E, returns and values move every night through the live marks (A5) with no rewrite. C1's flags (figures that moved enough to change
a sentence) and C2's filing-day lines queue a rewrite of only the sections they touch, through the same writer and the same audit.

### 8. Shadow first
Step d writes all 65 session-written reports beside the sessions' own and measures, beside them: the audit pass rate, untraced figures (must
be 0), aspects covered, words per section, and a hand-read sample of 10 (fluency, accuracy of the words around the figures, repetition).
Publishing stays off behind the Console switch (default off) until the pipeline's numbers are at least the sessions'.

### 9. Console
A panel (Console > FinLit AI) with the queue, each doc's status (written, held with the reason, published) and the shadow scores; in step f,
each doc's "questions answered" score.

### 10. The coverage loop (step f)
Weekly, in the quiet hours:
- **Questions are the test.** FinLit's question bank (596, `qbank.py`), B8's head-to-head set and the learning loop's unanswered and
  thumbs-down questions (D9, counts only, never a member's words). For each doc, which of its industry's questions its pieces answer, by the B2
  piece test (`scripts/learn_piece_eval.py`, per doc).
- **The public comparison** already in the repo (tasks #754 and #766, the "Never behind" table in `PLAN.md`, `docs/learn-deep/`): public pages
  only, never copied, never named, never fetched round a refusal.
- **Each gap becomes one of three things:** a new aspect or section in `STANDARD.md` and `learn/aspects.py` (proposed in a pull request, with the
  questions it answers); a fact the fact builder must add (from FinLit's data or a filing; never a guess); or a rewrite of that doc's section
  through the same writer and audit.
- A per-doc "questions answered" score on the panel and on the scorecard's coverage row; the weekly change posted on task #862. When the
  standard changes, the A3 sessions are told through the coordinator, so their reports gain the new aspects too.

### Statements in the fact file (the coordinator, 21 Dec 2026: the owner's depth rule)
`scripts/deep_report_facts.py` now carries, for each company in `results_top`, its stored yearly balance sheet and cash flow (`statements`:
the last five fiscal years with their year ends, every row FinLit's statements hold, ₹ crore, from the same batch call that already gives the
results, so no new request), and a few figures worked out from those rows only (capex as a share of revenue; not for a lender: cash
conversion, net debt, receivable and inventory days). The KPI registry's per-company rows (each figure with its document, page and date) were
already in `kpis`. The audit accepts any number in the fact file, so a figure from these fields passes as a results figure does and a figure
in no field still fails (`tests/test_a3auto_862_statements.py`). Existing files take the block with `--refresh statements`, which keeps
every other figure, price and date. Guards (A3-odd's dry run, 21 Dec 2026), each withheld figure blank with its reason in `withheld`:
the capex plausibility rule (A3-odd's, adopted 22 Dec 2026 for the builder and every writer, refined the same day): with both fixed assets
and capital work in progress stored, capex larger than their sum by ₹10 Cr or more; where either is not stored (557 of the first 995
overshoots had no CWIP row: plants under construction), capex larger than revenue; and capex of 0 (under 1% of the investing outflow) while
that outflow is over 1% of revenue. Capex above revenue is no general test (renewable builders). On all 3,046 stored companies it withholds
964 of 12,957 capex rows (7.4%: 299 assets, 174 revenue fallback, 491 nil), every known fault (Hero, Mphasis, Berger FY26, SUMICHEM every
year, ZF CV FY22/FY24, OIL FY26, Sona FY22, Star Health) and keeps Reliance, IOC, Cummins, UltraTech FY22, Adani Green, NTPC Green, Acme,
SJVN, KPI Green and GIPCL; a year ending in another month than the company's usual one is a changed period
(`periods`) whose revenue ratios are withheld (Siemens, Ambuja FY22); net debt is against cash only (`net_debt_cash_only`) and a missing
borrowings row is not stated, never zero (Infosys). About 2 KB per company (measured on three); the builder runs on the writers' machines and the runner,
never on the server.

The pipeline's reports show them: the balance sheets section gains a table of each company's cash from operations, capital spending, free
cash flow, capex over revenue and (not for a lender) cash conversion, and a table of receivable and inventory days, net debt and borrowings,
each for its latest fiscal year, every figure the fact file's own (`sections._statement_blocks`). They cover the capex and working-capital
aspects, the third and seventh most often missing in the first coverage run.

### Rupee, rates, commodities, schemes and tax in the fact file (the coordinator, 21 Dec 2026)
- `macro_of()` (`macro`): the rupee, the repo rate, the real rate, the reserves and credit growth, each with its latest dated value, the value
  a year before and the change (points for a rate, % for a level), from FinLit's macro page (`/api/macro`), with each series' source; plus the
  group's own commodity series from one code table (`COMMODITIES`: Brent, natural gas, copper, aluminium, each industry with why), never a
  guess: an industry whose main input is not a stored series (cement, power, autos: coal, petcoke, steel) gets none.
- `schemes_of()` (`schemes`): the central schemes whose industries include the group, from FinLit's scheme table (`/api/schemes`), an outlay
  or period only with the release that states it. The live table was empty on 21 Dec 2026 (0 schemes, never read), so every file says so.
- `statements_of()` adds each company's finance costs and its effective tax rate (tax over profit before tax), blank with the reason for a
  loss, a nil profit or a tax credit.
- Reachable, by the 21 Dec coverage run: currency and rates 128 reports (+256 questions), taxes 127 (+254, the companies' rates; the duties
  themselves are not stored), energy and inputs 21 of 157 (+42: only the industries the table maps), schemes 0 until the table is filled.
  Refresh an existing file with `--refresh macro,schemes,statements`.

### The measure, built (21 Dec 2026)
`learn/autowrite/coverage.py` scores every deep report Learn serves: the standard's questions for each applicable aspect (task #871's
`aspect_meta.META`), answered when the aspect is covered with its evidence (the audit's own rule), and the question bank (596) counted by
bucket. Each gap is a fact (the fact builder adds it), a rewrite (the writer's text was held or not written) or unaccounted (the audit
already fails it). The Console panel shows the totals (`coverage`, kept an hour); `scripts/deep_coverage.py --out ... [--before ...]` is
the weekly run, whose lines are posted on task #862.

First run, 21 Dec 2026, 205 deep reports: 14,314 of 19,142 of the standard's questions answered (74.8%); every gap (2,414) is a fact, none a
rewrite or unaccounted. The facts most often missing: insider and SAST trades (205 reports), ESG disclosures (192), working capital and
cash conversion (173), energy, labour and logistics (157), organised against unorganised (153), government schemes (144), unit economics
(143), capital spending (140), currency and interest rates (128), taxes and duties (127). Bank buckets no aspect answers: ALT 18, BND 24,
CTY 35, EST 20, ETF 17, TRD 23 (bonds, countries, real estate, ETFs, trading and alternatives: not industry topics, so no new aspect is
proposed for them).

## When it runs: the Sunday pass (the owner, 20 Dec 2026, 12:40 UTC)
"Server jobs can build for Sunday. On Sunday our market is closed, so other things are closed too. Not much use of the services, the server is
fairly free. So the job can be done there to update the documents, deep reports."
- **Saturday night, off the server:** the offload runner (GitHub Actions first, Kaggle second) writes the queued docs' prose, so the sections are
  back for the Sunday pass.
- **Sunday, on the server, one weekly job (IST):** the facts of the queued docs (C1's `doc_facts`, #1790, once it is live), the second check
  and the audit of the returned sections, held or published versions in `deep_auto_doc`, then the `learn-docs` run lays the published reports
  over the seed, cuts them into Learn pieces (B2) and the `own-embed` job gives them our vectors (B1); then step f's weekly coverage loop.
- **Never older than 90 days** (the public comparison of 20 Dec 2026 found 52 reports there past 90 days, their date labels not matching their
  data period): every report states both its data period (the prices' date and the latest quarter) and the day it was written
  (`data_period`, `written`); a published pipeline report is queued for its rewrite at 75 days (`store.REWRITE_DAYS`), so with a weekly pass
  it never passes 90 (`MAX_DAYS`); any report past 90 days, the pipeline's or a session's, is shown in red on the Console panel.
- **Weekday nights stay light:** A5's live prices and C2's filing-day lines only.
- **Turns:** the job has a rhythm (weekly) and a weight, so the supervisor's starved rule of task #861 (PR #1883: a due job waiting longer than
  its rhythm plus 3 hours goes first) applies to it; it yields to the memory gate like every job and never starves or slows another.
- **Heavy first runs** (the first embedding of many docs, a backfill) run only on a Sunday between 21:30 and 23:00 IST with no long job
  running, in batches that resume.
- **Measured before it ships:** `/api/jobs/status` (memoryGate, jobs, supervisor) is read hour by hour: the jobs container's free memory and
  which other jobs run (the weekly ones, the backups). The job's weight and batch size are set from those numbers, recorded here and on task
  #862. Measured below on Monday 21 Dec 2026; a Saturday night and a Sunday are still to be read.

### Monday 21 Dec 2026, measured (public `/api/jobs/status`, one read every 30 minutes, 03:31 to 23:49 IST, 38 reads; from 14:03 to
16:46 about one read an hour, where a read failed or the reader was re-armed)
Correction (21 Dec, 12:40 IST): this table was first headed "Sunday 21 Dec"; 21 Dec 2026 is a Monday, a market day (the market opens at
09:15 IST). The readings are unchanged; what they say about Sunday is withdrawn below.
| IST | Free memory (MB) | Swap used (MB) | Load (1 min) | Gate's idle free (MB) | Job running |
|---|---|---|---|---|---|
| 03:31 | 235 | 1185 | 2.32 | 350 | discovery |
| 04:01 | 342 | 1410 | 1.97 | 350 | technicals |
| 04:31 | 278 | 937 | 2.04 | not shown | none |
| 05:01 | 346 | 1229 | 1.46 | 338 | data-shadow |
| 05:32 | 162 | 1238 | 0.57 | 338 | none |
| 06:02 | 369 | 1194 | 0.63 | 338 | none |
| 06:32 | 228 | 1096 | 3.16 | not shown | none |
| 07:02 | 174 | 1224 | 1.14 | 214 | portfolios |
| 07:32 | 274 | 1328 | 0.67 | 214 | portfolios |
| 08:01 | 185 | 1563 | 3.37 | not shown | filing-day |
| 08:32 | 230 | 1276 | 2.02 | 191 | ai-h2h-check |
| 09:03 | 229 | 1128 | 0.37 | not shown | doc-articles |
| 09:33 | 274 | 1615 | 4.74 | 170 | news-sentiment |
| 10:03 | 339 | 943 | 0.44 | not shown | none |
| 10:33 | 285 | 1059 | 1.69 | 168 | technicals |
| 11:03 | 526 | 1315 | 2.60 | 426 | none |
| 11:33 | 391 | 1461 | 0.77 | 426 | stress |
| 12:03 | 417 | 1402 | 0.99 | 426 | world-alerts |
| 12:33 | 188 | 1129 | 0.85 | 426 | ingest |
| 13:03 | 310 | 1295 | 1.95 | 426 | ingest |
| 13:33 | 298 | 1455 | 3.38 | 426 | results-light |
| 14:03 | 242 | 1568 | 1.18 | 426 | ai-h2h-check |
| 14:45 | 277 | 1368 | 0.56 | 168 | score |
| 15:46 | 268 | 1338 | 1.79 | 168 | company-docs |
| 16:46 | 232 | 2056 | 6.70 | 170 | filing-day |
| 17:16 | 461 | 1505 | 1.25 | 226 | ipo-prices |
| 17:46 | 225 | 1427 | 0.33 | 226 | presets |
| 18:16 | 400 | 1488 | 0.65 | 226 | none |
| 18:46 | 270 | 1214 | 0.74 | not shown | mf-screen |
| 19:16 | 269 | 1342 | 0.86 | 226 | none |
| 19:47 | 221 | 1108 | 0.59 | 226 | world-cluster |
| 20:17 | 231 | 1379 | 1.76 | 380 | learn-docs |
| 20:47 | 215 | 1453 | 0.55 | 380 | none |
| 21:18 | 180 | 1098 | 0.42 | 380 | none |
| 21:48 | 362 | 1482 | 0.60 | 380 | none |
| 22:18 | 172 | 1314 | 0.87 | 380 | none |
| 23:19 | 161 | 1293 | 0.25 | 380 | finedge-capture |
| 23:49 | 270 | 1445 | 1.11 | 380 | finedge-capture |

- Free memory 161 to 526 MB (median 269.5); the host's own recent samples went as low as 86 MB (04:01) and 93 MB
  (18:16). Swap in use 0.9 to 1.6 GB all morning and up to 2.1 GB at 16:46 (filing-day, load 6.7). The memory gate's cap per job is 800 MB; its idle free fell from 350 MB before dawn to 168 MB by 10:33, read 426
  MB from 11:03 to 14:03, and 168 to 226 MB after.
- A weekday morning is busy: discovery, technicals, data-shadow, portfolios, filing-day, ai-h2h-check, doc-articles, news-sentiment,
  stress, world-alerts, ingest and, in the afternoon, results-light, score, company-docs, filing-day, ipo-prices and, in the evening, presets, mf-screen, world-cluster, learn-docs and, from 23:19, finedge-capture, one at a time; the quiet gap 21:30 to 23:00 IST ran no job (172 to 362 MB free), with gaps between them (04:31, 05:32 to 06:32, 10:03, 11:03). This says nothing about
  Sunday; the earlier line "Sunday is not idle" is withdrawn.
- Not measured: a Saturday night 23:00 to 01:00 IST (the job's own window) and a Sunday. The next ones are Saturday 26 and Sunday 27 Dec
  2026; they are read the same way and added here and on task #862 before the job's weight is changed.
- **What this sets.** The server never writes prose (the runner does), so the job's server part is one GitHub call on Saturday night and, when
  the results come back, the checks one report at a time (0.3 s and 75 MB a report, measured 20 Dec), under the lowest free memory seen (161
  MB at a 30-minute read, 23:19 on a weekday with finedge-capture running; a Sunday is expected to be quieter). The job's weight stays 150 MB (two reports' checks with room) and the batch at most 12 reports a week; reports are
  checked one by one inside the results write, never side by side. The heavy first runs (embedding many published reports) stay in the
  Sunday 21:30 to 23:00 IST gap, in batches that resume, until a Sunday is measured.

## c2: the weekly offload task (task #862, built 20 Dec 2026)
- `world/offload/deep_writer_tasks.py`: the offload task `deep-writer` (export, validate, write, summary). The export names the week's docs
  (`plan`: rewrites due first, then the queue, then up to 3 shadow docs; at most 12). The runner (`deep_writer.run`, the client's compute)
  builds each fact file from FinLit's public routes exactly as the A3 sessions do (`scripts/deep_report_facts.py`), fills the code part, writes
  the prose and posts back the fact file and the prose. **Why the fact file is built on the runner:** C1's `doc_facts` (#1790) holds the
  companies, results and sums, not the pack text, other income, margins, five years or measures a report needs; building it on the runner reads
  the same public routes the sessions read and puts no compute on the 2 GB server. On the server, each fact file is cross-checked with
  `doc_facts` (the company count, the latest quarter's combined revenue within 1%); one that disagrees is kept held with the reason.
- **How the runner reads the site** (the coordinator's rule of 21 Dec 2026, 13:55 UTC; `deep_writer.polite`): batch routes only, never a
  single company's on-demand route (the site's build queue allows 30 an hour per address), so the companies the batch does not hold keep
  their blank and its reason (never prepared on demand, never filled from elsewhere, e.g. those the nightly prune dropped); one call at least
  15 s after the last, one try, each path once per run; at the first refusal (429 or 403) it reads nothing more and the docs left wait for
  next week's run (`dropped.refused`). The A3 sessions' script itself is unchanged.
- Job `deep-auto` (light, weight 150 MB, Saturday night 23:00 to 01:00 IST, `SATURDAY_NIGHT`; the offload dispatcher sends only in the NIGHT
  window): one GitHub call. Its rhythm (weekly) and SLA (8 days) put it under #1883's starved rule. The results are checked when they arrive
  (0.3 s and 75 MB a report).
- `offload-deep-writer.yml` (Actions, the fallback; 355 minutes, under the 6-hour limit) and the model pin in `deep_writer.MODEL` (Qwen3 4B,
  Q4_K_M, revision bc640142, SHA-256 7485fe6f…fdf5); on Kaggle's GPU `OFFLOAD_GPU_LAYERS=-1` puts every layer on the GPU (the Kaggle notebook
  of F6 runs `client deep-writer --runner kaggle`; the team sets it up once, as for F6).
- **The Kaggle route, set up once by the team** (22 Dec 2026: no notebook existed, so the first shadow run on Sat 26 Dec goes on Actions, about
  2 reports a run). `world/offload/runners/kaggle_notebook.py` runs the deep writer since this change: with `OFFLOAD_TASK=deep-writer` it checks
  out the backend's `finlit` and `scripts` (as the Actions workflow), installs the model runner, built for CUDA when a GPU is present, and puts
  every layer on the GPU (`OFFLOAD_GPU_LAYERS=-1`). Steps on kaggle.com: (1) a new notebook, one code cell with the file's text; (2) Settings >
  Accelerator: a GPU (T4 or P100); Settings > Internet: on; (3) Add-ons > Secrets: `OFFLOAD_SECRET` (the owner enters it; the same value as the
  server's `/opt/finlit/.env.aws` and the repository's Actions secret; never in chat or in the repository) and `OFFLOAD_TASK` = `deep-writer`;
  (4) Run all, at any time outside the Saturday 23:00 IST to 01:00 IST Actions run. The server makes the export when it is asked, from the docs
  not yet written at that moment (rewrites due, the queue, up to 3 shadow docs), so a Kaggle run writes those and Saturday's run takes the next
  ones; two runs at the same moment would be given the same docs. The notebook's output shows counts only. Parallel runs: the contract gives one export and one result per run id (a second post is a
  duplicate), so three runners side by side would write the same docs; sharding the export is a later change.
- Hooks for the upgrade layers (UPGRADE-PLAN.md, the coordinator 15:08 UTC): each aspect is its own slot or code block, so a new aspect
  (#871, #872) or a per-company KPI table (#887) arrives as a new section block, not a rewrite; charts, Key highlights and filing-page links
  (#890) attach to the code-filled blocks, and figures carry document and page wherever the fact file gives them (the KPI table already does).

## The upgrade layers in the pipeline's reports (UPGRADE-PLAN.md L3 with L1a and L4, 21 Dec 2026)
- **The Industry KPI registry (L1a, task #887).** When a fact file carries the registry's table (`kpis.table`, built by
  `scripts/deep_report_facts.py` through `kpireg/report.fact_block`, #1897), the balance-sheet section gets the registry's own tables
  (`kpireg/report.wide_table` and `trend_table`): every company of the group, one column a KPI for the newest quarter, then each KPI the
  companies must print by the regulator's format (else the first ones), at most five, over five quarters. Each figure links to its filing on
  the exchange with its document, page and date; each blank is a dash that says why, never 0.00. This replaces the older list capped at 40
  rows; a fact file without the table keeps the older list. Five-quarter tables are drawn only for KPIs with at least one filed figure; with
  nothing filed yet, the one table gives each blank's reason, there is no writer slot, and the KPI aspect is recorded as no data with that
  reason, never as covered. Checked on A13's refreshed fact files (#1961, 21 Dec 2026): Banks 10 of 2,050 cells filed and public sector banks
  10 of 600 (six tables each, ten KPI figures linked to their filing page), private sector banks, Insurance and Life Insurance none yet (one
  table each); all five build with 0 untraced figures, the KPI evidence found by the audit and the Quick view at 10 minutes.
- **One block per aspect.** The KPI aspect is its own block with its own writer slot (`bs.kpis`, aspect `kpis`), so a new industry's KPIs
  arrive as rows of the same block, never a rewrite.
- **KPI handles with their sources (L4, task #890).** Each filed KPI is a handle `k.<SYMBOL>.<kpi>`, written as the filing prints it, and every
  handle with a source is wrapped by `learn/sources.mark`: a link to the document's page (`url#page=N`), else its name and date as text; a
  source that would mislead (not https, a research site, no day) leaves the figure unmarked. The KPI's source is the registry's document
  (`handles.kpi_src`), or the fact file's own `src` once the fact builder attaches one to each figure (A13).
- **KPIs on each company's own basis (#1962, the coordinator, 21 Dec 2026).** A KPI the registry marks `comparableAcrossCompanies` false (NIM,
  PCR, credit cost: each company prints it on its own base) is a handle marked `alone`, its meaning says so, and the runner and the server
  hold a sentence that ranks or compares companies on it (highest, among, peers, ahead of, median ...), sets it against another company's
  figure of the same KPI, or names more than one company (`deep_writer.own_basis`). Reading it against the company's own past stays allowed.
  Until #1962 merges, the registry carries no flag and every KPI reads as comparable.
- **Standard 2 (task #871, UPGRADE-PLAN L2; 21 Dec 2026).** The pipeline writes to standard 2 (`sections.STANDARD`, the report's `standard`):
  of the eight aspects of the 20 Dec member run, Key highlights is covered by the opening box of facts, the per-company KPI table by the
  registry's table when a company has filed (else owed with the reason), named mid-size companies by the next-largest table in Company
  snapshots; product split, entry barriers, ESG measures, the regulatory transition and the rate-linked book (where they apply) are owed in
  the method with their reasons until the fact file carries their data. Measured on the 85 fact files: no new audit error; highlights
  covered in 85, named mid-size in 61 (24 have no company beyond the snapshots), the KPI table in 2 (the others' registry rows are not
  filed yet).
- **One handle per aspect (UPGRADE-PLAN L3, step c/f; 21 Dec 2026).** Every writer slot is the place for one aspect at most
  (`sections.one_per_aspect`): the numbered drivers and risks take one aspect each, and a slot that carried several keeps its id, fallback
  and first aspect while the rest become slots of their own (`<section>.<aspect>`), the least words shared out so each section keeps its floor, while each slot keeps the old slot's most, so a section can only grow (5,000
  words is a floor, never a cap).
  When the report is assembled, a slot that passed covers its aspect with its own text's evidence (its first sentence with a figure); a held
  or unwritten slot owes it, with the reason, named word for word in the method's list. A new aspect is therefore a new slot, never a
  rewrite. Measured on all 205 fact files in the tree: the aspect check's errors went from 3,107 (every writer aspect unaccounted) to 0,
  with nothing written and with every slot written (then 7,685 aspects covered and 2,628 owed with their reasons). (The 3,107 quoted in
  #2040 was this same count over all 205 files, not 85.)
- **Redirected sub-industries (A14 and the coordinator, 21 Dec 2026).** A single-child sub-industry whose page redirects to its industry
  (tree `canonical`) is never queued, and a report for one is held on the server (`queue.redirected`): it would sit unseen behind the
  redirect, so the pipeline writes the industry's report instead, from industry-level facts. Seven such subs left the queue (164 docs; 95 once every even rank went to the hand writers).
- **Dated sources (#872's audit check, #1945).** Each linked source in the method says the day its page was read, the fact file's own day
  ("page read 17 Dec 2026"). Checked with #1945's own `faults()` on all 85 fact files with writer-length prose: 0 faults.
- **The checks.** A KPI is its company's own figure: in a sentence about another company it is held. The attribution check also no longer
  counts a name inside a handle's id (`{{c.HDFCBANK.pe}}`) as the sentence naming that company; before, another bank's sentence could carry
  HDFC Bank's figure unheld (a test shows the old code missed it).

### Lenders other than banks (the coordinator's launch fix, 22 Dec 2026)

A3-odd-2 found 243 operating margins of 67-97% for lenders in 7 live reports (housing finance, finance, NBFC, financial institution, financial
services at sector and macro level, microfinance). Two causes. First, the reports were stored before #1845, so their figures were still on the old
basis, with interest added back; C2's #2179 restates those on read. Second, the fact builder marked only banks as lenders. Since this change
`scripts/deep_report_facts.py lender_by` also marks a company whose NSE basic industry is Non Banking Financial Company (NBFC), Housing Finance
Company, Financial Institution or Microfinance Institutions. Investment Company, Holding Company and Other Financial Services are mixed, so the
industry name alone never marks them. Each results item says why it is marked (`lender_by`), and its operating margin is taken over total income,
as the site does for a lender (snapshot `_opm`). The site's own test (summary `iqInputs.lender`) is used whenever the stored financials carry it
(`lender`, or `meta.lender`; C2's addition on #2179 serves it as `lenders: {SYMBOL: {lender}}` beside the batch financials, and
`fetch_financials_all` copies it onto each company). On 22 Dec 2026 no public batch route carried it: the batch financials have no flag, and the screener list drops
`is_bank` at the public level.

Measured on the stored financials of 21 Dec 2026, with #2179's restatement applied: in the 7 reports the lenders above 50% go from 45 to 7. Five of
those (four companies: Authum Investment is in two reports) are real figures after interest, each matching the company's own profit before tax (latest quarter: Aptus Value Housing 52%, Authum
Investment 74%, IFCI 58%, Tourism Finance 58%). The other two are micro-caps with quarterly revenue under ₹1 Cr. So the check after the rebuild is
that every lender's operating profit is after interest, not a blanket ceiling of 50%.

## What step a built (this pull request)
- `backend/finlit/learn/autowrite/handles.py`: the handle registry (every handle traced to the fact file; a test checks each), the prose check, the renderer with the live marks and the ranking-sentence rule.
- `backend/finlit/learn/autowrite/sections.py`: the 17 sections as code-filled blocks and prose slots, by level (macro sector, sector, industry,
  sub-industry; banks with interest earned and the margin over total income), the aspects the code covers with their evidence, the rest left to
  a slot or recorded as no data with the reason in the method's "Not covered here, and why"; `assemble()` turns a skeleton and the writer's
  prose into a report in the pack's shape, holding any slot that fails.
- `backend/scripts/deep_report_skeleton.py`: a fact file to the writer's brief and the facts-only report.
- `backend/tests/test_a3auto_862_templates.py`: on the 5 pilots, every code-written figure is in the fact file, every live mark reads exactly as
  written, one P/E basis, the split adds up, the overlap is left out, the peer table, the quarter's sums, the split and the margins are the fact
  file cell by cell, the code-covered aspects hold their evidence, and prose with its own digit, an unknown handle, advice or markup is held.

Measured on 20 Dec 2026, code-filled parts only (prose slots held): the 5 pilot fact files on main and the 65 fact files of the
session-written reports (55 on #1857's branch, 15 on #1835's, 65 different docs: 8 macro sectors, 11 sectors, 27 industries, 19
sub-industries) all pass the audit's number, live-mark, bases, site and aspect-evidence checks: 0 untraced figures, 10 to 12 tables and 84 to
569 live marks per report, 606 to 24,590 handles per report (the most where the pack text is longest).

## Rules this work keeps
- No outside AI: the writer is our own open model on a free machine; FinLit's server never loads it.
- Every figure traced to the fact file; describe, never advise; the disclaimer stays; official links only; never name or copy another site.
- The server stays light: only orchestration, the checks and the storage run there, measured, in the quiet hours.
- Never a doc another session is writing; never a repo commit by the pipeline; nothing published before the shadow numbers pass.
