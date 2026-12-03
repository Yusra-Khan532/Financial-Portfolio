# Task #485: a box at the start of the Sharpe ratio calculator, "what is it and how to use it"

Task (the team, 1 Dec 2026, word for word): "for this calcualator add a box at start what is it and how to use in". Area:
https://finlitventures.com/sharpe-ratio-calculator?k=r&f=12&y=5&d=1%2C-2%2C3%2C1.5%2C-0.5%2C2%2C-1%2C0.5%2C1.2%2C-1.5%2C2.5%2C0.8. The attached
screenshot shows the page with the title, the links and the Sharpe ratio / Sortino ratio tabs, then straight into the calculator: no box saying what
the ratio is or how to use the page.

| # | Requirement | Evidence |
|---|---|---|
| 1 | "add a box at start" (before the calculator) | `riskRatioIntro485.test.tsx` (the box comes before the Calculator region); shots `after-sharpe-*` |
| 2 | "what is it" | "What is the Sharpe ratio?": five numbered points (what it measures, every swing counts, reading the number, a yearly figure, compare like with like) |
| 3 | "how to use it" | "How to use it": five steps that follow the page's controls as task #486 left them (Enter returns or prices / NAVs, Frequency, the annual rate, Advanced options, Calculate) |
| 4 | Same page, second tab: the Sortino ratio calculator (same component and tabs, shown in the screenshot) | Its own words: MAR, only shortfalls count, set the MAR, pick the divisor. Test 2; shots `after-sortino-*` |
| 5 | Describe, never advise | Test 4 (no buy, sell, hold, target, best, avoid, should) |
| 6 | Desktop and phone, light and dark; nothing scrolls sideways; no console errors | 16 shots in `shots/` (`before-*` from the live site, `after-*` from this branch); sideways overflow 0 in all 8 after views |
| 7 | The disclaimer stays | Unchanged at the bottom of both pages (`riskRatioCalculators474.test.tsx` still passes) |
| 8 | Plans | Free pages, no plan lock: nothing changes per plan |
| 9 | No job touched | Frontend only |

Root cause: the ratio pages (task #474) put the explanation only in the "How it works" tab under the calculator; nothing at the top said what the
ratio is or how to use the page.

Not in this task (same gap, listed as next ideas): the XIRR, SIP and Reverse valuation calculators have no such box at the start either.
