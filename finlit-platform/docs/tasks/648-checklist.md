# Task #648: Global Desk Part 19, saved feeds, alerts and exposure digests

Step 0 (docs/TASK-PROMPT.md). The task text word for word, split into numbered points; then every line of docs/WORLD.md that mentions Part 19,
word for word; then the plan report's own lines for Part 19 (the build plan the WORLD.md table comes from, branch
`claude/global-news-research-1796581764`, `reports/Global news and markets intelligence.md` and `reports/Global desk zero budget alternatives.md`),
because D4 makes that report's plan table binding; then the standing rules. The evidence column is filled at the end of the task.

## The task, word for word

The whole text: "docs/WORLD.md Part 19 (depends on 6 and 18, both built): a member saves a Global Desk feed (filters: drivers, regions, sectors, own holdings), gets alerts when a market-moving world story reaches a saved feed, a holding or a watchlist (through FinLit's channel map and exposure data), and a daily/weekly exposure digest by e-mail and in the app. Every alert passes the market gate (#646), flags.alerts_released() (switch world_alerts, off by default) and flags.alert_problems() (the alert wording profile). Describes, never advises."

| # | Point (word for word; [brackets] repeat the shared words of a split sentence) | Done | Evidence |
|---|---|---|---|
| T1 | docs/WORLD.md Part 19 (depends on 6 and 18, both built): | Done | Built on `claude/world-part-18` (Parts 6 and 18 in place); WORLD.md row 19 **Done**, D117-D120, "Part 19: what is in place" |
| T2 | a member saves a Global Desk feed (filters: drivers, regions, sectors, own holdings), | Done | `alerts.normalize_feed`/`feed_filters`/`feed_matches`; "Save this feed" and the picker on the desk (`SavedFeeds.tsx`), the new "My holdings" chip (`hold=1`); drivers (`driver`, `tagged`), regions (`country`), sectors (`sector`), own holdings (`hold`) and watchlists (`wl`). Tests `test_a_saved_feed_is_the_desks_own_parameters...`, `test_my_holdings_and_my_watchlists...`, vitest "posts the filters in use under a name"; shots `desk-save-*`, `feeds-*` |
| T3 | gets alerts when a market-moving world story reaches a saved feed, | Done | A feed with its alerts on alerts on every plan when a new story passes its filters (D118). `test_reaches_by_plan_feeds_for_everyone...`, `test_alerts_once_a_story_a_member...`; local run: the Free member's "Crude oil" feed got the crude story (shot `alerts-*` shows the Gold member's feed alert) |
| T4 | [gets alerts when a market-moving world story reaches] a holding | Done | A holding is reached when the story names the company, its driver touches an accepted filing figure, or a channel rule reaches its place; during the day on Gold and Platinum, in the digest from the Equity Portfolio area (D118, D119). `test_direct_filing_and_rule_links_are_labelled...`; shot `alerts-*` (Asian Paints "Linked through a filing", Reliance "Linked through a channel rule") |
| T5 | [gets alerts when a market-moving world story reaches] or a watchlist | Done | The same three links for watchlist stocks. Shot `alerts-*` (Infosys under "Your watchlists"), `digest-*` ("Watchlist stocks") |
| T6 | (through FinLit's channel map and exposure data), | Done | Part 9's channel rules (`links.routes`/`route_via`) and Part 13's accepted figures (`links.fact_via`, `status='verified'` only), each labelled as in Part 18; funds through the latest monthly portfolio. `test_a_fund_is_reached_through_its_holdings`; the alert line quotes the figure with its source, year and page |
| T7 | and a daily/weekly exposure digest by e-mail | Done | Opt-in e-mail of each edition through the designed mail (`mailer.build_message`, unsubscribe link, the e-mail wording check, confirmed address, active contact); also bundled alert mail. `test_alerts_once_a_story_a_member...` (stub sender). Real delivery needs Amazon SES on the server (open) |
| T8 | and [a daily/weekly exposure digest] in the app. | Done | `/world/digest` (stored editions, live 24 h / 7 d view), the bell notice, `/world/alerts`. Shots `digest-*`; vitest "groups by holding and by driver..." |
| T9 | Every alert passes the market gate (#646), | Done, with a hook | `alerts.story_is_market_moving()` takes task #646's decision (`market.kept`) when it is on the story; #646 is not on this base, so the desk's own measure stands in (medium or high importance and a reach to India). `test_story_is_market_moving_takes_the_gates_decision_else_the_desks_measure` |
| T10 | [Every alert passes] flags.alerts_released() (switch world_alerts, off by default) | Done | The job and every alerts, preferences and digest route check `flags.alerts_released()` / `flags.shown(request, ALERTS)`; off by default; the job records a held run. `test_the_job_is_held_while_either_switch_is_off...`, `test_routes_gates...` (403 `alerts_closed`); shot `x-alerts-closed-*`, `x-digest-closed-*` |
| T11 | and [Every alert passes] flags.alert_problems() (the alert wording profile). | Done | Every alert title and text through `flags.alert_problems()` before it is stored; a failing text is stored as withheld with the reason and never shown or sent. `test_alert_words_and_the_wording_check`, `test_every_line_finlit_writes_here_passes_the_alert_profile`; `tests/test_world_wording.py` walks the new files |
| T12 | Describes, never advises. | Done | Fixed templates, no calls to act, "Exposure, not a forecast" on every alert and page; `withFixed()` on both pages; wording tests pass |

## Every line of docs/WORLD.md that mentions Part 19, word for word

W1. (line 53) `| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 | To do |`

W2. (line 139) | D71 | Who sees the desk and how it is served (Part 6) | `/world`, `/world/story/:id` and all four desk routes (`/api/world/wire`, `/stories`, `/stories/{id}`, `/counts`) follow the driver library (D44): members get 403 `desk_closed` and a plain "not open yet" card until the owner turns on the `world_desk` switch; administrators always, marked "Administrators only". This replaces D36's and D56's 404. Once open, a shared view of the stories and the counts is sent with `Cache-Control: public, max-age=60` (one copy per address for everyone); a view with a member's watchlist symbols is `private, max-age=60` with `Vary: Cookie`; an administrator's answer is `private, no-store` while the switch is off, so a closed desk never sits in a shared cache. The wire keeps D36's private cache. The base every view filters is read once into Redis for a minute under the clusterer's and the wire's generations and the hour. The pages stay out of search (`seo.py` PRIVATE) until the desk opens, and carry no NewsArticle markup | 6, 19, 21 |

W3. (line 140) | D72 | Filters, tags and the menu (Part 6) | Every filter is a comma list in the page's address (any value within a filter, all filters together), checked against what the desk knows on the server: Market (shares, currencies, commodities, rates and bonds, economy; from the kinds of names and the drivers), Corporate activity (results, deals and stakes, IPOs and listings, dividends and buybacks, orders and contracts, management changes; whole words of the headlines, only for a story that names a company), Country, Provider (outlet), Driver (Part 2's drivers reached through a name, then Part 5's rule phrases in an English headline; the first is the row's driver tag), Indian sector (NSE's sector, read up from each Indian company's NSE industry), Importance, Official only, Language and the time window (6, 24, 48 or 72 hours). Each chip shows how many stories it would leave, counted with its own filter left out. Instrument: an NSE symbol, open to everyone; Watchlist: a signed-in member's own watchlists, sent as symbols only when the member turns the chip on. A holdings filter waits for the portfolio's own route. No menu entry while the switch is off (as Part 9): the Markets group's row comes when the owner opens the desk; until then the "Stories in the news" block on `/world/sources` links to the desk for anyone who can see it | 6, 18, 19 |

W4. (line 173) | D105 | One wording checker for the whole desk (Part 16) | `backend/finlit/world/wording.py` holds every wording rule of the Global Desk, each moved word for word from the part that wrote it, so no rule is looser than before (the union is the floor): Part 0's advice words and allowances and its tip list (`finlit/wording.py` is now a shim over it), Part 4's desk tip list, Part 11's opening calls, forecasts and its "not a forecast" mask, Parts 14a/14b/17's causal words, Part 15's model-sentence causal words, Part 17's ranking words, and the frontend's bare-word list (`frontend/src/lib/worldWording.ts`, held equal by the test). New for every desk string: ranking words ("most impacted", "best placed", "winners", "losers", top sectors, expected gain or return) and the opening-call and "will rise" forms, with a mask for the desk's own caveats ("does not say the event will move any price"); calls to act ("act now", "don't miss") for Part 19's alerts. Profiles pick the rules per surface: desk, brief (Part 11's rule exactly, plus ranking), stats, sector_heat, model, alert, strict. The AI router checks AI text with the profile its task names (`Spec.wording_profile`; the brief's is "brief"). D5's labels are fixed in one place ("AI-assisted · not reviewed", "AI-assisted · reviewed", "Computed by FinLit", "Automated brief"); rows stored with "AI-assisted · Not reviewed" are shown with the fixed label. `tests/test_world_wording.py` walks every string constant and template of `finlit/world/` and every string and JSX text of the world pages, components and libraries (and the Console's world tabs, and the Dashboard's world card) and fails on any hit; two AI instructions that name the forbidden words, and one tagger phrase, are listed as exempt with the reason. The fixed disclaimer "Information only, not investment advice." has one source on each side (`FIXED_DISCLAIMER` in `frontend/src/lib/pageDisclaimer.ts`, `DISCLAIMER` in `world/wording.py`); every world page prints its own line through `withFixed()`, which ends it with the fixed sentence once. No new legal wording | 0, 4, 11, 14, 15, 17 |

W5. (line 175) | D107 | `world_public_metrics` and `world_alerts` (Part 16) | Both off by default. `world_public_metrics` covers new public figures about the desk itself: today Part 15's impact engine v2 scores on the gold set (event types, entity links after v2, impact cards: the parts of `gold.FLOORS` beyond Part 12's three), left out of `/api/world/methodology` and `/world/methodology` while off (an administrator's answer carries them, marked, with `private, no-store`); it never hides what was public before: the world markets screen, the gauges, Part 12's three gold-set scores and the sources. `world_alerts` is Part 19's: `flags.alerts_released()` is the check before an alert is sent or shown, `flags.alert_problems()` its wording check (the "alert" profile). Every switch is in Console > Data health > Feature switches and Console > World health > Release switches, with a plain line of what it releases; their state is in `/api/jobs/status` (`worldFlags`) and `/api/world/status` (`flags`, as this caller sees them) | 12, 15, 19 |

W6. (line 1024) scores on the methodology page), `flags.alerts_released()` / `flags.alert_problems()` for Part 19. State: `/api/jobs/status` `worldFlags`,

W7. (line 1028) - **Open**: Part 18 calls `flags.company_stats_shown()` since task #647; Part 19 is not built and must call `flags.alerts_released()`. The owner

## The plan report's lines for Part 19, word for word

- R142: `| Saved named feeds, Save button, dropdown | Yes | Yes, stored on the server per member, with a per-plan limit | 19 |`
- R149: `| Watchlist reach | Direct mention only | Direct, plus indirect through disclosed exposure ("linked through crude-linked raw materials") | 18, 19 |`
- R396: `- **Phase 3 (Parts 19–21) personalises and polishes.** It adds saved feeds and exposure alerts, FinLit AI and MCP tools, the dense multi-panel terminal layout and Hindi.`
- R428 (the placement table's columns: Free, Mutual Fund + ETF, Equity Portfolio, Combined, Gold, Platinum): `| Saved feeds | 1 | 3 | 3 | 5 | 10 | 25 |`
- R432: `| Exposure alerts on watchlist and portfolio | — | Daily digest (funds) | Daily digest | Daily digest | Intraday | Intraday |`
- R468: `| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 |`
- R740: `| Guardrails | Gates Platinum stock statistics (Parts 14 and 18), alert wording (Part 19) and any public metric |`
- R778: `#### Part 19 — Saved feeds, alerts and exposure digests (M)`
- R780: `| Field | Specification |`
- R781: `|---|---|`
- R782: `| Goal | TradingView-style saved feeds and Bloomberg NLRT-style alerts tied to holdings' exposure |`
- R783: `| User sees | A Save button and feed dropdown on the desk; feed management; an in-site inbox and a daily digest (email if FinLit's mail setup supports it, which the codebase notes do not record) saying, for example, "A high-importance story about Brent crude touches 2 holdings with crude-linked inputs"; quiet hours; one alert per story |`
- R785: `| Backend | `world_saved_feeds` (member, name, filters jsonb), `world_alert_rules`, light job `world-alerts` every 10 min; plan limits from the placement table |`
- R786: `| Frontend | Feed switcher, manager, inbox |`
- R787: `| Plan | As in the placement table |`
- R788: `| Guardrails | Alert text describes and never prompts action; counsel-approved templates |`
- R789: `| Proof of done | Tests for dedup, plan limits and quiet hours; live with a test member |`
- R790: `| Depends on | 6, 18 |`
- R791: `| Size | M |`
- R792: `| Risks | Alert fatigue; delivery infrastructure unknown |`
- R832: `| 3. Personal, AI and terminal | 19–21 | Saved feeds, exposure alerts and digests; FinLit AI and MCP tools; multi-panel terminal and Hindi | Builds on everything; highest engagement value once the content is trustworthy |`
- R847: `| Watchlist and portfolio exposure alerts | Alerts when a driver touches holdings' disclosed exposure | 19 |`
- R856: `| Saved feeds and the terminal desk | News Flow-style feeds and a multi-panel desktop | 19, 21 |`
- Z531: `| 19 | Saved feeds, alerts and exposure digests | M | 3 | 6, 18 |`
- Z563: `| 19 | **Delivery:** through the email and in-app notification paths FinLit already runs, so no new provider is needed | **Data:** `world_saved_feeds`, `world_alert_rules`, `world-alerts`, plan limits | No |`
- Z647: `| 3. Personal, AI and terminal | 19–21 | Saved feeds and exposure alerts, story questions and FinLit AI tools, the terminal layout, Hindi | Builds on everything |`


## Standing rules that apply

- S1 Numbers correct and current; every blank says why.
- S2 Describe, never advise (no buy, sell, hold, reduce, avoid, accumulate, target, "best", multibagger, top pick; no ranking words; no calls to act).
- S3 The fixed disclaimer stays (`withFixed()` on every new page).
- S4 Each plan sees what its plan opens (the placement table, D4); prices only in `frontend/src/landing/goliveData.js`.
- S5 Desktop and phone, light and dark; no sideways scroll; no page errors.
- S6 No job is stopped or weakened; the new job runs every day and completes every day, also while `world_alerts` is off.
- S7 Everything hidden while the desk is closed (`world_desk` off), like Part 18.
- S8 No licence or permission framing in user-facing text or docs; no real persons' names; no model names.
- S9 Migration number 225.

## Evidence for the WORLD.md lines, the plan report's lines and the standing rules

| # | Done | Evidence |
|---|---|---|
| W1 | Done | Row 19 now reads **Done** (task #648) |
| W2 | Done | `/world/alerts` and `/world/digest` follow the desk gate (members 403 `desk_closed` and the closed card; administrators always); answers `private, no-store`; both pages in `seo.py` PRIVATE |
| W3 | Done | Saved feeds keep every D72 filter as the page's address; D72's "a holdings filter waits for the portfolio's own route" closed by the "My holdings" chip (D117) |
| W4 | Done | The "alert" profile checks every alert (`flags.alert_problems`); `tests/test_world_wording.py` passes over the new strings |
| W5 | Done | `flags.alerts_released()` before an alert is sent or shown; `flags.alert_problems()` on its words (D118, D120) |
| W6, W7 | Done | Part 16's Open line now says Part 19 calls both since task #648 |
| R142 | Done | Save button and feed dropdown on the desk; stored on the server per member with the plan's number |
| R149 | Done | Watchlist reach: direct, plus through a disclosed figure ("linked through raw materials priced off crude oil, share of raw materials: 38% ...") |
| R428 | Done | `WORLD_FEEDS_BY_PLAN` 1 / 3 / 3 / 5 / 10 / 25; `test_feed_limits_follow_the_plan_placement_table...` |
| R432 | Done | Free: saved feeds only; Mutual Fund + ETF: funds in the daily digest; Equity Portfolio and combined: daily digest; Gold and Platinum: during the day (`plan_parts`, `test_plan_parts`) |
| R740 | Done | Alert wording gated by the alert profile |
| R782-R786 | Done | Save button, feed switcher and manager, in-site inbox (`/world/alerts` and the bell), daily digest, quiet hours, one alert per story; job `world-alerts` every 10 minutes. The plan's `world_alert_rules` is `world_alert_prefs` plus each feed's alert switch (D118) |
| R788 | Done | Alert text describes and never prompts action: fixed templates only, each checked by the alert wording profile; no AI writes an alert |
| R789 | Done | Tests for dedup, plan limits and quiet hours in `test_world_alerts_648.py`; the live check with a test member is for the team once `world_alerts` is on (open) |
| R792 | Done | Alert fatigue: one alert a story, quiet hours, a daily number (3, 5 or 10), only new market-moving stories; delivery through the bell and FinLit's existing mail (Z563) |
| S1 | Done | Every blank says why: nothing followed, no story in the period, alerts not open, a plan's missing part with its line |
| S2 | Done | Wording tests; no ranking words or calls to act |
| S3 | Done | `withFixed()` on `/world/alerts` and `/world/digest` |
| S4 | Done | Plan parts from `entitlements` (`AREAS`, `tier_of`); no price copied |
| S5 | Done | 24 shots, no sideways scroll, no page errors (below) |
| S6 | Done | `world-alerts` runs every 10 minutes whatever the switches and records each run; no other job touched |
| S7 | Done | Every route behind `desk_gate`; the desk's Save control, the account card and both pages hidden while the desk is closed |
| S8 | Done | Wording and names checked; sample names only ("Sample: ..." stories, example.com members) |
| S9 | Done | `backend/finlit/migrations/225_world_saved_feeds_alerts.sql` |

## Screenshots

Local build with a local API and a private database, a sample Gold member (example.com), five "Sample: ..." stories and one sample filing
figure; in `docs/tasks/648-shots/`, desktop 1280 and phone 390, light and dark: `desk-save-*` (the desk with "Save this feed" open), `alerts-*`, `feeds-*`, `prefs-*`,
`digest-*` (a stored daily edition), plus `x-alerts-closed-desktop-light` and `x-digest-closed-desktop-light` with `world_alerts` off.
No sideways scroll and no page error in any of them.

