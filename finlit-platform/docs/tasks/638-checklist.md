# Task #638: Global Desk Part 13b, cited extraction

Task words, verbatim (the build brief for task #638, 10 Dec 2026), each line a row below:

> You are building Global Desk Part 13b (workspace task #638) of the FinLit platform. [...] The zero-budget plan wins: extraction through Gemini
> Flash-Lite's spare free calls via Part 23's router, or an open model on Kaggle through Part 24's offload path. Never a paid API.
>
> Your numbers (use only these): migration 205, if you need one. [...] decisions D81 to D84 in docs/WORLD.md.
> Branch: claude/world-part-13b, from the latest origin/main. Push it, but do not open a PR.
>
> 1. A job `exposure-extract`. Declare it in jobs/registry.py with an SLA, memory weight, time limit and LIMIT_POLICY note, plus a JOBS.md row.
>    It never stops. Its rhythm: weekday night windows [...]; a steady pass over the largest companies by market value (the top 500 first);
>    each newly stored annual report within a month.
> 2. Page pre-selection, with no model. In each report, pick the few pages most likely to carry these disclosures: segment and geographic
>    revenue (Ind AS 108 entity-wide disclosures); exports; imported raw materials (the CARO and Schedule III imported-value disclosures);
>    foreign-currency exposure and hedging (the Ind AS 107 notes); customer concentration; US FDA sites; foreign-currency borrowings; pricing.
>    Use keyword and table cues. Store which pages were chosen and why.
> 3. Extraction through Part 23's router (backend/finlit/ai/router.py). [...] Add a task type for exposure extraction. The model must return,
>    for each figure: type, metric, value, unit, financial year; the page; the exact quoted span from the page text it was given. Validate the
>    structure strictly. Run Part 13a's quote check on every span: a value whose quote is not found on that page is rejected and logged with the
>    reason. A value whose figure is not written in the quote is held with a note. Only values that pass the quote check go into
>    `company_exposure`, as waiting rows (extracted_by = the router's provider label, plus the confidence) for the Console review queue. Nothing
>    is ever a company fact until an administrator accepts it (13a's rule). Optional: if the router has no free quota left, the job can send a
>    batch through Part 24's offload path [...] when such a runner exists. Otherwise it waits for the next window and says so in its status. It
>    is never a failed run just because the quota is used up.
> 4. Idempotence: never extract the same report pages twice for the same prompt and rule version; record runs, pages, model or provider,
>    tokens and outcomes. [...]
> 5. A hand-checked evaluation set. [...] 50 companies with at least 95% accuracy on accepted values, and correct rejection when a figure is not
>    disclosed. Build the harness, and as many hand-labelled cases as you can from real report page text. [...] Store the page text and the
>    expected facts as fixtures. Test the pipeline end to end with a stubbed model: one that returns good, wrong-page, invented-quote and
>    missing-figure answers. Say plainly how many real companies are hand-checked and what is open.
> 6. Console: each waiting extracted figure shows its provider and the quote highlighted on its page [...]; an "Extraction" status block shows
>    the last run, the reports read, the figures proposed, rejected and accepted, and the quota used. Screenshots of any Console view you change:
>    desktop 1280 and phone 390, light and dark (sign in locally as an admin).
> Keys: list the key names the router needs, with where to set them, as owner steps; never put values anywhere. [...]
> Merge origin/main again just before your final push [...]. When done, write the PR body [...] and the checklist to docs/tasks/638-checklist.md.

Backend tests: `backend/tests/test_world_exposure_extract.py` (16 tests; symbols ZZXE638A and ZZXE638B, cleaned up after; every clock passed in).
Frontend: `frontend/src/components/admin/ExposureAdmin.test.tsx` (7, 2 new). Shots: `docs/tasks/638-shots/` (a local build of this branch: API
on port 8638, database `finlit_shots_638`, Redis db 7, Vite on 5238; three companies of the evaluation set with their real report pages in
`document_pages`; then the real `exposure_extract.run` with the router's HTTP replaced by a stub in Gemini's answer shape, since no key is set
locally: two reports answered, the third answered with a 429, so the run waits; an administrator signed in; the theme set with
`localStorage['finlit-theme']` in `addInitScript`; the "background jobs are not running" alert hidden, as no job worker runs locally).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "extraction through Gemini Flash-Lite's spare free calls via Part 23's router [...] Never a paid API" | Done | One router call per report, task `extract`, whose seeded order is Gemini's light model, Workers AI, Groq (all free tiers, migration 185); `ExtractRouter` passes over a provider with a quarter of its day or less left, so only spare calls are taken (D83); test_the_spare_floor |
| 2 | "migration 205" | Done | `backend/finlit/migrations/205_exposure_extract.sql`; 205 still free on origin/main at the final merge; `tests/test_etf.py -k migration_numbering` passed |
| 3 | "decisions D81 to D84" | Done | `docs/WORLD.md` D81 (job and rhythm), D82 (selection and units), D83 (router call, quote rules, idempotence), D84 (evaluation set) |
| 4 | "Branch: claude/world-part-13b [...] Push it, but do not open a PR" | Done | Branch pushed; no PR opened; PR body in the scratchpad |
| 5 | "A job `exposure-extract` [...] SLA, memory weight, time limit and LIMIT_POLICY note, plus a JOBS.md row. It never stops" | Done | `jobs/registry.py`: light, priority 27, limit 15 min, 150 MB, SLA 96 h, `honours_pause=False`, `deploy_hold_exempt=True`, LIMIT_POLICY "deadline: ..."; `worker.py` command `exposure-extract`; JOBS.md row; a quota wait returns status ok (row 13); test_the_job_is_declared_and_never_stops, `tests/test_jobs*.py`, `test_worker_commands_static.py` |
| 6 | "weekday night windows" | Done | `time_rule=WEEKDAY_NIGHTS` (Monday to Friday, 23:00 to 03:30 IST), every 30 minutes, as impact-stats |
| 7 | "a steady pass over the largest companies by market value (the top 500 first)" | Done | The queue orders the rest by `listing_quotes.market_cap` descending; `document_pages` holds the annual reports of the 500 largest companies (doc-history), so these come first |
| 8 | "each newly stored annual report within a month" | Done | A report stored in the last 30 days goes first, newest first (`QUEUE_SQL` `is_new`); the status shows how many new ones wait, the oldest, and any stored more than 30 days ago not read; test_end_to_end_into_the_review_queue (the new report is queued first) |
| 9 | "Page pre-selection, with no model [...] segment and geographic revenue (Ind AS 108) [...] exports [...] imported raw materials (CARO and Schedule III) [...] Ind AS 107 [...] customer concentration [...] US FDA sites [...] foreign-currency borrowings [...] pricing. Use keyword and table cues" | Done | `select_pages`: key, strong and weak cue phrases for each of the eight types, a table cue (12+ numbers, a year heading, a unit), a contents-page discount, round-robin by type, at most 12 pages / 60,000 characters (D82). On the 16 real reports: 25 of the 27 pages the hand-checked figures are on are chosen; test_the_selection_finds_the_pages_the_figures_are_on |
| 10 | "Store which pages were chosen and why" | Done | `exposure_extract_reports.pages` and `.selection` (each page's score, types, cues, table); shown in the Console as "Page N: Chosen for exports, revenue by region: "contribution of export as a percentage", ...; a table of figures"; shots `extracted-*` |
| 11 | "Add a task type for exposure extraction" | Done | The router already had it: `extract` ("Annual-report exposure extraction (Part 13b)") in `ai/providers.py` TASKS with seeded priorities (migration 185); used as is |
| 12 | "The model must return, for each figure: type, metric, value, unit, financial year; the page; the exact quoted span [...] Validate the structure strictly" | Done | `SCHEMA` / `FACT_SCHEMA` (no extra keys; type and unit from the catalogue; quote 8-600 characters; confidence 0-1), checked by the router before an answer is accepted; test_the_prompt_and_the_strict_shape |
| 13 | "a value whose quote is not found on that page is rejected and logged with the reason" | Done | `judge`: a page not sent, a quote not on the page it names (with where it is, if anywhere), a year other than the report's or the one before, or a figure failing 13a's checks: outcome `rejected` with the reason in `exposure_extract_items`; the Console lists the reasons; test_the_quote_check_on_each_kind_of_answer |
| 14 | "A value whose figure is not written in the quote is held with a note" | Done | Outcome `held`: stored waiting with the note "Held: the figure 45% is not written in the quote. Check the working on the page before accepting, or correct it."; the Console marks it held; shots `held-*` |
| 15 | "Only values that pass the quote check go into `company_exposure`, as waiting rows (extracted_by = the router's provider label, plus the confidence)" | Done | Through 13a's `propose` (which checks the quote again on the stored page): extracted_by "AI extraction: " + the provider's label, confidence stored; test_end_to_end_into_the_review_queue |
| 16 | "Nothing is ever a company fact until an administrator accepts it" | Done | Rows are `pending`; only 13a's accept makes a fact; test_the_console_extraction_block accepts one and the block counts it |
| 17 | "Optional: [...] Part 24's offload path [...] when such a runner exists. Otherwise it waits for the next window and says so in its status. It is never a failed run just because the quota is used up" | Done (wait); offload open | No offload runner for extraction exists in Part 24 (`world/offload/tasks.py`), so the run stops, its row is `waiting` with the reason per provider and "No offload runner for extraction exists yet", the job's status is ok; test_a_used_quota_waits_for_the_next_window (a 429, a rest, no key, a minute cap) |
| 18 | "never extract the same report pages twice for the same prompt and rule version" | Done | Unique (link, SHA-256 of the chosen pages, prompt version, rule version); a report stored again with the same text is not sent again, new text is read again; test_end_to_end_into_the_review_queue (second and third runs make no call; changed text one call) |
| 19 | "record runs, pages, model or provider, tokens and outcomes" | Done | `exposure_extract_runs`, `exposure_extract_reports` (pages, provider and label, calls, tokens in and out, estimated or not, outcomes, what the answer says is not disclosed, every provider tried), `exposure_extract_items`; tokens from each provider's own count (`ai/clients.py` `usage_of`) |
| 20 | "50 companies with at least 95% accuracy on accepted values, and correct rejection when a figure is not disclosed" | Partly: harness and 16 real reports; the live score is open | `tests/fixtures/world/exposure_eval/`: 16 real FY25 annual reports (NSE archive), 44 hand-checked figures in 14 companies, 2 companies with none, 16 types marked not disclosed. The live accuracy needs a provider key on the server (owner step) and 34 more companies; see "Open" |
| 21 | "Build the harness, and as many hand-labelled cases as you can from real report page text [...] Store the page text and the expected facts as fixtures" | Done | `exposure_extract.evaluate` (no database: selection, prompt, judge, score: accuracy kept / proposed, recall, correct rejection); each fixture holds the pages needed and the expected figures with page and exact quote; test_every_hand_checked_quote_is_on_its_page |
| 22 | "Test the pipeline end to end with a stubbed model: one that returns good, wrong-page, invented-quote and missing-figure answers" | Done | test_end_to_end_into_the_review_queue (through the router with a stubbed Gemini: 2 proposed, 1 held, 4 rejected, 1 duplicate for one report), test_the_harness_with_a_stubbed_model (a perfect model: 41 of 44 kept at 100%, every undisclosed type rejected; a careless one; one inventing a figure for a company that discloses none) |
| 23 | "Say plainly how many real companies are hand-checked and what is open" | Done | 16 real companies (14 with figures, 2 with none), 44 figures; open items below and in WORLD.md |
| 24 | "each waiting extracted figure shows its provider and the quote highlighted on its page" | Done | "Added ... by AI extraction: <provider>", "Extraction run N", held or not, why the page was chosen, and 13a's page text with the quote marked; ExposureAdmin.test.tsx; shots `extracted-*`, `held-*` |
| 25 | "an "Extraction" status block shows the last run, the reports read, the figures proposed, rejected and accepted, and the quota used" | Done | "Extraction from annual reports": the last run (time, reports read and sent, proposed, held, rejected, calls, tokens, the wait's reason), totals (reports read, proposed, held, rejected by the quote check, accepted, waiting), reports to read, each provider's calls used and left today, the spare floor, extraction calls today, its reset and key names; shots `extraction-*` |
| 26 | "Screenshots of any Console view you change: desktop 1280 and phone 390, light and dark (sign in locally as an admin)" | Done | 12 shots in `docs/tasks/638-shots/` (67-109 KB each); no sideways scroll, no console errors, no text under 12px (checked by the shot script) |
| 27 | "Keys: list the key names the router needs, with where to set them, as owner steps; never put values anywhere" | Done | `WORLD_GEMINI_API_KEY`; `CLOUDFLARE_AI_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`; `GROQ_API_KEY`; in `/opt/finlit/.env.aws` on the server; each model id in Console > AI quotas. Names added (empty) to `deploy/aws/.env.aws.example`; the block shows each key as set or not set; test_the_keys_the_extraction_needs_are_named_never_given |
| 28 | "Merge origin/main again just before your final push [...] keep both sides" | Done | origin/main 0ef262d95 merged with no conflict; it added only migration 198, so 205 stays free; all checks above re-run after the merge |

## Checks

| Check | Result |
|---|---|
| Backend: `tests/test_world_exposure_extract.py` | 16 passed |
| Backend: `tests/test_world_*.py`, `tests/test_jobs*.py`, `tests/test_worker_commands_static.py` | 888 passed, 1 skipped (after merging origin/main at 0ef262d95) |
| Backend: `tests/test_etf.py -k migration_numbering` | passed |
| Bandit `-ll -r finlit` | Medium 0, High 0 |
| Frontend vitest: `src/components/admin`, `src/styles` | 102 files, 578 tests passed |
| `tsc -b` | 0 errors |
| Lint (`src/components/admin`) | 0 errors, 0 warnings |
| Build, `npm run ui-check` | built; UI check OK |
| Screenshots: 12 | 67-109 KB each, no sideways scroll, no console errors, no text under 12px |

## Upgrades (beyond the brief)

- Spare calls only: the extraction never takes the last quarter of a provider's day, so classification and story cards keep theirs.
- Figures are kept in the unit the page prints: ₹ million and ₹ lakh were added (many reports print "in Million" or "in Lakhs"), never
  converted; and a new metric, revenue from the largest customer (Ind AS 108 para 34), which reports give as an amount, not a share.
- A wrong-page answer says where the quote really is ("it is on page 127"), so the reviewer sees the model's slip.
- The prompt asks for the comparative year as well (a figure for the year before is kept), and for which statements a figure is from
  (consolidated or standalone), which goes into the note.
- A page cannot close its own `<page>` tag in the prompt (text inside a filing is never read as instructions).
- A per-minute cap waits one minute once, then the run waits for the next window; a failed answer is asked again after a day, three times.
- Token counts are read from each provider's own answer (Gemini, OpenAI-style and Anthropic shapes) and returned by the router for every task.
- `--symbol` on the worker command reads one company's reports, for a live check.

## Open

- The live accuracy (the plan's 50 companies and the 95% bar): needs a provider key and model id on the server (owner steps), then the harness
  with the router; the set has 16 real reports today.
- 18 of the 44 hand-checked figures are after page 120 (mostly the Ind AS 108 notes in the financial statements); doc-history keeps the first
  120 pages of a report, so those figures cannot be read until more pages are stored (a change to doc-history's storage, not to this job).
- The selection misses 2 of 27 fact pages (a directors' report line in ₹ lakh; an MD&A sentence).
- No offload runner for extraction exists in Part 24; a used quota waits for the next weekday night.
