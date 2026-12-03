# Task #496: Company History Timeline in the company description (Chinmay Jain, 1 Dec 2026)

Area: https://finlitventures.com/stocks/RELIANCE, section 01 "Company description" (`frontend/src/stock/Sections2.tsx`, `BusinessSection`).
Screenshot on the task: "Our Journey Through the Years", "Select any milestone to read the full story.", "View full history →", three cards
(FOUNDATION / The Beginning, EXPANSION / A New Chapter, TRANSFORMATION / Looking Ahead), each with "Explore milestone →", a pointer down to a
marker on one horizontal teal line, the years 1945, 1972, 1998 below the markers. No team notes yet (status set to in progress by Pranshu Mishra, 3 Dec).

## Checklist (the task's words, one requirement a line)

0. "in company report lets add this in comapny description"
1. "Create a horizontal timeline with milestone cards positioned above a connecting timeline line."
2. "Clean, professional corporate appearance."
3. "White or off-white background."
4. "Deep navy typography with subtle dark teal accents."
5. "Consistent card dimensions and spacing."
6. "Rounded corners with subtle borders."
7. "Clear visual hierarchy."
8. "Responsive design for desktop, tablet and mobile."
9. Card: "Year: Prominently displayed below the timeline marker."
10. Card: "Category: For example, Foundation, Expansion, Innovation or Transformation."
11. Card: "Title: A concise description of the milestone."
12. Card: "Summary: A short 20–35-word overview explaining what happened in that particular year."
13. Card: "CTA: "Explore milestone →""
14. "Do not overcrowd the cards. The objective is to give users a quick understanding of the company's history."
15. Click: "Open a dedicated full-report view or a large slide-out panel."
16. Click: "Display the complete historical account of that year."
17. Click: "Include a detailed description of the event."
18. Click: "Show key developments and important dates."
19. Click: "Support historical images, archival documents and related links."
20. Click: "Include references and source citations wherever available."
21. Click: "Provide an obvious close/back action to return to the timeline."
22. Report sections, in this order: "1. Historical Overview 2. Background and Context 3. Major Developments 4. Important Achievements
    5. Historical Significance 6. Supporting Images and Documents 7. Sources and References"
23. "Only display sections for which actual information is available."
24. "Never fabricate historical events, dates or achievements."
25. "Build the timeline using structured milestone data rather than hardcoding individual cards."
26. Each milestone supports: "Year, Category, Title, Short summary, Full description, Images, Documents, Source references, Display order"
27. "This should allow us to add, edit or remove milestones without redesigning the UI."
28. "The timeline should remain the primary visual element."
29. "Short summaries should be visible without clicking."
30. "Full historical content should only load when a milestone is selected."
31. "Add a subtle hover effect to indicate that cards are clickable."
32. "Clearly distinguish the selected milestone."
33. "On mobile, convert the horizontal timeline into a vertical timeline."
34. "Maintain consistent typography, spacing and alignment."
35. "The final result should feel like an interactive section of a premium annual report, not a generic website timeline."
36. From the screenshot: the heading "Our Journey Through the Years", the line "Select any milestone to read the full story.", the link "View full history →",
    a pointer from each card to its marker.

## Standing rules (CLAUDE.md, TASK-PROMPT.md)

37. Numbers correct and current, and every blank says why.
38. Describe, never advise (no buy, sell, hold, target, "best").
39. The disclaimer stays.
40. Every plan sees what its plan allows (the section is Free: every visitor sees it).
41. Desktop and phone, light and dark.
42. No job is stopped or weakened.

## Step 1: what the live page shows and why (3 Dec 2026)

- Section 01 "Company description" has the description card, the four facts and "What it is building"; no history of any kind.
- No source of company milestones exists in the system. The only history-like writing, the company brief (written from the annual report,
  every line cited, a person reviews), is off the page since 27 Nov (developer file 44) and empty for Reliance ("writing service did not answer"),
  TCS, Infosys, HDFC Bank and ITC ("annual report could not be downloaded").
- So the timeline cannot be filled automatically today without inventing history (point 24). It is built on a milestone table the team manages
  (points 25 to 27): a milestone is shown only when it is published, and it can be published only with at least one source (points 20, 24).
- Same cause elsewhere: none (no other page draws a company history).
- Neighbours the change touches: `BusinessSection` (Sections2.tsx), the report's section navigation (no new section: the timeline sits inside 01),
  the Console (a new tab), the research API (new routes before the generic `/api/stocks/{symbol}/{section}` route).

## Step 2: plan (decided, recorded here as the work order asks)

- A table `company_milestones` (migration 164) with every field point 26 lists, `display_order` and `published`; rules in `finlit/milestones.py`:
  publish only with at least one source with an https address, a 20 to 35 word summary, https links only, no future year, no advice wording.
- Public: the light card list with the section, and one milestone's full report only when selected, only the parts with content, in point 22's order.
- Console > Company history: add, edit, order, publish, take down and remove (admin + MFA, CSRF, audited). No hard-coded cards, no model writing.
- Page: `stock/HistoryTimeline.tsx` + `styles/history-496.css` (every class `cht-`), colours as `--ui-hist-*` tokens in `ui-tokens.css` (light and dark).
- Heading: "{Company}'s Journey Through the Years" rather than the screenshot's "Our ...": the page is FinLit's, not the company's, so "Our"
  would speak as the company. The rest of the screenshot's wording is kept.
- No real milestones are loaded by this change (point 24): the live timeline shows its reason until the team publishes milestones with sources.

## Step 4: evidence

Screenshots in `docs/tasks/496-shots/` (the local build with the live site's data; the milestone answers are layout sample data marked
"Sample text for the layout check", because the live table is empty until the team publishes): desktop and phone, light and dark, the hover,
the selected card, the panel at its top and end, and section 01 with its neighbours (the description above, "What it is building" below).
Tests: `frontend/src/stock/HistoryTimeline.test.tsx` (8), `frontend/src/components/admin/MilestonesAdmin.test.tsx` (4),
`backend/tests/test_milestones_496.py` (3).

## Step 5: upgrades beyond the brief

- Previous / next milestone links at the end of the panel; "View full history →" opens every milestone in one list.
- The report parts are numbered in the order shown, so numbers never skip when a part has no content.
- A milestone taken down while a reader opens it says so ("This milestone is no longer published."), with no retry wait.
- Console: a live word count for the summary, the server's reasons listed when publishing is refused, a link to the company page.
- Keyboard: focus kept inside the panel, Escape closes it, focus goes back to the card; reduced motion turns the animations off.
