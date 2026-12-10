# Task #599: capital letter after every "·", no full stops or commas on banners

## The task, word for word

> Make these letter capital and use the logic across
> i dont want any issues with this across the website no grammar issues or anything and see that banner etc  shall not have fullstop and comma for this look across different website

Attachment: the landing page's Query builder card, its plan line "200+ ratios free · baskets from Equity Portfolio · custom ratios from Gold" with the r, b and c marked.

## Checklist

| # | Point (task's words) | Done? | How |
|---|---|---|---|
| 1 | "Make these letter capital" | Yes | The marked line now reads "200+ Ratios free · Baskets from Equity Portfolio · Custom ratios from Gold" (`frontend/src/landing/goliveData.js`). |
| 2 | "use the logic across" | Yes | Rule: the first letter after every " · " is a capital. Fixed wording was changed in place (string, template and JSX text, about 560 places). Text made while the page runs goes through `capFirst` / `afterDot` (`frontend/src/lib/dots.ts`): lists joined with " · " (152 places), template parts after " · " (324), and JSX values after " · " whose type is text (215, picked by the TypeScript checker so no React element is ever turned into text). Backend wording that reaches the page or emails was changed too: "AI-assisted · Not reviewed", "· First reported", "· The top N first", filing-alert labels, report PDF lines, pattern and leadership notes. |
| 3 | "i dont want any issues with this across the website" | Yes | 75 pages crawled on a build of this branch with live data (desktop): no "· " followed by a lowercase letter anywhere. Same pages on the live site before the change: several per page (e.g. /ipo "Open now (8) · apply by the closing date", /funds "· every plan and option"). |
| 4 | "no grammar issues or anything" | Yes | Every changed line was read in the diff; where a capital after the dot made the words odd, the words were changed (e.g. "Recording began" became "First day recorded", which the page's method text already uses; "Large, mid and small caps" became "Large · Mid · Small caps"). |
| 5 | "see that banner etc shall not have fullstop and comma" | Yes | Landing banners: the six area lines lose their full stops; every tool tile's feature line and plan line has its commas turned into " · " parts; the hero strip reads "Updated after every market close · Information only · Not investment advice"; the footer slogan "Follow the numbers, not the noise" loses its full stop. |
| 6 | "for this look across different website" | Yes | Read as: check the rule across the site's pages, not only the landing card. See point 3 (75 pages, every area). |

## Left as they are, on purpose (flag to the founder)

- The footer slogan keeps its comma: "Follow the numbers, not the noise" reads wrongly without it. Change it if a comma there is unwanted.
- Body sentences (tool descriptions, help text) keep their commas and full stops. Only banners and short label lines were changed.
- Data shown as it is stored stays lowercase: emails, ids, source and model names (e.g. "editor@example.com", "treasury-yield-curve", "perplexity/sonar", counter keys like "ter_zero") in the Console.
- The first part of a list that follows a label ("Still needed: a subject · The message") keeps its own case; only the parts after a dot are capitalised.

## Checks

- Frontend: vitest 7,850 tests passed; `tsc -b` clean; `npm run build` OK; lint 0 errors (53 warnings, limit 60); `check-ui` OK.
- Backend: full pytest suite, 6924 passed and 12 failed. 11 of the 12 expected the old lowercase strings and pass after the test updates. The 12th, test_ask_holdings, fails on a reused test database on main too (rows left behind) and passes on a fresh one (36/36). bandit `-ll` clean.
- Views: the landing card and hero in desktop and phone, light and dark.
