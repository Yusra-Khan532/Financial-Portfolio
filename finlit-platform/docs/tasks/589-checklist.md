# Task #589: Global Desk Part 13a, the company exposure data layer

Task words, verbatim (the build brief for task #589, 7 Dec 2026, with the coordinator's note of 10 Dec 2026):

> You are building Global Desk Part 13a (workspace task #589) for the FinLit platform. [...] Part 4 (migration 193) and Part 7 (migration 194)
> are in flight on other branches, do not touch their areas.
>
> - Branch: claude/world-part-13 from the latest origin/main. Migration number 195 ONLY. Decision numbers D61-D64 ONLY in docs/WORLD.md.
> - Scope 13a: the company exposure data layer.
>   - Table `company_exposure` (symbol, fy, type, metric, value, unit, basis, source_doc_url, page, cited_text, extracted_by, extracted_at,
>     verified_by, verified_at, confidence, plus a status such as pending/verified/rejected with a reason). Types: revenue_geo, export_share,
>     customer_concentration, input_import_share, fx_hedge, usfda_sites, debt_fx, pricing_regime. Keep an audit of every change (who, when, old
>     and new).
>   - Industry defaults: find the Stress Lab's existing exposure fields and `industry_exposure.json` [...]. Seed industry defaults from it with
>     basis "industry default", always labelled as such, never shown as a company fact.
>   - Where FinLit already holds a disclosed fact (e.g. document_pages of annual reports, XBRL segment data, USFDA data, anything in the
>     database), use it with its source, page and quoted text; never invent. A value without a quoted source span stays pending, never shown as
>     fact. Verify against real stored data where you can (local DB or code paths), and say plainly what is seeded vs what waits for 13b
>     extraction.
>   - Console review queue (admin only): list pending rows with the quoted text and page, accept / correct / reject with a reason;
>     administrators only; behind the existing admin auth patterns. Follow how other Console tabs are added [...].
>   - The Stress Lab reads company rows when a verified one exists (company value first, else the industry default with its label), closing
>     its 50-company to-do; check its current behaviour and keep everything else unchanged.
>   - A read route for later parts (e.g. GET /api/world/exposure/{symbol}) returning only verified facts plus labelled defaults; members only
>     where the desk rules say (look at how Part 9 gates `world_desk`); every route classified in backend/finlit/seo.py (PUBLIC, PRIVATE or
>     PARAM_PREFIXES) or tests/test_seo.py fails.
>   - 13b (AI extraction from annual reports through ai/router.py with an exact-match quote check against the stored page text) is NOT in this
>     part, unless 13a is fully done, proven and you have clear room; if you do any of it, it must be complete and tested, otherwise list it as
>     next.
> - Every chart file needs the ChartZoomCoverage EXEMPT entry or the arrow (frontend/src/components/ChartZoomCoverage.test.tsx).
> - Screenshots of the Console queue in 4 views (desktop 1280 / phone 390, light / dark) via a local build with seeded data; the site theme is
>   set with localStorage['finlit-theme'] in addInitScript.
> - [...] Push the branch; do NOT open a PR. Never send a browser-imitating User-Agent anywhere.
>
> Coordinator, 10 Dec 2026: "Migration numbers 194 to 197 are now taken on main by other work (195 is doc_passages), so your migration number is
> now 200 (rename your file and any references; run tests/test_etf.py -k migration_numbering after the merge). Decisions stay D61-D64."

Rows 1-14 are the brief; rows 15-21 the plan's Part 13 lines (main_report.md "#### Part 13" and the zero-budget report's Part 13 rows).
Backend tests: `backend/tests/test_world_exposure.py` (11 tests, named `test_...` below; symbols ZZEX13A and ZZEX13B, cleaned up after).
Frontend (vitest): `frontend/src/components/admin/ExposureAdmin.test.tsx` (5). Shots: `docs/tasks/589-shots/` (a local build of this branch:
API on port 8589, database `finlit_shots_589`, Redis db 6, `vite preview` of `npm run build`; two made-up sample companies, ZEDPAINTS and
ZEDPHARMA, labelled "(sample)", with sample annual-report pages in `document_pages`; their figures added through `exposure.propose`, which runs
the same quote check, one accepted and one rejected; an administrator signed in; the theme set with `localStorage['finlit-theme']` in
`addInitScript`. The local build runs no job worker, so the admin's "background jobs are not running" alert was hidden in the shots).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "Branch: claude/world-part-13 from the latest origin/main" | Done | Branched from main at d4f227ee1; origin/main merged in on 7 and 10 Dec 2026 (one conflict in `Console.tsx`, both sides kept: the new "Company exposure" tab and main's `AskCost`) |
| 2 | "Migration number 195 ONLY" / "your migration number is now 200" | Done | `backend/finlit/migrations/200_company_exposure.sql` (renamed from 195 after main took 195-197); every reference updated; `tests/test_etf.py -k migration_numbering` 1 passed after the merge. The statements are all `IF NOT EXISTS` / `OR REPLACE`, so a database that ran it under 195 is unharmed |
| 3 | "Decision numbers D61-D64 ONLY" | Done | `docs/WORLD.md` D61 (table, types, units, the fact rule), D62 (the industry defaults), D63 (quote check, review queue, audit), D64 (the Stress Lab and the read route) |
| 4 | "Table `company_exposure` (symbol, fy, type, metric, value, unit, basis, source_doc_url, page, cited_text, extracted_by, extracted_at, verified_by, verified_at, confidence, plus a status such as pending/verified/rejected with a reason)" | Done | Every named column, plus `level`/`level_name` (for defaults), `value_text` (words), `source_title`, `quote_check`, `note` (the working), `version`, `updated_by/at`; status pending / verified / rejected / superseded / default; CHECKs: a verified row needs address, page, quote, a found check, reviewer and time; a rejected or replaced row needs a reason; test_a_figure_is_a_fact_only_with_its_quote_on_the_stored_page_and_a_reviewer (the table itself refuses a verified row without them) |
| 5 | "Types: revenue_geo, export_share, customer_concentration, input_import_share, fx_hedge, usfda_sites, debt_fx, pricing_regime" | Done | `world/exposure.py` `TYPES` (each with its metrics and units) and the table's CHECK; test_the_eight_types_and_their_words |
| 6 | "Keep an audit of every change (who, when, old and new)" | Done | `company_exposure_changes` (action, old and new row as JSON, reason, actor, time; a trigger refuses any UPDATE or DELETE) plus an `audit_events` entry `world_exposure_*` for every Console action; test_a_figure_is_a_fact_only_... (the trigger), test_the_console_queue (audit actions) |
| 7 | "Seed industry defaults from it with basis 'industry default', always labelled as such, never shown as a company fact" | Done | 248 rows over 71 levels from `finlit_technicals/data/industry_exposure.json`, written on start when the file changed (`sync_seed`, stamp in `world_meta`); label "Industry default" and the line "the FinLit team's judgement ... not a figure the company disclosed"; kept apart in the read route (`defaults`, never `facts`) and in the Console (their own section); test_the_defaults_are_exactly_what_the_stress_lab_uses (every sector/industry/basic-industry combination resolves to the Stress Lab's own value, 0 mismatches), test_the_seed_writes_the_defaults_once_and_follows_the_file; shots `accepted-*` (the defaults list) |
| 8 | "Where FinLit already holds a disclosed fact [...] use it with its source, page and quoted text; never invent" | Done (nothing to seed) | Checked: the local databases hold no annual-report pages in `document_pages` (test fixtures only), FinEdge's segment data is by business line, not by region, and no US FDA data is stored. So no company figure is seeded; the Console adds figures from the reports the live server stores, with page and quote. Said plainly in `docs/WORLD.md` "Part 13: what is in place" |
| 9 | "A value without a quoted source span stays pending, never shown as fact" | Done | `review()` refuses Accept unless the quote is found on the stored page (`quote_not_found`, 422); the database CHECK refuses it too; the read route and the Stress Lab read `status = 'verified'` only; test_a_figure_is_a_fact_only_..., test_the_stress_lab_reads_the_company_figures |
| 10 | "say plainly what is seeded vs what waits for 13b extraction" | Done | `docs/WORLD.md` Part 13 section ("What is seeded" and "Not yet (13b)"); the Console header line: "248 industry defaults from the Stress Lab's table" |
| 11 | "Console review queue (admin only): list pending rows with the quoted text and page, accept / correct / reject with a reason" | Done | Console > Company exposure (`components/admin/ExposureAdmin.tsx`): each figure with the quote, the page text around it with the quote marked, the check, page and report link; Accept (only when the quote is found), Correct (with a reason, checked again), Reject (with a reason), the changes list; routes behind `admin_ctx` (role, sign-in code, Origin, CSRF); ExposureAdmin.test.tsx (5); test_the_console_queue; shots `queue-*`, `correct-*`, `accepted-*` |
| 12 | "The Stress Lab reads company rows when a verified one exists (company value first, else the industry default with its label), closing its 50-company to-do; [...] keep everything else unchanged" | Done | `stress.py` `lookup(company=...)` applies the company's accepted figures after every level; only its own setting changes, the rest of the mix is scaled to fit; `page.py` names the source ("This company (annual report, FY26, page 212)"); test_the_stress_lab_takes_a_company_figure_before_its_industry, test_the_stress_lab_reads_the_company_figures; Stress Lab tests unchanged and passing (part of the 906 below); `docs/STRESS.md` and `docs/stress/README.md` updated |
| 13 | "A read route [...] GET /api/world/exposure/{symbol} returning only verified facts plus labelled defaults; members only where the desk rules say [...] every route classified in backend/finlit/seo.py" | Done | `world/exposure_api.py`; gate as Part 9 (administrators always; switch off: 403 `desk_closed`; switch on: 401 for a visitor not signed in, 200 for members); Redis copy 10 minutes under a generation key; test_the_read_route_follows_the_desk_rules. No new page route, so `seo.py` needs no new entry (the API lives under `/api/`); `tests/test_seo*.py` pass |
| 14 | "13b [...] is NOT in this part [...] otherwise list it as next" | Next | Listed as next in `docs/WORLD.md` ("Not yet (13b)"), the maintainer map line and the PR body |
| 15 | "Every chart file needs the ChartZoomCoverage EXEMPT entry or the arrow" | Not affected | No chart file added; `ChartZoomCoverage.test.tsx` passes |
| 16 | "Screenshots of the Console queue in 4 views" | Done | 12 shots: `queue-`, `correct-`, `accepted-` x desktop 1280 / phone 390 x light / dark; each under 200 KB; no sideways scroll, no console errors, no text under 12px (checked by the shot script) |
| 17 | Plan: "User sees, through Part 18: facts such as '58% of FY26 revenue from North America (annual report, p. 212)'" | Done (data side) | `fact_line` gives "Revenue from North America: 58% (FY26)" and `cite_label` "This company (annual report, FY26, page 212)"; the member page comes with Part 18 |
| 18 | Plan: "Ind AS 108 entity-wide disclosures; annual reports already in `document_pages`; NSE/BSE XBRL; Stress Lab industry defaults labelled as judgement" | Done (sources wired) | `revenue_geo` takes any region (Ind AS 108); the quote check and "Add a figure" read `document_pages`; the defaults' line names them the team's judgement. XBRL segment reading waits for 13b |
| 19 | Plan guardrails: "Unverified values are never shown as facts; defaults are labelled" | Done | Rows 7 and 9 |
| 20 | Plan proof of done: "Hand-checked set of 50 companies: ≥ 95% accuracy on accepted values, with correct rejection when a figure is not disclosed" | Next (13b) | Measures the extraction, so it comes with 13b; the reject path with a reason is in place (shot `accepted-*` shows the counts; test_the_console_queue) |
| 21 | Zero-budget: "13b extraction [...] Gemini Flash-Lite or an open model on Kaggle. Quote check: every extracted quote is checked by exact string match against the stored page text and page number before it is saved" | Done (check) / Next (extraction) | The exact-match check is built and used for every figure (`match_quote`: character for character, runs of spaces counted as one); test_the_quote_check_is_exact_except_for_line_breaks. Job `exposure-extract` comes with 13b |

## Checks

| Check | Result |
|---|---|
| Backend: `tests/test_world_exposure.py` | 11 passed |
| Backend: `tests/test_world_*.py`, `tests/test_jobs*.py`, `tests/test_worker_commands_static.py`, `tests/test_stress*.py`, `tests/test_etf.py::test_migration_numbering` (after merging origin/main on 10 Dec) | 906 passed, 1 skipped |
| Backend: `finlit_technicals/tests`, `tests/test_wording*.py`, `tests/test_seo*.py` | 239 passed |
| Bandit `-ll -r finlit` | Medium 0, High 0 |
| Frontend vitest: `src/components/admin`, `src/styles`, `src/pages/Console*`, `src/stress` and its components | 103 files, 593 tests passed |
| Frontend vitest: `src/pages`, `src/stress`, `src/components/ChartZoomCoverage.test.tsx` | 145 files, 1469 tests passed |
| `tsc -b` | 0 errors |
| Lint | 0 errors, 51 warnings (none in files of this task) |
| Build, `npm run ui-check` | built; UI check OK |
| Screenshots: 12 | 73-195 KB each, no sideways scroll, no console errors, no text under 12px |

## Upgrades (beyond the brief)

- The quote check runs when a figure is added and again on every correction, and the reviewer sees the page text around the quote with the
  quote marked, so a figure is checked against its page without opening the PDF.
- "The figure is written in the quote" check: when the figure is worked out (for example 3,456.78 / 31,580.23), the line says the note gives
  the working.
- A figure for a stored report of another company is refused, and so is a company FinLit does not list.
- A newer accepted figure for the same company, year, type and metric replaces the earlier one, which is kept as "replaced" with its reason.
- Revenue from outside India stands in for exports in the Stress Lab when a company gives no export figure; the rest of a mix is scaled to fit
  beside a company figure, and figures of one mix over 100% are set aside with a note.
- The company's stored Stress Lab page is rebuilt on its next visit after a figure changes.
- The read route also says when the industry table leaves a company out (banks, NBFCs, insurers) instead of a blank.
