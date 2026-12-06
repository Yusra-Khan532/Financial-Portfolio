# Task #556: Global Desk Part 0, foundations

Source: the owner in chat on 6 Dec 2026, "Start your work on mm, implementing the feature of global news.", building the plan the owner sent back as
the spec (`Global_desk_zero_budget_alternatives.md`, identical to `reports/Global desk zero budget alternatives.md`). Part 0's lines, word for word
from the zero-budget plan (row 0 of "What changes in each original part") and the original Part 0 specification it keeps:

| # | Requirement (words of the plan) | Evidence |
|---|---|---|
| 1 | "Goal: Fix the rules every later part obeys before any code ingests a headline" | docs/WORLD.md "How it is built" |
| 2 | "The source register. `world_sources` gains one row per source with: fetch method; refresh; limits; fallback group and priority; health thresholds; attribution text." | migration 173; world/register_data.py; test_world_register.py |
| 3 | "register seeded with at least 40 sources, each with evidence" | test_the_seed_covers_the_plan |
| 4 | "Decision log: re-cut to the zero-budget decisions" | docs/WORLD.md Decisions D1–D12 |
| 5 | "Lab branches: triage of the nine `lab-global-*` branches for porting" | docs/WORLD.md "Lab branch triage" (14 branches) |
| 6 | "Wording linter: the shared `wording.py` built from `company_brief.core.ADVICE` and `ask/service.ADVICE`" | finlit/wording.py; test_built_from_the_two_site_lists |
| 7 | "adding should, opportunity, stop-loss, "target price"/"target of Rs", "likely to rally/crash", multibagger, top picks, "stocks to buy/watch", and ranking phrases" | test_own_advice_is_flagged (20 cases) |
| 8 | "with an allowlist ("inflation target", "best-known")" | test_own_description_passes (16 cases) |
| 9 | "Linter tests (banned list, allowlist, real headlines from TradingView screenshots)" | test_tip_headlines_are_caught (21), test_news_headlines_pass (13) |
| 10 | "Docs: `docs/WORLD.md`: this plan, the decision log, and the triage of `lab-global-*` branches" | docs/WORLD.md |
| 11 | "User sees: A public "Sources" page with every attribution string" | /world/sources, 4 views |
| 12 | "a "Report a problem" contact" | /world/sources side box |
| 13 | "and a "How FinLit uses AI" note" | /world/sources side box |
| 14 | ""World" menu group added behind a feature flag" | world_desk switch (migration 173, /api/world/status, Console label); the menu group itself lands with Part 6 (decision D11) |
| 15 | "Risks: Linter false positives on central-bank language; mitigated by the allowlist and a test corpus" | DESCRIBES_OWN / NEWS corpora |
| 16 | The owner, 6 Dec 2026: no permission or licence wording | test_the_seed_says_nothing_about_permission |

Standing rules: describe, never advise (the page and the API pass wording.problems); the disclaimer stays; free page, same for every plan;
desktop and phone, light and dark; no job is stopped or weakened (Part 0 adds no job).

Before (live, 6 Dec 2026): `/world/sources` is "We cannot find that page" and `/api/world/sources` answers 404 (`556-shots/before-desktop-light.png`).
