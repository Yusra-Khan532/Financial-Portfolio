# Task #600 (Chinmay, 7 Dec 2026): the background between the two plan boxes, checklist

Task text, word for word: "we need normal background here between these two boxes in plan in landing page" (area https://finlitventures.com/;
the screenshot, dark theme at 1917px, marks the 16px gap between the Standard plans box and the Plans for one need box in Compare plans).

Cause: the gap (`.lq-gut`, src/landing/landing-overrides.css) painted `var(--bg)`. The page around it is not `--bg` in dark: site-green.css paints
the body with the site green and its glow (`--page-fill`, fixed), whatever colour palette is saved. With a saved palette such as Emerald, `--bg`
is `#0A130F`, so the gap showed as a near-black strip (the screenshot's gap is (8, 21, 14), the page (24, 48, 38)); even without a palette the gap
was a flat `#173125` beside the page's glow.

1. [done: the gap paints the page's own fill in dark (--page-fill, fixed like the body) and its four rounded corners the page green; light keeps
   --bg, which is what the light page shows] "we need normal background here between these two boxes in plan in landing page".
   Measured at 1917px, the gap against the page beside the table: live dark with Emerald (10,19,15) vs (34,65,51), new (33,64,50) vs (34,65,51);
   live dark plain (23,49,37) vs (34,65,51), new (33,64,50) vs (34,65,51); light, live and new, the same as the page.

Standing rules
2. [done] Desktop and phone, light and dark: the gap only exists on computers (761px and up); phones stack the plans and are unchanged.
3. [done] Nothing else changes: the table, its borders, the gap's width and place, /plans (no gap there).
4. [done: no job touched] No job is stopped or weakened.

Test: src/landing/planGap600.test.ts.
Checks: full frontend suite 7871 passed, 0 failed; type check, build, lint (0 errors), check-ui pass.
