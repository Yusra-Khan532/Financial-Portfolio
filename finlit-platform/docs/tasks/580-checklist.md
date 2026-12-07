# Task #580: Global Desk Part 9, the driver library and channel rule base

Task words, verbatim (the build brief for task #580, 7 Dec 2026):

> Build Global Desk Part 9, workspace task #580: the driver library and channel rule base.
>
> - Build on Part 2's `world_drivers` (27 drivers) and `event_types`.
> - Add the channel rule base: for each driver, the channels through which it reaches Indian sectors and companies, each with a direction ("when
>   crude rises, X tends to …") and a plain one-line reason.
> - Rules map to NSE sectors and industries, using FinLit's own classification (company_classification, the Sector Pulse industries).
> - Company-level overrides where FinLit has the data (importer vs exporter; data from Part 1's world_quotes_daily).
> - Every rule line passes `finlit.wording.problems`. A rule describes a tendency, never advice.
> - A test that every driver has at least one channel, and that every sector each rule names exists.
> - A cached public read route under /api/world/* with drivers, channels and sectors.
> - A Console editor (admin, audited) to add or edit rules.
> - A clear proof view: a "Driver library" page behind the `world_desk` switch for non-admins. Pick a driver, then see its channels, the sectors
>   each touches, the direction and why, as a simple flow that reads well on a phone.
> - Migration 188; decisions D41–D44; branch claude/world-part-9.

Coordinator's change during the task: "Migration number change for Part 9: use 190, not 188. Another session's open branch
(claude/task-562-sector-history) already adds 188_fpi_sector_flows.sql, and Part 3 holds 189."

Part 9's lines in the plan (`main_report.md`, "#### Part 9 — Driver library and channel rule base") are rows 13 to 20. Tests:
`backend/tests/test_world_channels.py` (named `test_...` below), `frontend/src/pages/WorldDrivers.test.tsx` and
`frontend/src/components/admin/DriverRulesAdmin.test.tsx` (vitest). Shots are in `docs/tasks/580-shots/`: a local build of this branch (API 8580,
DB `finlit_test_580`, Redis db 9). The world prices in the shots are made-up sample values for the local copy; the listed-company counts come
from NSE's quote-page list loaded into the local `company_classification`. No Sector Pulse board is loaded locally, so the Sector Pulse links do
not show in the shots (the test covers them).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "Build on Part 2's `world_drivers` (27 drivers) and `event_types`" | Done | Every table keys on `world_drivers.code`; a card for each of the 27 (`driver_library`); the page lists each driver's event types as "Events that move it" (`library-legend-desktop-*.png`, `library-top-desktop-*.png`); test_every_driver_has_at_least_one_channel |
| 2 | "for each driver, the channels through which it reaches Indian sectors and companies" | Done | `world_channels` (12 channels in six mechanisms), 116 rules and 8 company notes in `world/channel_data.py`; every driver has at least one channel (crude oil 3, the rupee 4 ...); test_every_driver_has_at_least_one_channel |
| 3 | "each with a direction ("when crude rises, X tends to …")" | Done | Each rule has a direction (tailwind, headwind, mixed, each with its own mark) and "tends to"; the page reads "When crude oil prices rise" -> channel -> "Tends to pay more for jet fuel." (`library-flow-*.png`); `rule_line` gives the one-sentence form; test_the_sentence_and_the_publish_check |
| 4 | "and a plain one-line reason" | Done | Each rule's `why` (one line, at most 400 characters), shown as "Why …" on every card; test_the_seed_is_sound checks it is there and short |
| 5 | "Rules map to NSE sectors and industries, using FinLit's own classification (company_classification, the Sector Pulse industries)" | Done | Targets are NSE codes at three levels (8 sectors, 49 industries, 59 basic industries) from FinLit's NSE lists (`taxonomy.py`); each card counts its listed companies from `company_classification` and links its Sector Pulse group when the live board has one; test_the_library |
| 6 | "Company-level overrides where FinLit has the data (importer vs exporter; data from Part 1's world_quotes_daily)" | Done | `driver_company_rules` with a basis (importer, exporter, overseas plant, business) and its own dated source: 8 notes (Reliance under crude oil in `library-flow-*.png`); each driver with a market series shows its latest close and month change from `world_quotes_daily` with source, delay and as-of date (`library-top-*.png`, D43); test_every_company_note_names_a_listed_company_and_its_own_source, test_the_library |
| 7 | "Every rule line passes `finlit.wording.problems`. A rule describes a tendency, never advice." | Done | The publish check runs the wording check on every sentence, why and caveat; the seed has none (`validate()` is empty); the editor refuses to publish "be worth buying when crude falls" and shows why (`console-form-problem-*.png`); test_every_line_passes_the_wording_check (over 300 lines), test_the_console_editor |
| 8 | "A test that every driver has at least one channel, and that every sector each rule names exists" | Done | test_every_driver_has_at_least_one_channel; test_every_sector_a_rule_names_exists_in_nse_lists (every rule's target at its own level, by name and by code); test_every_company_note_names_a_listed_company_and_its_own_source (each symbol is in NSE's classified list) |
| 9 | "A cached public read route under /api/world/* with drivers, channels and sectors" | Done | `GET /api/world/drivers`, `/api/world/drivers/{code}`, `/api/world/channels`, `/api/world/sectors`: one library copy in Redis for 10 minutes (`world:library:v1`), private with a 60-second browser cache; an edit clears it; test_public_routes_follow_the_desk_switch_and_the_cache |
| 10 | "A Console editor (admin, audited) to add or edit rules" | Done | Console > Driver rules (`console-card-*.png`, `console-form-*.png`): edit the card, mark it reviewed, add or edit rules and company notes with the live check and a reason, the version history; routes need admin, sign-in code, Origin and CSRF; audit actions `world_rule_add/edit/publish/retire`, `world_company_rule_*`, `world_driver_card_edit`, `world_driver_reviewed`; test_the_console_editor, DriverRulesAdmin.test.tsx |
| 11 | "a "Driver library" page behind the `world_desk` switch for non-admins" | Done | `/world/drivers`: members get 403 `desk_closed` and the "not open yet" card while the switch is off (`closed-*.png`); administrators always see it, with a note while it is off; test_public_routes_follow_the_desk_switch_and_the_cache; WorldDrivers.test.tsx "says the desk is not open yet" |
| 12 | "Pick a driver, then see its channels, the sectors each touches, the direction and why, as a simple flow that reads well on a phone" | Done | Picker (chips by family on wide screens, a select on phones), then the flow driver -> channel -> sector cards joined by a rail (`library-flow-phone-*.png`, `library-flow-desktop-*.png`); no sideways scroll at 390 px in any view (see the shot report below) |
| 13 | "Migration 188" (changed by the coordinator to 190) | Done | `backend/finlit/migrations/190_world_channels.sql`; no other file in this branch uses 190; `tests/test_etf.py::test_migration_numbering` passes |
| 14 | "decisions D41–D44" | Done | `docs/WORLD.md` decisions table: D41 rule shape and direction words, D42 sources, publish check, seed and editor, D43 company notes and the reading, D44 who sees it and how it is served |
| 15 | "branch claude/world-part-9" | Done | Pushed; no PR opened, as asked |
| 16 | Plan: "Tables `world_channels` and `driver_sector_rules` (... mechanism enum ..., strength, evidence jsonb, rule version, last validated, reviewer)" | Done | Those columns (`sources` jsonb is the evidence, `version`, `updated_at`, `updated_by`; the card holds `reviewed_by` and `reviewed_at`), the six mechanisms as a CHECK on `world_channels.mechanism` |
| 17 | Plan: "Immutable versions with an audit log" | Done | `driver_rule_versions`, a trigger refuses UPDATE and DELETE; test_versions_are_never_changed_or_deleted |
| 18 | Plan: "Publish check like the Journal's (dated https sources, linter)" | Done | `channels.problems` / `card_problems`: https address with a host (`urlparse`), a title, a YYYY-MM-DD date, two or more sources per card, one per company note, the wording check; test_every_driver_card_has_two_dated_https_sources |
| 19 | Plan: "25 drivers seeded with at least two dated sources each" | Done | 27 cards, 54 card sources (two each), 56 distinct addresses with the company notes; each answered on 7 Dec 2026 |
| 20 | Plan: "the last-validated date is shown and a review reminder fires" | Done | "last reviewed 7 Dec 2026" on the page; Console shows "due" after 180 days; the admin bell lists cards not reviewed in 180 days (`jobs/cli.py`, no new job); test_the_review_reminder |
| 21 | Plan: "dated episodes with sources", "related calendar events" | Open | Episodes come from GDELT history (BigQuery, Part 5 and the zero-budget report); calendar dates come with Part 8. The page names each driver's event types today |

## Tests

- Backend: `tests/test_world_channels.py` 14 passed; with every `tests/test_world_*.py`, `test_jobs*`, `test_worker_commands_static`,
  `test_wording*` and `tests/test_etf.py::test_migration_numbering`: 681 passed (local DB `finlit_test_580`, Redis db 9).
- Frontend: vitest on `src/pages`, `src/components/admin`, `src/lib`, `src/styles`: 446 files, 4,359 tests passed (WorldDrivers.test.tsx 10,
  DriverRulesAdmin.test.tsx 5); `tsc -b` clean; lint 0 errors, 53 warnings as on main, none in a touched file; `npm run build` passes;
  `scripts/check-ui.mjs` OK.
- Bandit `-ll` on `finlit`: no Medium or High finding.

## Shots

Desktop 1280 and phone 390, light and dark, each at most 200 KB (palette PNG), no console error and no sideways scroll in any of them:
`library-top-*`, `library-flow-*` (crude oil), `library-rupee-tailwind-*` (the direction filter), `library-by-sector-*` (Information
Technology), `library-legend-desktop-*`, `console-card-*`, `console-form-problem-*` (advice refused), `console-form-ok-*`, `closed-*`.

## Upgrades beyond the brief

- "By sector" view: every driver that reaches one NSE sector, from the reverse index (`/api/world/sectors`).
- A direction filter (tailwind, headwind, mixed) kept in the address, so a view can be shared.
- The live check in the editor shows the exact sentence readers will see while typing, and its problems.
- Version history for every rule and card in the Console.
- Readers see "the FinLit team" as reviewer; the reviewer's address stays in the versions and the audit log.
