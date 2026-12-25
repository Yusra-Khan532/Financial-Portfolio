# Task #926: the redesigned landing page, Compare page and plans view (checklist)

The task's own words, one line per requirement. "Reference" is the approved pack's `site/index.html` (kept in `docs/design/landing-926/source/`).
Evidence is a test or a measured check of the real page, never a reading of the code. States: `open`, `done`, `changed` (done, with a difference that is explained).

## Founder decisions (25 Dec 2026, on the workspace task)
- D1. Keep all six plans: the new design plus the Business & Enterprise card, with Equity Portfolio and Combined still in the table.
- D2. The Compare page keeps the pack's words ("best", "Our pick" included).

## Standing rules
- S1. Numbers are correct and current; every blank says why.
- S2. Describe, never advise. The disclaimer stays.
- S3. Free and paid plans see what their plan allows.
- S4. Desktop and phone, light and dark.
- S5. No background job stopped or weakened.

## Scope and rules (section 2)
| # | Requirement (the task's words) | State | Evidence |
|---|---|---|---|
| R1 | "Touch only these three views (landing, Compare, plans comparison) and the assets they need." | open | |
| R2 | "Scope the new CSS and JS so they cannot affect other pages." | open | |
| R3 | "If the header or footer is shared with other pages, change it only where the reference requires it, and check that the other pages still look the same." | open | |
| R4 | "Content is exactly as in site/index.html." | open | |
| R5 | "Never name competitors or AI chatbot brands." | open | |
| R6 | "Every score, price or company shown in a picture is an example and stays labelled." | open | |
| R7 | "Dark is the default theme. A visitor's saved light/dark choice still wins." | open | |
| R8 | "Skip the 4.7-second logo intro." | open | |
| R9 | "Type: the site's existing font families and its existing heading, body and small sizes only." | open | |
| R10 | "Every tap target is at least 44 px tall on touch screens." | open | |
| R11 | "Keyboard focus shows a 2 px mint ring." | open | |
| R12 | "All loops stop when reduced motion is on." | open | |
| R13 | "Decorative layers are aria-hidden." | open | |
| R14 | "Compare articles open as accessible dialogs: focus moves into the dialog, Esc closes it, and focus returns to the button." | open | |
| R15 | "No fading masks on the problem → solution graphic." | open | |
| R16 | "One disclaimer on each view, at the bottom, as a small dropdown." | open | |
| R17 | "Every product picture links to it with a small ⓘ Disclaimer tag." | open | |

## Live data, accounts, links (section 1)
| # | Requirement | State | Evidence |
|---|---|---|---|
| L1 | "connect the live data sources": company search | open | |
| L2 | ... scores | open | |
| L3 | ... explorer | open | |
| L4 | ... plans and prices | open | |
| L5 | "keep the existing sign-in, sign-up, payments and plan logic" | open | |
| L6 | "keep the header and footer links pointing to the real pages" | open | |

## Logo (section 3)
| # | Place | State | Evidence |
|---|---|---|---|
| G1 | Header logo (full lockup) | open | |
| G2 | Footer logo (full lockup) | open | |
| G3 | The badge on the vertical line in 01 | open | |
| G4 | The coin at the centre of the five pillars, changing with the theme | open | |
| G5 | The large, very faint mark behind section 07 | open | |
| G6 | Mock window bars, video window header, launch pop-up | open | |
| G7 | "The favicon and app icons, if they still use the old mark." | open | |

## Section by section (section 4)
| # | Requirement | State | Evidence |
|---|---|---|---|
| 4.1a | Navbar: frosted glass (14 px blur), hairline border, deeper shadow once the page scrolls | open | |
| 4.1b | One card radius (16 px; 10 px small), hairline borders | open | |
| 4.1c | Cards lift 3 px on hover (mouse only); buttons lift 1 px and press to 98% | open | |
| 4.1d | Numbered label above a large heading, left-aligned, one background | open | |
| 4.1e | Light theme: small grey labels use #766C56 | open | |
| 4.2a | Hero wording and fonts; two columns 1.12fr / 1fr | open | |
| 4.2b | Headline sizes at each width | open | |
| 4.2c | Tour in a browser frame; dark page plays the light tour and the light page the dark tour; visible at every width | open | |
| 4.2d | Remove the "Try" chip row; the company search stays | open | |
| 4.2e | "Scroll to explore" hides for good after the first scroll | open | |
| 4.2f | Entrance on first load only (about 2.6 s) | open | |
| 4.2g | Tall and very wide screens (≥ 1000 px high; ≥ 1760; ≥ 2200 px wide) | open | |
| 4.3a | Problem wall: five rows drifting, 40 to 56 s a loop | open | |
| 4.3b | Six FinLit cards travel to the right; each chart redraws as it comes into view | open | |
| 4.3c | Badge radiates: three rings, 1x to 2.6x, 2.7 s loop, 0.9 s apart | open | |
| 4.3d | Pause button stops every loop; Disclaimer tag to its left | open | |
| 4.3e | Phone: problems on top, line horizontal, cards below at 80% | open | |
| 4.3f | Theme swap: the cards show the opposite theme's look | open | |
| 4.4a | Five pillars on a semicircle at ≥ 900 px of content; the card grid below | open | |
| 4.4b | Power cycle: dots land in order, the ring fills by fifths, the coin shivers, glows and turns | open | |
| 4.4c | Hovering a card makes its connector solid and dims the others | open | |
| 4.4d | "Build my research setup" 40 px below the graphic | open | |
| 4.5a | Score switch: one track, icons, solid selected option | open | |
| 4.5b | Option not selected: arrow, blinking gold outline, jump; hover holds it steady | open | |
| 4.5c | Switching is instant; the arrow keys switch too | open | |
| 4.5d | Phone (≤ 560 px): full width, icon above the text | open | |
| 4.5e | Gold hover link, both ways, and by tap | open | |
| 4.5f | Comparison table: ruled grid, solid FinLit header, active row bar | open | |
| 4.6a | FinLit AI table: 8 rows, 0.7fr / 1fr / 1.9fr at ≥ 1100 px | open | |
| 4.6b | Flow band: the chips light up one at a time | open | |
| 4.7a | Screener and Portfolio analytics side by side, same size, six companies | open | |
| 4.7b | Six-tool rail: mint 52 px arrows; on tablets the height follows the cards | open | |
| 4.7c | Alerts phone: three notifications, a 3 px nudge every 2 s | open | |
| 4.7d | Phone: chart labels at least 11.5 px | open | |
| 4.8a | "Video" hover preview stays inside the tool list column | open | |
| 4.8b | Every tour video follows the contrast rule | open | |
| 4.9a | Disclaimer tag on: hero tour, problem graphic, Prism and MF cards, tool windows, Alerts and Rotation cards, video window | open | |
| 4.9b | A click closes any open video window, scrolls to the disclaimer, opens it and flashes it once | open | |
| 4.10a | Legend moved to the top bar, two columns, left of "Open all areas" | open | |
| 4.10b | Header row about 144 px | open | |
| 4.10c | Phone: no empty spacer above the plan buttons | open | |
| 4.11a | Section 07: one background, faint mark | open | |
| 4.11b | Footer: one small disclaimer dropdown at the bottom | open | |
| 4.12a | Compare opens from the footer link and any #compare-hub link, as its own view, at the top | open | |
| 4.12b | Back and Home links return to the landing page | open | |
| 4.12c | Breadcrumb, hero and meta chips | open | |
| 4.12d | Side-by-side table: five kinds of tool, five jobs, three icons, footnote | open | |
| 4.12e | Moving strip, the full set always visible | open | |
| 4.12f | Four groups of cards: 6, 4, 6, 4 | open | |
| 4.12g | Article pop-up for every card; × / Esc / click outside; a sheet on phones | open | |
| 4.12h | Dark and light match the reference | open | |

## Done means (section 6)
| # | Check | State | Evidence |
|---|---|---|---|
| E1 | 13 widths, dark and light: no sideways scroll, no cut text, no overlap, no missing numbers | open | |
| E2 | Switching the theme gives the same result as loading in that theme | open | |
| E3 | Hover previews never cover the next panel | open | |
| E4 | Side by side with the reference, 390 and 1440 px, both themes, at least three article pop-ups | open | |
| E5 | No other page changed: dashboard, company report, screeners, portfolio pages | open | |
| E6 | Every tag opens the footer disclaimer | open | |
| E7 | Motion checks | open | |
| E8 | Lighthouse accessibility ≥ 95, no console errors | open | |
| E9 | "Animations use transform and opacity only, and run smoothly on a" (the description ends here, mid-sentence) | open | |

## What this work does not touch
The `/plans` route, every other page, the shared stylesheets, the back end, the plan and payment logic, `goliveData.js` prices, the logo files of #900.
