# 01 · Prompt and brief

## A. Clean prompt (hand this to a developer or an AI coding tool)

> Build FinLit's **News & filings** page as one screen that merges the old "News & filings" page and the "News sentiment" page.
>
> **Purpose.** Show exchange filings for Indian listed companies, each with an **impact** level (High / Medium / Low) and a **tone of the wording** (Neutral–negative / Neutral / Neutral–positive / Not scored), so a reader can tell in seconds which filings matter.
>
> **Look.** Use the same cream page background and teal accent as FinLit's stock-screener pages. Light mode is the default; dark mode is a toggle. Headings are bold (Source Serif 4, weight 800). Body is Inter. The page must feel simple, with little text, clear column structure and light motion.
>
> **Layout, top to bottom.**
> 1. Boxed rounded header: logo, breadcrumb, "Updated" stamp, "Live · N new" pill, theme toggle, "Play digest" button.
> 2. Title block: "News & filings", one-line subtitle, "Saved" switch and "Alerts for My names" button.
> 3. One filter card: search; Period 7D/30D/90D; Order (Newest first / Important first); a "More" drop box (hidden at first) holding quick views, day pills, switches, row density and the "Surprise me" dice; then Impact chips, Tone chips, and a Topic chip row. Chips carry live counts and use the colour of what they filter.
> 4. Workspace in two parts. **The feed** (left, wide): table with columns **Tone · Company · Filing · Impact · Save · PDF**, grouped by day. **Reader pane** (right, 400 px, sticky): the selected filing with tone gauge, "In plain words", more filings from that company, and buttons View PDF / Save for later / Mark read.
> 5. Three cards: **Filing pulse** (topic × weekday heat map), **Decode the filing** (6-question quiz with streak), **My names** (watchlist companies with filing counts).
> 6. Footer line: information only, not investment advice.
>
> **Rules.** Bookmark and View PDF are direct buttons in each row (no action menu, no "since filing" price column, no bulk/block deals). Routine filings are hidden by default with a "show" link per day. Hovering the Impact badge explains the level. Everything must work with the keyboard.

## B. Every request that shaped this page (verbatim)

The user writes casual English and Hinglish; kept as written.

1. "We NEED TO merge news & filings and news sentiment – user confuse and keep news sentiment as final section and merge … we will keep news sentiment as it is maintain font size and every thing as it is in news sentiment"
2. "no i want both in a single page any how yet majority news filings ui functionality shall be carried out now you figure it out how to do"
3. "you have just merged both i want them integrated you see the length of page gets too big but i like decode the filing and surprise me concept maintain that and also i need box in this for header"
4. "improve the animation more and make it more effective the filters etc so it looks more attractive and the boxes that we need to make colour wise please follow that from mutual fund and stock screener"
5. "https://tradomate.one/screener/news lets have something inspired from this too not exact and add a impact column too study it properly and analyse how it is showing impact"
6. "make this around news sentiment UI/UX and make it simple like and cover all features that is present here as well make it column wise more and also add filter at top and make it more clear"
7. "make the columns in news more evident and give a drop box for filter and initially hide it and on hover over impact show something and reduce content too much filled up space"
8. "we need 30 days and 90 days added too"
9. "make exactly like news sentiment and add in it news and filings remove the bulk and block deals add tone inference at start remove since filings and action rather directly give bookmark and view pdf button"
10. "ha shi lag rha bus 30d and 90d kr dena side mai ya filter upar kr dena instead of side mai jaise baki pages mai ha"
11. "use current pages background (check website for stock screener etc) and also make it for light mode and make a final artifact that looks distinguishing with better UI UX animation and functionality reduce content for better visibility yet maintaining every thing required make heading bolder"
12. "give me a proper developer file for it zip it shall have everything prompt code first check all UI ux things font box alignment etc then give"

## C. Decisions that came out of those requests

| Decision | Why |
|---|---|
| Tone is the first column | Request 9: "add tone inference at start" |
| No price-move ("since filing") column | Requests 9: removed on purpose |
| No bulk / block deals | Request 9 |
| Bookmark and PDF are direct buttons | Request 9 |
| Filters sit in a top bar, not a side rail | Request 10, like the other FinLit pages |
| 7D / 30D / 90D period control | Requests 8 and 10 |
| "More" drop box, closed by default | Request 7 |
| Cream background, teal accent, light default | Request 11 (taken from the screener pages) |
| Serif 800 headings | Request 11: "make heading bolder" |
| Ticker, header search, progress ring and "How the feed is sorted" card removed | Request 11: "reduce content" |
| Decode the filing and Surprise me kept | Request 3 |

## D. Open questions for the product owner

1. Where will 30D and 90D data come from, and how far back does the filings store go?
2. Should "Tone" be scored for every filing? Today about a third show "Not scored" (routine filings are never scored).
3. Should Saved and Read states sync to the user's account? The design keeps them in page state only.
4. "Alerts for My names" and "Play digest" are buttons without a defined back end. What should they do?
