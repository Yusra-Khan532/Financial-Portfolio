# Task #603 (Chinmay, 7 Dec 2026): the dashboard's top figures, an arrow in place of the underline, checklist

Task text, word for word: "rather than underlininng this give a side ways arrow so a user knows we can click it give proper animation to it"
(area https://finlitventures.com/dashboard; the screenshot marks the "Your equity, FinLit Prism · 56 · Average · Valuation is the weak spot" figure
underlined on hover, one of the four figures under the dashboard's heading that jump to their card).

Cause: the four figures (TodayStrip's Tile, src/components/dashboard/Today.tsx) are links with no mark of their own, so the browser's link
underline was the only sign they can be clicked.

1. [done: no underline on any of the four figures or their parts, at rest, on hover or on keyboard focus] "rather than underlininng this".
2. [done: an arrow (the site's own arrow icon) at the right of each of the four figures, always shown] "give a side ways arrow so a user knows we
   can click it".
3. [done: on hover and keyboard focus the arrow slides 5px right in 0.22s with an ease-out curve and turns gold; it slides back when the pointer
   leaves; with reduced motion it changes colour only] "give proper animation to it".

Standing rules
4. [done] Desktop and phone, light and dark (the phone keeps two figures a row; the arrow sits 12px from the edge there).
5. [done] Nothing else changes: the figures' words, their order, the card each one jumps to, and the link's words for screen readers (the arrow
   is hidden from them).
6. [done: no job touched] No job is stopped or weakened.

Test: src/components/dashboard/tileArrow603.test.tsx.
Checks: full frontend suite 7873 passed, 0 failed; type check, build, lint (0 errors), check-ui pass.
