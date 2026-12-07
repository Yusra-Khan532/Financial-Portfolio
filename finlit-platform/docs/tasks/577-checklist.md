# Task #577: Global Desk Part 23, the free-quota AI router

Task words, verbatim (the build brief for task #577, 7 Dec 2026):

> Build Global Desk Part 23 (workspace task #577) in the FinLit repository: the free-quota AI router.
>
> What to build:
> - `world/ai_router.py` (or `ai/router.py` if an `ai/` package fits better).
> - A provider table, editable in the Console, holding: provider, model id, daily and per-minute caps, reset clock, data class (public only, or
>   member data too), priority per task, and an on/off switch. Put it in migration **184** (180–183 are taken; never take another number).
> - Redis counters per provider per provider-day, with the reset clocks from the spec. A 20% morning reserve held until the morning brief has run.
> - A 429 or quota error moves the call to the next provider instead of retrying.
> - Validators: a JSON schema check; entities only from the candidate list (write your own small `only_candidates` if Part 2 is not on main yet,
>   and note that Part 2's version replaces it); numbers that must match given facts; the wording check `finlit.wording.problems`. A failure retries
>   once on the next provider, then falls to a facts-only result.
> - A daily canary job (declared in `jobs/registry.py`, with a JOBS.md row) that runs a small fixed set through each enabled provider and demotes
>   one whose score drops. With no keys set it records "no provider configured" and still completes.
> - The data rule: member text only goes to providers marked for member data.
> - A card cache keyed by story version.
> - A Console quota panel (admin): calls used and left per provider, the current order per task, canary scores, and the provider table editor
>   (audited).
> - No real API calls in tests; use fakes.
> - Key names go in env (for example `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`), never values. List them in the PR as owner steps.
>
> Proof: Exhaust a provider and the call continues on the next. Force every provider to fail and get the facts-only result. Member-data calls never
> reach a public-only provider. The reserve holds. The reset clocks are right around midnight Pacific and 05:30 IST.

Coordinator's change during the task: "use migration number 185, not 184. Another session's PR #1309 is taking 184 to fix a duplicate 175 on main."

Part 23's lines from the plan (`reports/Global desk zero budget alternatives.md`, "#### Part 23" and "How the router behaves (Part 23)") are rows 21
to 30. Tests: `backend/tests/test_world_ai_router.py` (named `test_...` below) and `frontend/src/components/admin/AiQuotasAdmin.test.tsx` (vitest).
Shots are in `docs/tasks/577-shots/` (a local build of this branch with API 8577, DB `finlit_test_577`, Redis db 13, sample model ids such as
"sample-card-model"; no provider was called).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "`world/ai_router.py` (or `ai/router.py` if an `ai/` package fits better)" | Done | `backend/finlit/ai/` package: `router.py`, plus `providers.py`, `quota.py`, `clients.py`, `validators.py`, `canary.py`, `api.py`. The router serves more than the desk (FinLit AI's engine is a row), so it sits beside `world/`, not in it |
| 2 | "A provider table, editable in the Console, holding: provider, model id, daily and per-minute caps, reset clock, data class (public only, or member data too), priority per task, and an on/off switch" | Done | `ai_providers` columns `provider`, `model_id`, `daily_cap`, `minute_cap`, `reset_clock`, `data_class`, `priorities` (jsonb, a place per task), `enabled`, plus `note`, canary and audit columns; editor in Console > AI quotas (`editor-*.png`); test_the_provider_table_starts_without_model_ids, test_the_console_quota_panel_and_editor |
| 3 | "Put it in migration 184" (changed by the coordinator to 185) | Done | `backend/finlit/migrations/185_ai_router.sql`; no other file uses 185 (main, Part 2 at 180, Part 24 at 181, PR #1309 at 184); `tests/test_etf.py::test_migration_numbering` (see Tests) |
| 4 | "Redis counters per provider per provider-day, with the reset clocks from the spec" | Done | `ai/quota.py`: `ai:q:{id}:{provider day}`, the day from the row's clock (midnight Pacific, midnight UTC = 05:30 IST, midnight IST, response headers counted per UTC day); test_counters_turn_over_with_each_providers_own_day |
| 5 | "A 20% morning reserve held until the morning brief has run" | Done | `quota.reserve_of` (20%, rounded up), `reserve_held`; only the `brief` task may use it; `router.brief_done()` marks the brief (Part 11 calls it); released at 09:00 IST if no brief ran (D26). test_the_morning_reserve_holds_until_the_brief_has_run, test_the_reserve_is_held_in_each_providers_day_until_the_brief; the panel shows "+ N held for the brief" (`calls-*.png`) |
| 6 | "A 429 or quota error moves the call to the next provider instead of retrying" | Done | `clients.classify` (429, 402, quota messages), `Quota.quota_hit` marks the day used (daily quota) or rests the minute; test_a_429_moves_the_call_on_and_is_never_retried_on_the_same_provider (one request to the first provider, then the next) |
| 7 | "Validators: a JSON schema check" | Done | `validators.schema_problems`; test_schema_entities_numbers_direction_and_wording_together |
| 8 | "entities only from the candidate list (write your own small `only_candidates` ... note that Part 2's version replaces it)" | Done | `validators.only_candidates` (takes a list or Part 2's object with `candidate_ids`); the note in its docstring, WORLD.md Part 23 and the PR; test_only_candidates_keeps_offered_ids_and_returns_the_rest |
| 9 | "numbers that must match given facts" | Done | `validators.number_problems` (each number in the text must be one of the facts at their precision; labels such as Q3, FY26, 10Y are not figures); test_numbers_must_match_the_given_facts |
| 10 | "the wording check `finlit.wording.problems`" | Done | `validators.check` runs it on every text field; an advice line fails (test_schema_entities_numbers_direction_and_wording_together) |
| 11 | "A failure retries once on the next provider, then falls to a facts-only result" | Done | `MAX_INVALID = 2` in `router.py`; test_a_failed_check_retries_once_on_the_next_provider_then_facts_only (a third provider is not asked) |
| 12 | "A daily canary job (declared in `jobs/registry.py`, with a JOBS.md row)" | Done | `Job("ai-canary", ("run-ai-canary", "--max-minutes", "4"), daily_at=(14, 10), max_runtime_min=8, sla 30 h)`, `LIMIT_POLICY` deadline entry, worker subcommand `run-ai-canary` with `record_run`, JOBS.md row; test_the_canary_job_is_declared (also reads JOBS.md) |
| 13 | "runs a small fixed set through each enabled provider and demotes one whose score drops" | Done | `ai/canary.py`: five fixed headlines, one call per ready provider; demoted below 60% or on a 40-point drop, back at 80% (D28); test_the_canary_scores_and_demotes, test_the_canary_demotes_a_provider_whose_score_drops; `canary-*.png` |
| 14 | "With no keys set it records 'no provider configured' and still completes" | Done | test_the_canary_with_no_key_records_no_provider_configured (status ok, one `ai_canary_runs` row with that note) |
| 15 | "The data rule: member text only goes to providers marked for member data" | Done | `providers.member_allowed`: the kind must allow it and the row must be `member`; the editor disables "Member data too" for the other kinds and the server refuses it; test_member_data_never_reaches_a_public_only_provider (the fake transport sees no request to a public-only host), vitest "edits a row: ... member data only where allowed" |
| 16 | "A card cache keyed by story version" | Done | `router.card()` with `ai_cards (story_id, version, task)`; test_the_card_cache_is_keyed_by_story_version (same version: no call; new version: one call) |
| 17 | "A Console quota panel (admin): calls used and left per provider, the current order per task, canary scores, and the provider table editor (audited)" | Done | Console > AI quotas (`components/admin/AiQuotasAdmin.tsx`): `summary-*`, `calls-*`, `order-*`, `canary-*`, `editor-*` shots; `PUT /api/admin/ai-router/providers/{id}` writes audit `ai_provider_edit` with before, after and reason; admin only (a visitor and a signed-in member are refused); the address of a provider cannot be sent (422); test_the_console_quota_panel_and_editor; 5 vitest tests |
| 18 | "No real API calls in tests; use fakes" | Done | `httpx.MockTransport` and a fake Redis/store in the test file; the shots ran with placeholder keys and no provider was called |
| 19 | "Key names go in env ... never values. List them in the PR as owner steps" | Done | Key names fixed per kind in `ai/providers.py` (D27); the panel lists names only ("Keys on the server (names only)"); the PR's owner steps list them |
| 20 | Proof: "Exhaust a provider and the call continues on the next" | Done | test_exhausting_a_provider_moves_the_call_to_the_next |
| 21 | Proof: "Force every provider to fail and get the facts-only result" | Done | test_every_provider_failing_gives_the_facts_only_result (label, note, the facts, every provider tried with its reason) |
| 22 | Proof: "Member-data calls never reach a public-only provider" | Done | Item 15 |
| 23 | Proof: "The reserve holds" | Done | Item 5 |
| 24 | Proof: "The reset clocks are right around midnight Pacific and 05:30 IST" | Done | test_reset_clocks_around_midnight_pacific_and_0530_ist: 13:29/13:30 IST in winter, 12:29/12:30 IST in summer (Pacific); 05:29/05:30 IST (UTC); midnight IST; across the US clock change of 8 Mar 2026 |
| 25 | Plan: "User sees: The 'AI-assisted · not reviewed' label as planned, or the facts-only card" | Done | `Result.label` = "AI-assisted · not reviewed"; facts-only: "Summary unavailable right now; the facts below are complete" (Part 10/11 render it) |
| 26 | Plan: "Data class per provider: public data only, or member data too" | Done | Item 15 |
| 27 | Plan: "validators (schema, candidate IDs, numbers from SQL, sign versus rule, linter)" | Done | Items 7-10; "sign versus rule": `Spec.expect` (the direction FinLit's rule gives) is checked in `validators.check` |
| 28 | Plan: "Frontend: ... calls used and left per provider, the current fallback, and canary scores" | Done | Item 17; "Order per task" marks the provider in use now and why each one before it is passed over |
| 29 | Plan: "Shifting free tiers ... every task keeps at least three providers" | Done | Seed: card 6, brief 6, classify 4, extract 3; `ask` (member text) has Groq and FinLit AI's engine only, as the data rule allows (Bedrock joins it when its client is built) |
| 30 | Plan: "Gemini's `quotaValue` field is read when present" | Done | test_quota_errors_are_told_apart_and_geminis_quota_value_is_read |

## Shots (`docs/tasks/577-shots/`, desktop 1280 and phone 390, light and dark; each at most 200 KB)

- `summary-*`: the head of Console > AI quotas: counts, the key names set on the server, "Run the canary now".
- `calls-*`: calls in each provider's own day: state, used, left (with the brief's reserve apart), this minute, the next reset in IST, canary score.
  Sample state: Gemini's card model has used its day (a 429 with "the provider's limit: 20") and is demoted by the canary (40%).
- `order-*`: the order per task, the provider in use now, and why the others are passed over.
- `canary-*`: canary runs, including the "no provider configured" day.
- `editor-*`: the Groq row open in the editor.

No sideways scroll in any view. Console errors: one 502 per view, from the Console's site-backend proxy route (that local service was not running);
none from the panel.

## Upgrades (beyond the brief)

- **Provider headers**: Groq, SambaNova and OpenRouter send `x-ratelimit-*` headers; the router reads them and stops at the provider's own count
  (shown as "provider says N left").
- **Per-minute rest**: a minute-limit 429 rests the provider until the next minute instead of marking the day used.
- **Readiness in plain words**: each row shows why it is not called (off, key not set with the key's name, no model id, client not built).
- **Demoted last, not removed**: a demoted provider still serves when every other provider is used up.
- **Missed brief**: the reserve is released at 09:00 IST (D26), so a missed brief never wastes the day's calls.
- **Deadline**: no new provider is asked after 90 s; the facts-only result follows.
- **FinLit AI's own engine** is a row (off by default): with no model id it uses the model chosen in Console > FinLit AI.

## Standing rules checked

- Wording: 320 strings of the panel and the `ai/` package pass `finlit.wording.problems`; no buy/sell words; nothing reads as advice.
- No model name in code, tests, commits or the PR; the seed has empty model ids.
- Secrets: none in the repo; key names only.
- Jobs: one new daily job with an SLA and a deadline below its limit; no job stopped or changed.
- Lint, `tsc -b`, `npm run build`: see the PR's test section.

## Open

- Part 2's `matcher.only_candidates` (PR #1307) replaces `validators.only_candidates` when it lands.
- Part 11 calls `ai.router.brief_done()` once the brief has run; until then the reserve is released at 09:00 IST each day.
- Part 12's gold set replaces the five canary headlines (D28).
- Amazon Bedrock is listed (off); its client is not built.
- The owner sets the keys and the model ids (PR owner steps).
