# Task #607 — box alignment at the bottom of the questions, and a Disclaimer box like the Mutual fund section's

Area: https://finlitventures.com/dashboard · Raised by the team, 7 Dec 2026, with a marked screenshot of the bottom of the dashboard's questions.

## The task, word for word

> see we have a box alignment issue at every bottom page of questions
> add a disclamer box just like we have in mutual fund section

## Points

| # | Point | Done? | Evidence |
|---|-------|-------|----------|
| 1 | The box alignment issue at the bottom of the questions | Yes | On a computer the dashboard's folded questions card (`details.pfq-fold.pfq-card`) kept a framed box (`.pfq-in`) inside it: inset 39px from the card at the sides but not at the bottom (its bottom line at 971px against the card's 972px), so two lines met at the bottom (the marked area). The rule that removes the inner frame applied below 860px only (task #445). It now applies at every width (`styles/pagefaqs.css`): after, the inner box has no border or background (border 0px, transparent) and the card is the only frame, in light and dark. Phones were already one box and are unchanged. |
| 2 | "at every bottom page of questions" | Yes | The folded card is used by the dashboard on a computer and by every page on a phone; the rule covers all of them. The portfolio pages' own bottom (`.pgb`, MF/ETF/Equity/All my investments) measured the same before and after (`/mf-portfolio`, 4 views). Pages with the open questions panel on a computer (e.g. `/screener`) have one box there already and do not use this card. |
| 3 | A Disclaimer box just like the Mutual fund section's | Yes | The box is the Mutual fund screener's drop-down (`.mfs-disc`, task #373), which the layout added to feature pages on 10 Dec (#1346, tasks #593/#627). On the dashboard it sat below the page's sources line, about 70px away from the questions. It is now drawn by the dashboard itself, straight under the questions (16px gap, the same left and right edges: 166–1386px on a computer, 14–376px on a phone), then the sources line, the order of the Mutual fund and portfolio pages' bottom (questions, disclaimer, sources). One disclaimer box only: the layout's copy hides (`data-own-disc`). |

## Tests

- `frontend/src/components/bottomBoxes607.test.tsx` (new, 5 tests): the unconditional one-box rule; the order questions → disclaimer → sources line in `Dashboard.tsx`; the page-drawn box is the Mutual fund drop-down and marked as the page's own; the layout's box elsewhere is unchanged; the column width.
- `frontend/src/components/faqPoints445.test.tsx`: the phone check now finds the same rule outside the media query (the rule still applies on a phone, with the same values).

## Views checked

Desktop 1440 and iPhone 13, light and dark: `/dashboard` (card opened), `/mf-portfolio`, `/screener`.
