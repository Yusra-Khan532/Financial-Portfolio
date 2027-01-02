# 09 · Waiting for the owner's answer

The pack does what the approved preview shows. These three points were put to the owner and are open. **Change nothing until the answer is in the task.** Each is one small edit.

| # | Question | As it is in the pack | If the answer is yes |
|---|---|---|---|
| 1 | Show the gold crown to Equity Portfolio and Mutual Fund + ETF members too? The Gold pages are closed to them as well. | only visitors and Free members see it | `src/components/header/shared.tsx`: `const lockPill = locked && (!user \|\| planKey === "free");` becomes `const lockPill = locked;`. Then change the test "the gold crown shows for a visitor and a Free member" in `header553.test.tsx` |
| 2 | On the landing page, keep only "Plans" and take "Pricing" out of the bar? Both lead to the plans. | both are there | `src/components/header/SiteHeader.tsx`: remove the line that draws `<Link to="/#pricing" …>Pricing</Link>`. Then the landing page can use the visitor's width: remove the `@media (max-width: 1275px)` block in `flh.css`. Then change the tests that name Pricing |
| 3 | Record the landing page's tour videos again? They show the old menus. | the videos are untouched | after the release, with the new menus |
