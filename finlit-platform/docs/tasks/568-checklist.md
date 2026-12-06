# Task #568: Global Desk sources in the Markets menu

Source: the owner in chat on 7 Dec 2026, with a screenshot of the open Markets menu (Markets today, Market events & index, FII & DII flows,
India economy): "We want to put the global desk sources here in this market option."

| # | Requirement (the owner's words) | Evidence |
|---|---|---|
| 1 | "We want to put the global desk sources here" | `lib/nav.ts`: "Global Desk sources" (/world/sources, globe icon, its own one-line description) in the Markets group; before: `568-shots/before-desktop-light.png` (live, 4 rows, no link to /world/sources in any view); after: `after-desktop-*.png` |
| 2 | "in this market option" | the same group feeds the desktop Markets menu and the phone Menu's Markets section: `after-phone-*.png`; tests `nav.test.ts` (the group's five rows) and `menusJson553.test.ts` (task #568's own test: last row, address, icon, line, not Gold, New 7 to 21 Dec) |

Upgrades: "New" beside it for 14 days (the site's rule); as a Markets page, /world/sources now lights Markets in the header and the left rail and
shows the index strip like the group's other pages (`src-desktop-light.png`); decision D11 in docs/WORLD.md records the change (the World menu group
itself still comes with Part 6).

Checks: nav, header, landing and Sources page tests 233 files / 2,676 tests pass; tsc clean; lint 0 errors, 53 warnings (unchanged); 4 views without
sideways scroll.
