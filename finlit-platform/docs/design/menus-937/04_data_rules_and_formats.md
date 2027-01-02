# 04 · Data rules and formats

## One list
`src/lib/nav.ts` holds every page once: name, address, the (i) text, whether it is FinLit's own model, whether the Gold plan opens it, and the day it was added. `HEADER_MENUS` puts them in the seven menus. `src/lib/navMenu.ts` puts **the same objects** in the side menu's sections. To rename or add a page, change `nav.ts` only.

Two names differ on purpose, because the room differs: the top menu and the folded side menu say **MF & ETF**, the open side menu says **Mutual funds & ETFs**. Never plain "Funds" (task #544). The folded Results section reads **Results** on /results and **IPO** on /ipo (task #710).

## What is saved, and where
| What | Where | Rule |
|---|---|---|
| Where the menu sits | `finlit-prefs-v1` → `navPosition` `top` or `side`, with `navV: 2` | in the browser for everyone, and in the account for a member. Default `top`. As today |
| Pinned pages | `finlit-prefs-v1` → `navPins` | **new**. Addresses inside the site, in the order pinned, at most 8. Pattern `^/[a-z0-9/#-]{1,60}$`, the same in the page and on the server. Shown to members only |
| Side menu open or folded | `fl.nav.allPages` | in the browser. Nothing saved yet: open from 1,440 px |
| Sections opened by hand | `fl.nav.openSections` | for this visit only |
| Last companies opened | `finlit.recent-visits` | in the browser, as today. The menu shows the latest three that are not the one on screen |
| Theme | `finlit-theme` | as today |

An address in `navPins` that is no longer in the menus is not drawn and does no harm.

## Marks
| Mark | When |
|---|---|
| **New** | 14 days from the page's `added` day in `nav.ts`, then it goes by itself |
| Count on Alerts | unread alerts of the member; over 99 "99+". On the bell: over 9 "9+" |
| Red dot on My portfolio (folded or closed) | the member has unread alerts |
| Gold crown | the page needs the Gold plan **and** the reader is a visitor or on the Free plan |
| FinLit mark | the page shows FinLit's own model (`model: true`) |
| Gold dot on Word of the Day | today's word is not opened yet |

A row shows at most one of the crown and the count, because Alerts is open to everyone.

## Plans menu
The rows come from the plan data (`src/landing/goliveData.js`), loaded when the menu is about to open for the first time. Nothing about the plans is written into the menu.

| `SHOW_PRICES` | At the right of a row | Behind the (i) |
|---|---|---|
| `false` (today) | nothing | "Launching soon · N of T tools" and the plan's line |
| `true` | the monthly price | the yearly price + GST |

The reader's own plan reads **Your plan**. Each plan has its own icon: Free a sprout, Gold a crown, Platinum a diamond, Mutual Fund + ETF a pie, Equity Portfolio bars, both together the two combined. **The diamond is Platinum's only.**

## Formats
- Alerts: "3 new". Plans: "Gold plan". No page name is cut anywhere; the tests check it.
- The key hint is ⌘K on a Mac and Ctrl K elsewhere.
