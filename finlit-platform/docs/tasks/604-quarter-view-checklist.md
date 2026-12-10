# Task #604 (Chinmay, 7 Dec 2026): Latest quarter results, expanded view, checklist

Task text, word for word: "make it like this as shown in 2nd image" (area https://finlitventures.com/dashboard; the first image is the
current expanded view of "Latest quarter results", the second is the layout wanted).

Cause: the expanded view of the card was the compact table made wider. The second image is a different layout: a heading with a quarter to pick,
three figures, a table with logos, a growth chart and links to the full results.

What the second image shows, point by point:
1. [done] "Quarterly performance" heading with the line under it and a quarter picker on the right (the newest 8 quarters on file; the newest
   is shown first).
2. [done] Three figures with icons: Companies reporting (how many of the companies shown have that quarter; "n of m" when some have not
   reported yet), Revenue growth (average YoY*) and Profit growth (average YoY*), in the site's gain and loss inks.
3. [done] The table: logo, symbol and name, Revenue, YoY, QoQ, Net profit, YoY, QoQ. YoY is against the same quarter a year earlier and
   QoQ the quarter three months earlier, only when that quarter is on file ("—" otherwise). A company with no results for the quarter says so.
4. [done] "Quarterly growth comparison": revenue and profit growth side by side for each company, with the values on the bars and a legend.
4b. [done] The chart has the site's enlarge arrow like every other chart (ChartZoom): enlarged, it fills the screen with its legend.
5. [done] "See all quarter results →", "Filter by sector" (/results?view=industries) and "View all companies" (/results?view=companies).
6. [not drawn, as asked] The "Quarterly takeaway" panel is crossed out in red in the second image.
7. [left out on purpose] The image's own "Latest quarter results" title above the table: the expanded view's heading already says it.

Notes
- Every figure comes from the quarterly results the card already reads (GET /api/stocks/<symbol>/financials, the first 8 companies of the
  card); nothing is estimated. The averages are simple averages and the footnote says so, with "Information only, not investment advice."
- Only the expanded view changes; the card on the dashboard is unchanged.
- The company column reads left like every other name column on the site (fp-l); the numbers are centred like the site's other tables.
- Phone: the three figures stack with the value on the right; the table and the chart scroll sideways inside the panel (the chart keeps its
  text size: each company has 104px, so its two values never meet).

Standing rules
8. [done] Desktop and phone, light and dark: checked on a local build with a member session (screenshots of all four).
9. [done] Tokens only (quarter604.css), check-ui clean.
10. [done: no job touched] No job is stopped or weakened.

Checks: full frontend suite 7875 passed, 0 failed; type check, build, lint (0 errors), check-ui pass.

Test: src/components/dashboard/quarterWide604.test.tsx (the sums, the layout, the quarter picker, the left name column and the chart's scroll).
