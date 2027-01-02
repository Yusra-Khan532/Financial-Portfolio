# 05 · Faults on the live site today, and the fix in the patch

| # | On the live site | In the patch |
|---|---|---|
| 1 | With the side menu on, the bar still shows its own seven menus: two menus at once, with different names and a different order | one menu on screen at a time, one list behind both |
| 2 | A yellow glow under the open menu's name, on a rounded box, so its line curls up at the ends | a straight 2 px line on the bar's own edge that slides from name to name |
| 3 | Every panel is a separate rounded box that closes and opens again from menu to menu; the small buttons stand loose at the right of the bar | one sheet that hangs from the bar's edge and glides from menu to menu; the small buttons stand in one tray |
| 4 | Explanations written out in the panel's foot | behind an (i) on every row, as on the pages |
| 5 | The side menu is a box that ends above the page's disclaimer and questions | docked to the bar and the window's edge, full height |
| 6 | "Find a page" in the side menu opens the big search | filters the menu in place |
| 7 | A visitor could not move the menu at all | both menus have the switch, for everyone |
| 8 | Raise a Query is missing from the top menu | in More |
| 9 | The (i) opened by hover and then closed on the click meant to open it | a click keeps it open; a second click closes it |
| 10 | In the top menu a page has a thin 16 px line icon on a cream tile; in the side menu the same page has none | one family of solid icons, one drawing for each page, 24 px, the same in every menu |
| 11 | Dark theme: grey names on a dark sheet that is hardly lighter than the page | near-white names, a lighter sheet, clearer lines |
| 12 | Dark theme: the keyboard's ring is yellow | the menus' own green |
| 13 | The Feedback tab lies over an open menu | hidden while a menu is open |
| 14 | In the open side menu a tall fade greys the last name, so it looks switched off | a short fade, and an arrow that takes you to the rest |
| 15 | Folded menu: after scrolling it with the wheel, the item under a still pointer does not open | the next move counts as arriving on it |

Found on the way, outside the menus, and fixed because they show beside them:

| # | On the live site | In the patch |
|---|---|---|
| 16 | Dark theme: the "Laggard" and "Leader" chips are light boxes | dark chips with light words (`leadership.css`, colours in `ui-tokens.css`) |
| 17 | An extra box round "Add to watchlist" and other lists that open | `reader-level.css` names its own box only (patch 4; also in task #930) |
