# 01 · Specification

Everything below is already in the patch. Files are under `finlit-platform/frontend/src/`. Exact words are in `02_texts.md`, exact measures in `03b_computed_styles.md`.

## 1. The idea in five lines
1. **One menu on screen at a time.** With the side menu on, the bar has no menu names. With the top menu on, there is no side menu.
2. **One list behind every menu** (`lib/nav.ts`): the same names, the same order, the same icons in the top menu, the side menu, the menu button's list and the phone.
3. **A row is an icon, a name, its marks and an (i).** What the page is for stays behind the (i).
4. **One sign for "you are here"**: green, bold, and a straight line. Nothing else is ever green at rest, except "New", links and the one main button.
5. **Everything is attached.** Panels hang from the bar's edge; the side menu is docked to the bar and to the window's left edge; small buttons stand in one tray.

## 2. Which menu shows at which width
| Window | Top menu chosen | Side menu chosen |
|---|---|---|
| Wide | seven names in the bar | side menu, search in the middle of the bar |
| Too narrow for the names | menu button at the left | side menu down to 861 px, then the menu button |
| 760 px and narrower | phone bar, bottom bar, full-screen menu | the same |

"Too narrow" is **1,120 px** for a member, **1,190 px** for a visitor (Sign in and Start free take room) and **1,275 px** for a visitor on the landing page (Pricing too).

The sign-in pages and the landing page always use the bar, never the side menu.

## 3. The bar (`components/header/SiteHeader.tsx`, `styles/flh.css`)
64 px high plus a 1 px line, always at the top of the window. From the left: logo, menu names, search, Ask FinLit AI, tray.

- **Menu names**: all in full ink, none greyed. The section you are in is bold with a 2 px green line on the bar's own edge. The bold word's room is always kept, so names never shift.
- **Search**: a field in the tint of the tray. Its words shorten with the room: the full sentence, then "Search", then the icon alone. The key hint goes first. With the side menu on it stands in the **middle of the window** (320 to 640 px wide). For a visitor in windows narrower than about 1,100 px there is no room for that: it moves a little to the left rather than get too small.
- **Ask FinLit AI**: a member's is the bar's one filled green button. A visitor's is an outline, because Start free is the filled one. At 1,330 px and narrower it says "AI".
- **Tray**: Word of the Day, theme, then alerts and account for a member, or Sign in for a visitor. A gold dot on Word of the Day until today's is opened. A red count on the bell, "9+" from ten.

## 4. The top menu (`components/header/Menus.tsx`)
**Opening**: rest on a name for 90 ms, or click it, or press Enter, Space or the down arrow. With a panel open, another name opens its own after 70 ms, so crossing a word on the way into the panel changes nothing. A click within 450 ms of an opening by hover does not close it.
**Closing**: 160 ms after the pointer leaves, a second click, Esc, choosing a page, scrolling the page, opening the search, opening the account menu. After Esc the menu does not open again until the pointer has left the name.
**The panel**: one sheet for all seven menus. It hangs from the bar's edge with no gap, and glides and grows from menu to menu instead of closing and opening. The page behind steps back a little (a light veil over it, 14% on the light theme, 34% on the dark one). It never leaves the window; if the window is too low it scrolls inside.
**The line** under the names slides to the open menu: ink while it shows an open menu, green under the section you are in.

| Menu | Layout |
|---|---|
| My portfolio | one column; with pins two: Your pages, Pinned |
| Research | four columns; under the first two, "Open a company": search by name and the last three companies opened |
| Markets | two columns, foot "Also see" |
| Results & news | one column |
| MF & ETF | one column |
| Plans | three columns: Full plans, Plans for one need, Choose a plan |
| More | three columns |

At 1,223 px and narrower Research drops its row icons so that all four columns keep their full names.

**The foot** appears only where it tells this reader something: what the model mark and the crown mean, See the plans, related pages, or Start free and Sign in for a visitor.

## 5. A row (`components/nav/Row.tsx`)
Icon 24 px, name, FinLit mark if it is FinLit's own model, then at the right "New", a count or the crown, then the (i).
- **Hover**: the name turns green and the icon grows by a tenth. No box, no glow.
- **Current page**: green, bold, a 2 px green line at the left.
- **Pin**: for a member, a pin takes the marks' place while the row is in hand; always visible on a touch screen. Up to eight. A message says what happened, with Undo.
- A row is a real link: middle click and "open in a new tab" work. Raise a Query opens its form; Use the side menu moves the menu.

## 6. The (i) (`components/nav/parts.tsx`, on the site's own `InfoButton`)
Opens when pointed at, tapped, or reached by keyboard; closes 160 ms after the pointer leaves, on a second click, on Esc, or when anything scrolls. **Esc closes the (i) first and leaves the menu open.** One at a time. It opens at the right, level with its row: beside the (i) in the top menu, just outside the menu's edge in the side menu, and at the left if there is no room. Its sheet is dark on the light theme and light on the dark theme.

## 7. The side menu (`components/nav/SideNav.tsx`, `styles/nav43.css`)
Docked under the bar and to the left edge, down to the foot of the window. It scrolls inside. The page, its disclaimer and its questions all stand in the column beside it, so the menu never ends above them.

**Open**, 328 px (300 px on windows up to 1,679 px):
- at the top **Find a page**: filters in place, names that start with the word first, Enter opens the first, Esc clears; and the button that folds the menu;
- then Pinned (if any), Dashboard, and the sections in blocks. The current page's section is open. A click opens or closes a section; several can be open; it is remembered for the visit;
- at the foot **Use the top menu**, and a round arrow while there is more below: it takes you to the end;
- from 1,280 px it stays open from page to page. Below that it lies over the page and closes after a pick, Esc or a click outside.

**Folded**, 84 px: an icon and a word for each section. Pointing at one (110 ms) or clicking opens its pages beside it, 340 px wide, flush with the menu's edge and level with the item. With one open, the next opens at once. It closes 150 ms after the pointer leaves, on Esc, on a click outside, or when the page scrolls. Low windows make the items lower (58, 54, 50, 46 px); **the icons always keep 24 px**.

**First visit**: open from 1,440 px, folded below. After that the reader's own choice holds.

## 8. The menu button's list
The side menu's own open list, over the page, with Find a page ready for typing. Closes on Esc, on a click outside or on a pick, and gives the focus back to the button.

## 9. The account menu (`components/nav/Account.tsx`)
Name and plan (with the plan's icon), Account and plan, Settings, Trading Lab for those who have it, **Where the menu sits** as two small pictures (Top menu, Side menu), for administrators View the site as…, System controls and Admin console, and Sign out. A visitor moves the menu with "Use the side menu" in More and "Use the top menu" in the side menu.

## 10. The phone (`PhoneMenu.tsx`, `BottomBar.tsx`), 760 px and narrower
- **Bar**, 56 px: logo, tray (Word of the Day, AI, search, and the bell for a member), and Start free for a visitor.
- **Bottom bar**: Home, Research, Markets, Portfolio, Menu. The current one is green with a line at the top.
- **Menu**: the whole screen. Search, pinned pages, the seven sections (one open at a time, the current one first), the member's line, then the settings, then Sign out. A visitor's Sign in and Start free stay at the foot while the list scrolls. The phone's Back button closes the menu and stays on the page.
- Rows are 48 px high, every button at least 38 px. A row has no (i) on the phone, as on the live site. Pages are pinned on a computer or a tablet; the phone shows the pins.

## 11. What each reader sees
| | Visitor | Free | Mutual Fund + ETF, Equity Portfolio | Gold | Platinum | Administrator |
|---|---|---|---|---|---|---|
| Gold crown on Gold pages | yes | yes | no | no | no | no |
| "See the plans" in the foot | yes | yes | no | no | no | no |
| Alerts bell and count | no | yes | yes | yes | yes | yes |
| Pins | no | yes | yes | yes | yes | yes |
| Main button of the bar | Start free | Ask FinLit AI | Ask FinLit AI | Ask FinLit AI | Ask FinLit AI | Ask FinLit AI |
| "Your plan" in Plans | – | Free | its own | Gold | Platinum | Platinum |
| My portfolio | the same rows, and Start free, Sign in | all | all | all | all | all |

"Administrator" is shown here with the Platinum plan; the crown and "Your plan" follow the plan the administrator has, or the one chosen in View the site as….

Until the session check has answered, the bar keeps the room of the visitor's buttons and shows nothing that could flip.

## 12. Keyboard and screen readers
- Tab reaches every name, button, row, pin and (i). In a panel the arrows move by row and column, Home and End to the first and last.
- Every ring is the menus' own green, 2 px, in both themes.
- An opened menu says it is open, the current section and page are announced, "3 new" is spoken with the bell, the crown says "Gold plan".
- With "less motion" set in the system nothing slides, glides or grows.
