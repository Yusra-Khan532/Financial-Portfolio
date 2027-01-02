# Task #926: the redesigned landing page, Compare page and plans view (checklist)

The task's own words, one line per requirement. "Reference" is the approved pack's `site/index.html` (kept in `docs/design/landing-926/source/`).
Evidence is a test or a measured check of the real page, never a reading of the code. States: `open`, `done`, `changed` (done, with a difference that is explained).

## Founder decisions (25 Dec 2026, on the workspace task)
- D1. Keep all six plans: the new design plus the Business & Enterprise card, with Equity Portfolio and Combined still in the table.
- D2. The Compare page keeps the pack's words ("best", "Our pick" included).
- D3 (26 Dec 2026). The two "show more" buttons of the score cards on phones take the site's outlined button look. The approved page had recorded the
  browser's own grey button for them. **done: both cards, both themes, 390 px: clear background, thin border, words at 16 to 1 or better**

## Standing rules
- S1. Numbers are correct and current; every blank says why. **done: 60,000+ documents is now 11,800+, 44 functions 50+, funds scored 8,500+ is 1,200+, mutual funds 8,500+ is 8,300+, all from the live site; tools are counted (20 of 44 Free, 40 Gold, 44 Platinum, 24 Mutual Fund + ETF)**
- S2. Describe, never advise. The disclaimer stays. **done, with D2's words on the Compare page; the disclaimer is on every view**
- S3. Free and paid plans see what their plan allows. **done: Silver and Gold checked with a test sign-in; the plan logic is not changed**
- S4. Desktop and phone, light and dark. **done: every screen of the page looked at in the four views**
- S5. No background job stopped or weakened. **done: no job, workflow or back-end file is in the change**

## Scope and rules (section 2)
| # | Requirement (the task's words) | State | Evidence |
|---|---|---|---|
| R1 | "Touch only these three views (landing, Compare, plans comparison) and the assets they need." | done | Git diff: the three views, their assets, the shared header, footer and theme files they need, tests and docs. No back-end file, route or shared stylesheet |
| R2 | "Scope the new CSS and JS so they cannot affect other pages." | done | Every rule works only under `<html class="lp926">`, set by the landing page alone; the code is a file of its own and leaving removes everything (`landing926.test.tsx`, "it cannot reach another page") |
| R3 | "If the header or footer is shared with other pages, change it only where the reference requires it, and check that the other pages still look the same." | done | 12 other pages compared element by element, before and after, at 1440 and 390 px, and signed in as Gold at 1440: no difference. The landing page's own Pricing button, footer links and closer phone header (320 to 345 px) show there only |
| R4 | "Content is exactly as in site/index.html." | changed | Text is generated from the pack (`landing926.test.tsx` compares it). Different on purpose: measured and counted figures (S1), six plans (D1), the site's own live lines, and one sentence in section 06 the site needs for search (25 Dec 2026): "FinLit, by FinLit Ventures, is an Indian stock and mutual fund research platform." |
| R5 | "Never name competitors or AI chatbot brands." | done | `landing926.test.tsx`: no competitor and no AI chatbot is named, on the page, in the articles or in the form |
| R6 | "Every score, price or company shown in a picture is an example and stays labelled." | done | The pack's "Example", "Example data" and "Sample scores" labels kept as they are; a Disclaimer tag on each picture (R17) |
| R7 | "Dark is the default theme. A visitor's saved light/dark choice still wins." | changed | `landing926.test.tsx` and the browser: dark for a first visit, a saved light stays light. The dark default is for this page only, as R1 forbids changing the others |
| R8 | "Skip the 4.7-second logo intro." | done | Browser: no logo intro on a first visit |
| R9 | "Type: the site's existing font families and its existing heading, body and small sizes only." | done | The pack's sizes on the site's two font families, as size tokens; UI check: no finding in these files |
| R10 | "Every tap target is at least 44 px tall on touch screens." | done | Browser, touch: no target under 44 px on the three views |
| R11 | "Keyboard focus shows a 2 px mint ring." | changed | Browser: every one of the 220 stops of the three views has a visible ring. 2 px mint on all but the gold items (gold ring), the shared header's two and the tour video (3 px) |
| R12 | "All loops stop when reduced motion is on." | done | Browser with reduced motion, three views, 1440 and 390 px: no loop running, no video playing; `landing926.test.tsx` |
| R13 | "Decorative layers are aria-hidden." | done | Browser: no drawing without a label or aria-hidden, no picture without alt |
| R14 | "Compare articles open as accessible dialogs: focus moves into the dialog, Esc closes it, and focus returns to the button." | done | Browser: all 20 dialogs; `landing926.test.tsx`: focus goes in, Escape and a click outside close, focus returns to the card |
| R15 | "No fading masks on the problem → solution graphic." | done | `landing926.test.tsx`: no mask on the problem graphic |
| R16 | "One disclaimer on each view, at the bottom, as a small dropdown." | done | Browser: one disclaimer on each view, at the foot, closed until opened |
| R17 | "Every product picture links to it with a small ⓘ Disclaimer tag." | done | Browser: every tag opens it; `landing926.test.tsx`: each picture has its tag |

## Live data, accounts, links (section 1)
| # | Requirement | State | Evidence |
|---|---|---|---|
| L1 | "connect the live data sources": company search | done | The site's own live company search; the sample list is not used |
| L2 | ... scores | changed | Company count, funds, sectors, indices and scored funds come from the live site. The Reliance and fund cards stay the pack's labelled examples, dated 22 Nov 2026 (R4, R6) |
| L3 | ... explorer | done | The explorer reads the site's own tool list (`goliveData.js`): 44 tools in 6 areas, with the real pages and videos |
| L4 | ... plans and prices | done | Plans, limits and prices come from `goliveData.js` and the live plan state. Paid plans read "Launching soon", as on the site |
| L5 | "keep the existing sign-in, sign-up, payments and plan logic" | done | Not changed; Start free and Sign in open the site's sign-up. Silver and Gold: dashboard links and name instead of sign-up (browser, test sign-in; `landing926.test.tsx`) |
| L6 | "keep the header and footer links pointing to the real pages" | done | Browser: every link of the header, page and footer opens a real page |

## Logo (section 3)
| # | Place | State | Evidence |
|---|---|---|---|
| G1 | Header logo (full lockup) | done | The site's lockup of task #900 (4 px wider than the pack's), by theme |
| G2 | Footer logo (full lockup) | done | As G1 |
| G3 | The badge on the vertical line in 01 | done | Side by side with the reference, both themes |
| G4 | The coin at the centre of the five pillars, changing with the theme | done | Side by side with the reference, both themes; E2 for the switch |
| G5 | The large, very faint mark behind section 07 | done | Side by side with the reference, both themes |
| G6 | Mock window bars, video window header, launch pop-up | done | Side by side with the reference; the video window and launch pop-up show the mark |
| G7 | "The favicon and app icons, if they still use the old mark." | done | Already on the latest mark since task #900; nothing to change |

## Section by section (section 4)
| # | Requirement | State | Evidence |
|---|---|---|---|
| 4.1a | Navbar: frosted glass (14 px blur), hairline border, deeper shadow once the page scrolls | done | Browser: blur 14 px, 1 px border, shadow only after scrolling |
| 4.1b | One card radius (16 px; 10 px small), hairline borders | done | Side by side with the reference |
| 4.1c | Cards lift 3 px on hover (mouse only); buttons lift 1 px and press to 98% | done | The pack's rules, unchanged, for a mouse only |
| 4.1d | Numbered label above a large heading, left-aligned, one background | done | Side by side with the reference |
| 4.1e | Light theme: small grey labels use #766C56 | done | The pack's colour, unchanged; passes the contrast check (E8) |
| 4.2a | Hero wording and fonts; two columns 1.12fr / 1fr | done | Browser: 614.9 / 549.1 px at 1440 = 1.12 / 1 |
| 4.2b | Headline sizes at each width | done | Browser: 70.56 px at 1440, 52.3 at 1150, 52.65 at 900 |
| 4.2c | Tour in a browser frame; dark page plays the light tour and the light page the dark tour; visible at every width | done | Browser: the dark page plays the light tour, the light page the dark one |
| 4.2d | Remove the "Try" chip row; the company search stays | done | Browser: no Try row; the search is there |
| 4.2e | "Scroll to explore" hides for good after the first scroll | done | Browser: hidden after the first scroll, and still hidden back at the top |
| 4.2f | Entrance on first load only (about 2.6 s) | done | Browser: plays on the first load, then ends |
| 4.2g | Tall and very wide screens (≥ 1000 px high; ≥ 1760; ≥ 2200 px wide) | done | Browser: 1440 x 1100, 1800 and 2300 px wide (84 px and 92 px headline) |
| 4.3a | Problem wall: five rows drifting, 40 to 56 s a loop | done | Browser: five rows, 40, 48, 44, 52 and 46 s |
| 4.3b | Six FinLit cards travel to the right; each chart redraws as it comes into view | done | Browser: six cards; charts redraw as they come into view |
| 4.3c | Badge radiates: three rings, 1x to 2.6x, 2.7 s loop, 0.9 s apart | done | Browser: three rings, 2.7 s, 0 / 0.9 / 1.8 s |
| 4.3d | Pause button stops every loop; Disclaimer tag to its left | done | Browser: no loop left after pause; play starts them again |
| 4.3e | Phone: problems on top, line horizontal, cards below at 80% | done | Browser, 390 px: problems above, cards at 0.81 |
| 4.3f | Theme swap: the cards show the opposite theme's look | done | Screens in both themes |
| 4.4a | Five pillars on a semicircle at ≥ 900 px of content; the card grid below | done | Browser: arc at 1440, card grid below 900 px of content |
| 4.4b | Power cycle: dots land in order, the ring fills by fifths, the coin shivers, glows and turns | done | Browser: 6 s cycle, five dots 0.8 s apart in the task's order, five ring parts |
| 4.4c | Hovering a card makes its connector solid and dims the others | done | Browser: solid connector, the others at 0.45 |
| 4.4d | "Build my research setup" 40 px below the graphic | done | Side by side with the reference |
| 4.5a | Score switch: one track, icons, solid selected option | done | Browser: the task's colours, one track, icons |
| 4.5b | Option not selected: arrow, blinking gold outline, jump; hover holds it steady | done | Browser: 1.3 s blink, 2.6 s jump, both stop on hover |
| 4.5c | Switching is instant; the arrow keys switch too | done | Browser and `landing926.test.tsx` |
| 4.5d | Phone (≤ 560 px): full width, icon above the text | done | Browser, 390 px: two equal halves, icon above |
| 4.5e | Gold hover link, both ways, and by tap | done | Browser: every label lights its block and back; tap does the same |
| 4.5f | Comparison table: ruled grid, solid FinLit header, active row bar | done | Browser: 7 rows, the active row moves |
| 4.6a | FinLit AI table: 8 rows, 0.7fr / 1fr / 1.9fr at ≥ 1100 px | done | Browser: 8 rows, 0.7 / 1 / 1.9 at 1440 |
| 4.6b | Flow band: the chips light up one at a time | changed | Browser: six chips, 1 s apart. The text says 11,800+ documents and 50+ functions, the measured figures (S1) |
| 4.7a | Screener and Portfolio analytics side by side, same size, six companies | done | Browser: both 603 x 629 px |
| 4.7b | Six-tool rail: mint 52 px arrows; on tablets the height follows the cards | done | Browser: 52 px arrows; tablet rail 414 px for cards of 410 |
| 4.7c | Alerts phone: three notifications, a 3 px nudge every 2 s | done | Browser: three notifications, one nudge every 2 s |
| 4.7d | Phone: chart labels at least 11.5 px | done | Browser, 320 to 700 px: smallest label 11.55 px (the reference draws 6.9 to 11) |
| 4.8a | "Video" hover preview stays inside the tool list column | done | Browser: preview 498 to 838 px, inside the list's 371 to 850 |
| 4.8b | Every tour video follows the contrast rule | done | Browser: hero, preview and video window |
| 4.9a | Disclaimer tag on: hero tour, problem graphic, Prism and MF cards, tool windows, Alerts and Rotation cards, video window | done | Browser: every picture in the task's table |
| 4.9b | A click closes any open video window, scrolls to the disclaimer, opens it and flashes it once | done | Browser: window closed, disclaimer open, in view, one flash |
| 4.10a | Legend moved to the top bar, two columns, left of "Open all areas" | done | Screens |
| 4.10b | Header row about 144 px | changed | Measured at 1440: 171 px, 144 in the reference. The site's Combined plan (D1) has one more line, "Both plans in one"; the title, the price note and "Tools by area" are the only things in the first cell |
| 4.10c | Phone: no empty spacer above the plan buttons | done | Side by side with the reference, 390 px |
| 4.11a | Section 07: one background, faint mark | done | Screens in both themes |
| 4.11b | Footer: one small disclaimer dropdown at the bottom | done | See R16 |
| 4.12a | Compare opens from the footer link and any #compare-hub link, as its own view, at the top | done | Browser: footer link and the direct address, at the top, header and footer stay |
| 4.12b | Back and Home links return to the landing page | done | Browser: Back, Home and the browser's own back button |
| 4.12c | Breadcrumb, hero and meta chips | done | Screens |
| 4.12d | Side-by-side table: five kinds of tool, five jobs, three icons, footnote | done | Screens |
| 4.12e | Moving strip, the full set always visible | done | Browser: 50 s loop |
| 4.12f | Four groups of cards: 6, 4, 6, 4 | done | `landing926.test.tsx`: 6, 4, 6, 4 |
| 4.12g | Article pop-up for every card; × / Esc / click outside; a sheet on phones | done | Browser: 20 articles; a sheet at 390 px |
| 4.12h | Dark and light match the reference | done | Side by side with the reference, both themes |

## Done means (section 6)
| # | Check | State | Evidence |
|---|---|---|---|
| E1 | 13 widths, dark and light: no sideways scroll, no cut text, no overlap, no missing numbers | done | Browser: 14 widths from 320 to 2560 px, both themes, three views (84 screens): no sideways scroll, no empty figure; part by part against the reference, nothing missing. Found here: the shared phone header moved the page 22 px sideways at 320 px (2 px at 340), fixed on these views; every other page still does it |
| E2 | Switching the theme gives the same result as loading in that theme | done | Browser: up to 2,854 elements on each view, both directions: no difference |
| E3 | Hover previews never cover the next panel | done | See 4.8a |
| E4 | Side by side with the reference, 390 and 1440 px, both themes, at least three article pop-ups | done | 84 screens side by side with the reference: three views, both themes, 14 sizes |
| E5 | No other page changed: dashboard, company report, screeners, portfolio pages | done | See R3 |
| E6 | Every tag opens the footer disclaimer | done | See R17 |
| E7 | Motion checks | done | See 4.2f to 4.7c, R12 |
| E8 | Lighthouse accessibility ≥ 95, no console errors | done | Lighthouse accessibility 100 on phone and desktop, no console error. The site's own gate (`e2e/axe_audit.mjs`) covers all three views now, with no serious finding. For that, three small colours are a shade stronger than approved: the Disclaimer tag on a light picture, one green figure on a light card, the Compare page's FinLit chips |
| E9 | "Animations use transform and opacity only, and run smoothly on a" (the description ends here, mid-sentence) | changed | The loops move by transform and opacity; the ring fill and the nudge of a colour are the pack's own. Far sections are not drawn until near: 20% of the processor against 33% for the reference on a phone-sized screen |

## What this work does not touch
The `/plans` route, every other page, the shared stylesheets, the back end, the plan and payment logic, `goliveData.js` prices, the logo files of #900.
