# Top menu and side menu · developer pack · 26 Dec 2026

**Goal: after the update the live site's menus look and behave exactly like the approved preview**, for every reader, at every width, in light and dark. Only the reader's own data (alerts, recent companies, pins, plan) differs.

- What it covers: the bar at the top of every page, its seven menus, the side menu (open, folded, and the menu button's list in narrow windows), the account menu, the phone's bar, bottom bar and full-screen menu.
- Preview: open `reference/preview/index.html` in Chrome. It needs no internet. The bar on top of the preview switches the menu's place, the reader (visitor, Free, Mutual Fund + ETF, Equity Portfolio, Gold, Platinum, administrator), the theme and the page.
- Written against `main` at 6cb245d56, the newest on 26 Dec 2026: the patches fit and the build matches the preview with 0 differences.

## Nothing has to be rebuilt by eye
The preview was made from the site's own code, so the pack holds **ready patches**, not a drawing to copy.

1. Make a branch from `main`.
2. `bash code/apply.sh /path/to/the/repository`. It first checks that everything fits, then puts it in. Nothing is committed.
3. In `finlit-platform/frontend`: `npm ci && npm test && npm run build`. In `finlit-platform/backend`: `python -m pytest`.
4. `bash tests/run_all.sh <…>/frontend/dist`. The comparison with the preview must say **0 with differences**, every other check **0 failed**.
5. Put it on a test address and go through `06_acceptance_checklist.md` with a real phone in hand.
6. Release server and pages together. If they cannot go at the same moment, **server first**: the old page keeps working with the new server. With the pages first, a member's pins would be lost at the next visit, because the old server does not keep them.

If `main` has moved and a patch does not fit, use `git apply --3way` and solve the few lines by hand; `code/files.md` says what each file is for.

## The company report pack (task #930)
The two packs can go in **in either order**; both orders were tried. They share one small fix in `reader-level.css`, so it sits in a patch of its own (`4_only_without_task_930.patch`), and `apply.sh` puts it in only when #930 has not brought it.

## What is in the pack
| File | What |
|---|---|
| `01_spec.md` | each part of the menus: what is shown, how it behaves, every state, and the file that draws it |
| `02_texts.md` | every menu, row, (i) text, message and label |
| `03_colours_and_styles.md`, `03b_computed_styles.md`, `design_tokens.css` | type, spacing, colour and motion, with measured values |
| `04_data_rules_and_formats.md` | what is saved and where, pins, "New", counts, plans, who sees which mark |
| `05_live_faults_and_fixes.md` | what is wrong on the live site today, and the fix in the patch |
| `06_acceptance_checklist.md` | what must be true before Done |
| `07_back_end.md` | the one server change |
| `08_earlier_decisions_changed.md` | rules of earlier tasks that this work replaces, so nobody puts them back |
| `09_waiting_for_the_owner.md` | three small questions, each with the one line to change |
| `code/` | the patches, `apply.sh`, and a list of the files with the reason for each |
| `icons/` | the icon family: one sheet to look at, and every drawing as an SVG |
| `screenshots/` | every menu on a computer in light and dark, two laptop sizes, the phone, and what each reader sees |
| `reference/preview/`, `reference/source/` | the preview, and what builds it again from the patched code |
| `tests/` | the checks, ready to run |

## Order of work
1. Server patch, its test.
2. Page patch, its tests, the comparison with the preview.
3. Test address: checks, then the checklist with a real iPhone and a real Android phone, and Safari on a Mac. **Those three were not available here; everything else in the list was tried in Chrome.**
4. Release. On the live site straight after: `READERS=visitor TARGET=https://finlitventures.com python3 tests/layout.py`.

## On the day
- Keep the commit before this one ready, so going back is one step. Going back is safe for the data: the old page ignores the saved pins.
- If a check fails, go back, fix, release again. Do not patch by eye on the live site.
- Members keep the place they chose for the menu. Nobody's menu moves by itself.

## Must not change
Addresses of the pages, what each plan opens, saved watchlists, alerts and screens, the names of the pages, the order of the pages inside a menu.

## Please do not
- write a line of explanation under a row or a heading: it belongs behind the (i);
- show two menus at once;
- add a glow, a shadow that follows the cursor, a box behind an icon, or a second green;
- change a name in one menu only: every menu reads the same list (`src/lib/nav.ts`).
