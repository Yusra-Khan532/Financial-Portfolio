# Task #606 (Chinmay, 7 Dec 2026): remove the arrow on "Questions about this page", checklist

Task text, word for word: "remove this arrow" (area https://finlitventures.com/dashboard; the screenshot marks the small ▾ at the left of the
"Questions about this page" box, dark theme, with the box open).

Cause: the box is PageFaqs' card (`details.pfq-card`). ai-top.css gives every plain FAQ fold a ▸ / ▾ before its title, and the card clears it
with `.pfq-card > summary::before { content: none }`. The open state's rule `.pfq-fold[open] > summary::before { content: "▾" }` is more
specific (class + attribute), so the ▾ came back whenever the box was open, and as a third item in the row it pushed the title to the middle
(452px from the left at 1440px). Seen in the live stylesheet; the portfolio pages had patched it for themselves only (portfolio/shared/shared.css).

1. [done] "remove this arrow": `.pfq-card[open] > summary::before { content: none }` beside the closed rule (src/styles/ai-top.css). The box has
   no ▸ / ▾, open or shut; its "Show ▾ / Hide ▴" on the right still says what a click does. The title now sits at the left in both states
   (it no longer jumps to the middle when opened).

Standing rules
2. [done] Desktop and phone, light and dark, open and shut: before, the open box showed "▾" in all four views; after, none (measured with
   getComputedStyle on a local build with a member session).
3. [done] Same box on every page that uses it (the shared card style); the plain FAQ fold elsewhere keeps its ▸ / ▾.
4. [done: no job touched] No job is stopped or weakened.

Test: src/components/faqArrow606.test.ts.
