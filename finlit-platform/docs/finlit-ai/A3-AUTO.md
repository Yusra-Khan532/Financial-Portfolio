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
session is writing: on 20 Dec (13:10 UTC) the A3 sessions hold odd ranks to 143 and even ranks to 56 (`queue.SESSION_RANKS`; even moved to 78 on 21 Dec, 06:00 UTC, when data-even took ranks 58 to 72 and the spares 74 to 78; then to 226, every even rank, at 07:30 UTC, split between data-even, A3-even-2 and A12b, so the pipeline writes no even rank unless the coordinator frees one), and any rank with an open pull request or a branch from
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
- **Measured before it ships:** `/api/jobs/status` (memoryGate, jobs, supervisor) is read across Sunday 21 Dec 2026: the jobs container's free
  memory hour by hour and which other jobs run on Sundays (the weekly ones, the backups). The job's weight and batch size are set from those
  numbers, recorded here and on task #862. Not measured yet (this PR adds no job).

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
- **Redirected sub-industries (A14 and the coordinator, 21 Dec 2026).** A single-child sub-industry whose page redirects to its industry
  (tree `canonical`) is never queued, and a report for one is held on the server (`queue.redirected`): it would sit unseen behind the
  redirect, so the pipeline writes the industry's report instead, from industry-level facts. Seven such subs left the queue (164 docs; 95 once every even rank went to the hand writers).
- **Dated sources (#872's audit check, #1945).** Each linked source in the method says the day its page was read, the fact file's own day
  ("page read 17 Dec 2026"). Checked with #1945's own `faults()` on all 85 fact files with writer-length prose: 0 faults.
- **The checks.** A KPI is its company's own figure: in a sentence about another company it is held. The attribution check also no longer
  counts a name inside a handle's id (`{{c.HDFCBANK.pe}}`) as the sentence naming that company; before, another bank's sentence could carry
  HDFC Bank's figure unheld (a test shows the old code missed it).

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
