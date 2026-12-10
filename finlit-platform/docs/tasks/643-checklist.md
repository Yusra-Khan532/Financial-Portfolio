# Task #643: Global Desk Part 15, impact engine v2 (classification, linking, gated reasoning)

Part 15 of docs/WORLD.md (the zero-budget plan: FinLit's rules and the AI router replace paid vendors). Decisions D97-D104 (D89-D96 left
free). Migration 216 (the coordinator first assigned 213; moved to 216 because task #621 holds 213). Branch `claude/world-part-15`, built on Part 12's branch and merged with `main`
once Part 12 (task #637) was on it. Tests: `backend/tests/test_world_impact_v2.py` (23, new), every `tests/test_world*.py` (558 passed, 1
skipped), jobs, SEO, Ask and the migration numbering (531 passed), `frontend/src/components/world/impactCard643.test.tsx` (9, new; the whole
frontend suite 8,289 passed in 947 files). Shots in `643-shots/` (28 files, 21 to 188 KB each).

## The brief, point by point

| # | Requirement (words of the brief) | Status | Evidence |
|---|---|---|---|
| 1 | "light job `world-classify` every 30 min on new/changed stories" | Done | `jobs/registry.py` (light, priority 26, interval 30, limit 8 min, 180 MB, SLA 2 h, `--max-minutes 4`), LIMIT_POLICY, `docs/JOBS.md` row, worker command, freshness lane `world_events`; `classify.run` reads stories whose version or engine changed (`_PENDING`); `test_the_job_is_declared_bounded_and_light`, `test_the_job_types_gates_and_writes_cards` (second run reads nothing) |
| 2 | "rules first, then batched router task `classify` (strict JSON validator)" | Done | `classify_data.RULES` and `rules_type` (D97); `classify_items` batches 25 a call; `CLASSIFY_SCHEMA` checked by the router's validator; a type outside the taxonomy refused (`test_a_type_outside_the_taxonomy_fails_the_schema...`) |
| 3 | "fields event type (Part 2 taxonomy), actors, geography, factor, magnitude, scheduled, novelty, India relevance" | Done | `story_events` (migration 216): event_type, family, actors, places, subjects, factors, magnitude (headline figure + factor move in standard deviations), scheduled, novelty, india, relevance (D99); `test_relevance_and_split`, `test_sigma_move`, job test |
| 4 | "entity linking limited to Part 2 matcher candidates, non-candidate ids dropped" | Done | the prompt lists only the matcher's ids; `read_answer` keeps candidates only, counts the rest (`dropped`); gold set: 4 planted ids dropped; job test: `co:NOTOFFERED` never stored |
| 5 | "Importance gate: relevance ≥ threshold AND (factor move ≥1–2σ ... OR priority type OR names listed company); thresholds as decisions" | Done | `gate()`: relevance 0.6, move 1.5σ, top tier 2σ or importance 55 (D99), recorded per row; `test_the_gate_uses_the_recorded_thresholds` |
| 6 | "Reasoning only for gated stories over Part 9 rules, Part 14 stats, Part 13 exposure through router (task `impact_card`)" | Done | `impact_v2.gather` (rules, co-movement, analogs, event studies, verified facts), `make_card` through task `impact_card` (providers.TASKS; priorities fall back to `card`; migration 216 seeds it) (D100) |
| 7 | "only claims citing evidence ids survive; numbers from SQL only; sign checked against rule → fallback 'insufficient evidence' then Part 10 v1 card" | Done | `check_answer`, `decide`, `build` (figures only from evidence lines); `test_two_hundred_cards_zero_uncited_claims`, `test_every_figure_on_a_card_comes_from_finlit`, `test_every_planted_fault_is_caught` (14 wrong-sign cases all insufficient); insufficient notice above v1 (frontend test, shot `insufficient-*`) |
| 8 | "Part 0 advice-word linter on every output" | Done | `lint()` runs `wording.problems` on every string of the card plus causal and figure checks on AI text; `test_two_hundred_cards_zero_linter_escapes`; DB check: a shown card must have `lint_ok` |
| 9 | "`impact_cards` audit table (engine version, provider, prompt hash, evidence ids, output, lint result, status, reviewer)" | Done | migration 216 with trigger `impact_cards_guard`; `test_impact_cards_is_an_audit_table` |
| 10 | "Console review queue for top-tier: approve → 'AI-assisted · reviewed'; reject with reason" | Done | `impact_v2_api.py`, Console > Impact cards (`ImpactReviewAdmin.tsx`); `test_the_route_plans_and_the_review_queue` (422 without a reason, 409 on a second review, audit rows), vitest (approve, reject disabled until a reason); shots `console-queue-*` |
| 11 | "Daily spend/call cap + kill switch on Redis" | Done | `Spend` (40 classify, 60 card calls a day; 2 and 6 a run; env `WORLD_V2_CLASSIFY_CAP`, `WORLD_V2_CARD_CAP`), kill key `world:v2:kill`, Redis down = no call; `test_the_spend_guard`, the job test with the kill switch on, the route test; shots `console-controls-*` |
| 12 | "Card v2 in reading pane & story pages: event type & magnitude, channel per sector, 'companies with disclosed exposure' with cited facts + filing link, confidence tier & criteria, evidence list, label" | Done | `ImpactCardV2.tsx` above v1 through `ImpactCard` (both pages); vitest "shows a Gold reader the whole card"; shots `pane-*`, `story-*` |
| 13 | "no v2 → v1 exactly as now" | Done | `ImpactView` returns the unchanged v1 when `v2` is null or absent; vitest "with no v2 part..."; route test (`v2` null, v1 fields as before); `impactCard592.test.tsx` unchanged and passing; shot `v1-only-*` |
| 14 | "Plans: Free sees sector part; company rows → Equity, Combined, Gold, Platinum; evidence detail → Gold and Platinum" | Done | `plan_level`, `for_plan`, locked parts naming the plans (`plansFromText`); `test_plan_placement`, the route test for anonymous, Free, Equity, Gold and admin; vitest Free and Equity; shots `free-*`, `equity-*` |
| 15 | "Gating like other world routes (`world_desk`, 403 `desk_closed`)" | Done | v2 rides in the gated impact route; route test 403 `desk_closed` for anonymous, Free and Gold while the switch is off |
| 16 | "Guardrails: explicit tier criteria, AI text labelled, human review for high-attention, describe only, no causal claims beyond rule mechanism" | Done | `CRITERIA` on every card; "AI-written" tag on each model sentence and the card label; top tier waits for review; `CAUSAL` words dropped; `test_every_line_of_the_engine_passes_the_wording_check` |
| 17 | "event-type accuracy ≥0.85; link precision ≥0.95; zero uncited claims in 200 sampled cards; zero linter escapes" (recorded fixtures, no live calls) | Done | 0.977 (293/300), 0.993 (fp 3), 200 cards (176 shown, 608 claims): 0 uncited, 0 escapes; `test_event_types_and_links_on_the_gold_set`, the card tests |
| 18 | "add floors to `gold.FLOORS` and World health if fits" | Done | FLOORS events 0.95, links 0.97, cards 1.0/1.0 and MEASURED; the nightly world-gold adds `v2_metrics`; the figures shown in Console > Impact cards (floor, CI, last nightly) beside the gate, shot `console-gold-*`; World health's own table keeps Part 12's three parts |
| 19 | "Small EC2 sizing, registry + LIMIT_POLICY + JOBS.md + freshness" | Done | 180 MB, 8 min, light; JOBS.md row; lane `world_events` 1 h / 3 h (`test_world_quality.py` updated) |
| 20 | "Decisions D97–D104 in WORLD.md (leave D89–D96 free); row 15 → **Done** (task #643)" | Done | WORLD.md decisions table, "Part 15: what is in place", row 15; MAINTAINER-MAP line |
| 21 | "changing PAGES changes TOOLS_SHA256 ...; new App.tsx route must be in PAGES/NOT_READ" | Not needed | no new page or route (a Console tab and a part of existing pages); `test_ask_sectors.py`, `test_ask_614.py` pass |
| 22 | "CodeQL: never `"host" in some_string`" / "no browser-spoofing User-Agent" | Done | no host-in-string check and no outside request added; filing links accepted only when `new URL(...).protocol === "https:"` |
| 23 | "do not edit those PageHeader lines"; "migration 216" | Done | no PageHeader line touched; `216_impact_engine_v2.sql`, numbering test passes after the merge |
| 24 | Screenshots: card v2 in the reading pane and story page, 4 views, plus Free and Console | Done | `643-shots/`: `pane-`, `story-`, `free-`, `console-queue-`, `console-controls-` in desktop 1280 and phone 390, light and dark; `equity-`, `insufficient-`, `v1-only-`, `console-gold-` on desktop; local build with fixture data (API 8643, seeded from the recorded card fixtures); no sideways scroll, no console errors |

## Upgrades (Step 5)

- The rules alone carry the job when the router cannot be asked (kill switch, cap, no key, Redis down): every story is still typed, linked and
  gated. With the router off the gold set reads 0.923 (the rules' best reading for the 85 they cannot settle; in-sample, so the test holds
  only at least 0.8).
- `world-classify-record` replaces the recorded classify answers with a live provider's through the same checks, so the nightly score measures
  the real provider once a key is set.
- Each evidence id on the card links to its line in the evidence list; filing links open the filing's page in a new tab.
- `/world/methodology` explains how the cards are written and checked; the card links to that paragraph.

## What is open

- The classify answers in CI are recorded by the building session, not a live provider; the rules' 215 of 215 is in-sample.
- The calibration table against returns (WORLD.md, "Calibration against returns: open").
- Second labels of the event types by the team.
