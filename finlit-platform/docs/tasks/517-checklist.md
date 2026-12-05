# Task #517: Stress Lab section bar spreads across the bar (docs/TASK-PROMPT.md)

Task (workspace, Chinmay Jain, 4 Dec 2026, word for word): "this shall spread properly you can see the button in reverse valutaion calculator make it like those"
Area: https://finlitventures.com/research/stress-lab/RELIANCE. Screenshot (`517-shots/team-2026-12-04.png`, Platinum, dark, about 1900 px wide): the section
bar (All sections, 1 Company ... 7 Assumptions) is marked in red; the buttons stop well short of its right edge.

| # | Point | Done | Evidence |
| --- | --- | --- | --- |
| 1 | "this shall spread properly": the section bar's buttons spread across the whole bar | yes | Before: the last button ended 174 px short of the right edge at 1920 and 1440 px, 82 px at 1280 px (`before-desktop-dark.png`, `before-desktop1280-dark.png`). After: 9 px at 1920, 1440 and 1280 px, the same as from the left edge to All sections (`after-desktop-dark.png`, `after-desktop-light.png`, `after-desktop1920-light.png`, `after-desktop1280-dark.png`) |
| 2 | "make it like those" (the Reverse valuation calculator's buttons) | yes | The Reverse valuation bar's items grow to fill its bar (`.rv-sni { flex: 1 0 auto }`, measured 6 px from its edges at 1440 px); the Stress Lab steps now grow the same way, each label centred in its button; both rows scroll inside the bar where the buttons do not fit (Reverse valuation below 1180 px, Stress Lab below 1100 px) |
| 3 | Nothing else changes: the step buttons' look, numbering, marked step, All sections menu, jump | yes | `after-desktop-dark-jump.png`: Why it moves clicked, it is marked and its heading lands 12 px below the sticky bar; All sections opens its menu; 102 Stress Lab tests pass (incl. #401 bar tests and snapshots) |
| 4 | Desktop and phone, light and dark; no sideways page scroll | yes | `after-desktop-light-page.png`, `after-phone-dark-page.png`, `after-phone-light.png`, `after-tablet-light.png` (1024 px: the row scrolls inside the bar as before); page overflow 0 in every view, no console errors |
| 5 | A test that would have caught it | yes | `frontend/src/stress/stressLab517.test.ts` (fails on the code before the fix) |

Standing rules: numbers, wording, disclaimer and plan gates untouched (CSS only, scoped to the Stress Lab's shadow root, so no other page can change).
Same pattern elsewhere: the bar's CSS lives only in `stress/stresslab.css`; the other pages' section bars (sectors, rotation, dashboard) are separate
components and were not changed.

How the shots were made: local site with a Platinum member and the Stress Lab's own demo data (`frontend/public/demo/stress-page.json`, the demo
company is Asian Paints), because the live page needs a Platinum sign-in.
