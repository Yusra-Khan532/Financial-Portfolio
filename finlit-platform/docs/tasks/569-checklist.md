# Task #569: Global Desk Part 2, entities, aliases and the driver/event taxonomy

## The task, word for word

The owner in chat, 7 Dec 2026: "Continue the work with full speed. Run multiple agents parallelly and with full focus. Don't compromise with
quality." Earlier: "Start your work on mm, implementing the feature of global news." This task is Part 2 of docs/WORLD.md (the zero-budget plan).

The original specification of Part 2 (the global desk report, "Part 2 — Entities, aliases and the driver/event taxonomy (M)"):

| Field | Specification |
|---|---|
| Goal | A deterministic dictionary so stories link to Indian symbols and world drivers without a model inventing tickers |
| User sees | Nothing directly; a Console page lists aliases and unresolved mentions |
| Data and licence | `companies` and `company_classification` (NSE/BSE codes, ISIN), ADR map (INFY, WIT, HDB, IBN, RDY), PSU abbreviations (HAL, BEL, BDL), brands to listed parent (editor-entered), countries (reusing FinLit AI's country table), commodities (MCX specs), central banks, factors |
| Backend | Tables `entities` (kind: company, country, commodity, central bank, factor, sector, index, person), `entity_aliases` (alias, language, entity, source, confidence), `world_drivers` (codes for about 25 drivers), `event_types` (40–80 types, a crosswalk from CAMEO/ACLED plus corporate and macro types); matcher module (exact, normalised, fuzzy) with an unresolved-mention log |
| Frontend | Console alias review page |
| Plan | Internal |
| Guardrails | Later model calls may only choose among candidate IDs from this table |
| Proof of done | 300-headline fixture with expected links; exact-match precision ≥ 0.95; ambiguity tests (ITC, L&T, Tata, Titan) need context words |
| Depends on | 0 |
| Size | M |
| Risks | Short-name ambiguity; aliases drift after renames (load exchange name-change files via the relay) |

What changes at zero budget (row 2 of "What changes in each original part", which wins where it differs): "**Aliases:** Wikidata's CC0
multilingual aliases and GDELT organisation names become alias candidates. **Unresolved log:** GLiNER mentions feed it" | What stays:
"**Tables:** `entities`, `entity_aliases`, `world_drivers`, `event_types`. **Linking:** the deterministic matcher" | Feature reduced? "No; better
multilingual matching".

## Checklist

Tests: `backend/tests/test_world_entities.py` (41 tests), `frontend/src/components/admin/WorldNamesAdmin.test.tsx` (7 tests). Screenshots:
`docs/tasks/569-shots/` (Console > World names, 5 views each at 1440x900 and 390x844, light and dark, device scale 2).

| # | Requirement (words of the plan) | Evidence |
|---|---|---|
| 1 | "A deterministic dictionary so stories link to Indian symbols and world drivers without a model inventing tickers" | `world/matcher.py` (dictionary only, no model); migration 180; `test_the_300_headline_fixture` |
| 2 | "User sees: Nothing directly; a Console page lists aliases and unresolved mentions" | Console > World names: `entities-*.png`, `candidates-*.png`, `unmatched-*.png`; no public route added |
| 3 | "`companies` and `company_classification` (NSE/BSE codes, ISIN)" | `entities.load_tables` / `build` (ISINs also from `dhan_instruments`, so every listed company has one where the exchange gives it); `test_the_build_makes_one_entity_per_listed_company_with_its_codes`; local copy: 5,745 listed companies |
| 4 | "ADR map (INFY, WIT, HDB, IBN, RDY)" | `entity_data.ADRS`; `test_the_curated_file_is_sound_and_the_taxonomy_is_the_planned_size` (codes.adr on co:INFY) |
| 5 | "PSU abbreviations (HAL, BEL, BDL)" | `entity_data.PSU_ABBREVIATIONS`; the same test |
| 6 | "brands to listed parent (editor-entered)" | curated brands in `entity_data.py` (Tanishq to co:TITAN, Jio to co:RELIANCE ...); editors add more with "Add alias" (POST `/api/world/admin/entities/{id}/aliases`, audit `world_alias_add`); `test_the_console_world_names_routes` |
| 7 | "countries (reusing FinLit AI's country table)" | `entity_data.COUNTRIES` carries `codes.ask` = the `CTY-` ids of `ask/qbank.py`; test asserts US, CN, TW, KR, JP, EU, IN, EM |
| 8 | "commodities (MCX specs)" | `_mcx_entities()` from `commodity_specs.CARDS` (`cmd:` ids) plus international commodities |
| 9 | "central banks, factors" | 16 central banks (`cb:`), 12 factors (`fac:`), e.g. RBI repo rate `fac:in-repo` in `match-*.png` |
| 10 | "Tables `entities` (kind: company, country, commodity, central bank, factor, sector, index, person)" | migration 180; build test asserts all kinds (plus body, currency, place) |
| 11 | "`entity_aliases` (alias, language, entity, source, confidence)" | migration 180 (also case rule, context and avoid words, status, reviewer) |
| 12 | "`world_drivers` (codes for about 25 drivers)" | 27 drivers (`entity_data.DRIVERS`); test asserts 20 to 30; `taxonomy-*.png` |
| 13 | "`event_types` (40–80 types, a crosswalk from CAMEO/ACLED plus corporate and macro types)" | 74 types in 16 families, each with CAMEO and ACLED codes and the drivers it moves; test asserts 40 to 80 and the crosswalk |
| 14 | "matcher module (exact, normalised, fuzzy)" | `world/matcher.py`; `test_methods_and_confidence` (one of each) |
| 15 | "with an unresolved-mention log" | `unresolved_mentions`; `entities.log_mentions`, `matcher.link_and_log`; `test_the_unresolved_log_counts_and_merges_extractors`; `unmatched-*.png` |
| 16 | "Frontend: Console alias review page" | `components/admin/WorldNamesAdmin.tsx`: candidates approve / reject, add alias, link or dismiss a logged name, try a headline; 7 vitest tests; 20 screenshots, no sideways scroll, no console errors |
| 17 | "Guardrails: Later model calls may only choose among candidate IDs from this table" | `matcher.only_candidates(chosen, result)`; `test_the_guardrail_keeps_only_ids_the_matcher_offered` |
| 18 | "300-headline fixture with expected links" | `tests/fixtures/world/headlines_300.txt` (hand-checked expected ids per line, including lines that must link nothing) |
| 19 | "exact-match precision ≥ 0.95" | `test_the_300_headline_fixture`: exact precision 1.0 over 504 exact links; overall precision 1.0 and recall 1.0 (required 0.95 and 0.9) |
| 20 | "ambiguity tests (ITC, L&T, Tata, Titan) need context words" | `test_short_names_link_only_with_a_context_word` (23 cases: ITC the company, the US ITC, ITC alone; L&T, L&T Finance, L&T group; Tata group; Titan the company, the submersible, the moon; IOC, BSE, Siemens ...) |
| 21 | "Risks: Short-name ambiguity" | D17 in docs/WORLD.md: context and avoid words; a name that could be two entities links nothing and is logged |
| 22 | "aliases drift after renames (load exchange name-change files via the relay)" | `entities_job.nse_changes`: NSE's name-change and symbol-change files through the relay, nightly; old names and symbols stay as aliases; `test_nse_rename_files_keep_old_names_and_symbols` (Gujarat Gas, Zomato to ETERNAL, TATAMOTORS); live, 6 Dec 2026: 2,349 renames, 1,089 symbol changes |
| 23 | Zero budget: "Wikidata's CC0 multilingual aliases ... become alias candidates" | `world/wikidata.py`: items found from codes (D19), names in 16 languages; safe kinds active, the rest candidates (D18); `test_wikidata_queries_and_answers`, `test_wikidata_names_become_aliases_or_candidates_by_rule`; live: 345 items, 6,457 names (4,576 active, 1,881 candidates) |
| 24 | Zero budget: "and GDELT organisation names become alias candidates" | `entities_job.gdelt_names`: a near spelling of a known company becomes a candidate (source `gdelt`), the rest go to the log; `test_gdelt_organisation_names_from_india_stories`; live: 55 names, 52 logged |
| 25 | Zero budget: "Unresolved log: GLiNER mentions feed it" | the log takes any extractor's name (`log_mentions(pool, mentions, extractor)`); `test_the_unresolved_log_counts_and_merges_extractors` logs one name from "matcher" and "ner" and merges them, `test_the_world_entities_job` logs GDELT's; the GLiNER step itself belongs to the part that runs it |
| 26 | Zero budget: "Tables: `entities`, `entity_aliases`, `world_drivers`, `event_types`. Linking: the deterministic matcher" | items 10 to 14 |
| 27 | Zero budget: "No; better multilingual matching" | Hindi, Tamil, Arabic ... labels active (`entities-desktop-light.png`: BRICS, CCI); `test_normalising_text` (Devanagari) |

Standing rules: describe, never advise (every Console string passes `wording.problems`); no public route, no header menu entry; headings use
`--ui-fs-h2` / `--ui-fs-h3`, inputs `--ui-field-line`; the new `world-entities` job has its LIMIT_POLICY note, worker command and JOBS.md row,
and its `--max-minutes 12` is 6 below its 18-minute limit; no other job changed.

## Upgrades (Step 5, beyond the brief)

1. **Try a headline** in the Console: any text through the matcher, with each link's method, context word and confidence, the ambiguous names
   and the names nothing matched (`match-*.png`).
2. **A held-out set** written after the rules (`headlines_heldout.txt`, 83 headlines): 0.935 precision and 0.886 recall on first sight, 1.0 after
   the fixes; `test_the_held_out_headlines` keeps it there.
3. **Editors' choices survive every rebuild**: an alias an editor approved, rejected or added is never overwritten by the job or the seed
   (`test_refresh_rebuilds_from_tables_and_keeps_the_editors_choices`).
4. **Resumable Wikidata lookups**: each entity remembers how many of its ways (NSE ticker, ISIN, ISO code, Wikipedia title) were tried, so a
   run cut short by the deadline or a 429 continues next night without asking again; requests at least 5 s apart, at most 300 a run.
5. **Rule fixes found while checking the screenshots**: two-word names with a group name ("Tata Steel", "Bajaj Finance") link as written with
   no market word, while two everyday words ("Indian Bank") still need one; a name cut short to end in "of" ("Bank of India" to "Bank Of") is no
   longer an alias (21 such aliases removed on the local copy). Both are in the ambiguity test.
6. **`link_and_log(pool, text)`**, one call for Parts 3 and 5: links a story and logs what it could not place.
7. **The curated part is written on start only when it changed** (a hash stamp in `world_meta`), so a restart costs nothing.

## What is open

- **Wikidata from this cloud machine**: the first live run (6 Dec 2026) found 345 items and 6,457 names; later runs from the same shared
  address were refused with 429 (Retry-After 1000 s), while single requests got through. The job records the run as partial, spends none of an
  entity's tries and continues next night. On the server the first nights each ask about 140 queries until every entity was tried.
- **1,881 alias candidates** wait for an editor in Console > World names (a one-word English name, short, or shared with another entity).
- **The GLiNER extractor** belongs to the part that runs it; the log already takes its mentions.
- **Live check after the deploy**: migration 180 runs on start; Console > World names is admin-only (sign-in code), so the team checks it; the
  `world-entities` job's first night shows in `/api/jobs/status`.
