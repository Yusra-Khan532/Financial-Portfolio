# Task #612 — the Mutual Fund Score's number bigger, as before

Area: the Mutual fund screener (https://finlitventures.com/funds/screener), the Mutual Fund Score column · Raised by the team, 8 Dec 2026, with a
picture marking two scores ("59 Average", "63 Average").

## The task, word for word

> the number shall be bigger and proerly shown like it was before this seems very small

## Cause

Task #542 (item 54, 6 Dec) made the column's score the one shared score badge (`FundScoreBadge`, number then word) at its small size, `sbx-sm`:
the number 12px. Before it, the column drew the number alone at 20px over its word (task #378: "larger again, 18 -> 20px", `styles/task371.css`).

## Points

| # | Point | Done? | Evidence |
|---|-------|-------|----------|
| 1 | The number bigger | Yes | 12px → 20px in the score column (`styles/score612.css`), measured live-data preview, desktop and phone, light and dark: number 20px, word 13px (was 12px and 12px). |
| 2 | Properly shown, like it was before | Yes | The size is the one the column had before task #542 (20px, task #378). The badge task #542 asked for stays (number then word, the band's colours), so the word sits beside the number rather than under it; the badge is 106×30px in a 137px column ("58 Average"), and the widest case ("100 Healthy provisional") fits its column. |

Nothing else changes: the badge keeps its sizes on Prism, fund pages and lists; the Mutual funds list's bare figure is unchanged.

## Tests

`frontend/src/mf/screen/score612.test.ts` (new, 3 tests): 20px number and 13px word only inside the score column; the screener's table loads
the rule; the shared badge's own sizes unchanged.
