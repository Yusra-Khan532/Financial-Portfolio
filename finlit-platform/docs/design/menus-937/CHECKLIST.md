# Task #937 checklist (Step 0, word for word) and evidence

Top menu and side menu, UI/UX rework (computer, tablet, phone), light and dark: developer pack 26 Dec (Pranjal Jain). The pack's texts are in this folder. The
running preview, the patches, the screenshots and the test scripts stay in the zip on the workspace task.

Status: `[x]` proven, evidence on the line; `[~]` partly, the line says what is left; `[ ]` not yet.

Method: the pack's four patches went on `main` 07213d49 without a conflict. The build **exactly as in the pack** was compared with the approved preview first;
then one later decision of the owner was applied (see "One change to the pack") and the comparison run again.

## A. The task's checklist

1. [x] Read 00_START_HERE.md; code/apply.sh says every patch is in: "in:" for patches 1, 2, 3 and 4.
2. [~] Page tests pass, and the full server tests pass: page tests 1,257 files, 11,126 passed, 0 failed (1 skipped, the one `main` skips), on the pack as given and again on the final code. Server: `test_auth.py` 52 passed and the 30 other files that touch preferences or the menus 389 passed; the full server suite runs in the pull request's checks.
3. [x] tests/run_all.sh ends with ALL PASSED: its parts were run side by side. Comparison 198 states, 0 with differences; use 37, touch 25, layout: top 1,146, side 1,038, landing 46, phone 176; 0 failed. For the three small side-menu sizes the script's wait for the cookie banner's "Decline" was made longer (1.5 s to 8 s; the opening logo is still over the page at 1.5 s); no check was changed.
4. [x] Top menu: seven names equally clear, one straight green line under the current one, no yellow, no glow: comparison; screenshots light and dark.
5. [x] Top menu: one panel glides from menu to menu; crossing a name on the way into it changes nothing: `tests/use.py`, `header553.test.tsx`.
6. [x] Every row has its icon, name and (i); no explanation is written out anywhere: `tests/touch.py` (every row, all seven readers).
7. [x] Side menu on: no menu names in the bar, search in the middle, menu docked to the bar and to the foot of the window: `tests/layout.py s`.
8. [x] Side menu: Find a page filters in place; folded items open their pages, also after scrolling the menu: `tests/use.py`, `menus1226.test.tsx`.
9. [x] 1366 x 768 laptop: the page has enough room beside the open side menu, icons sharp: `tests/layout.py s` at 1366 x 768; screenshot.
10. [x] Plans menu: each plan its own icon, the diamond on Platinum only, no price shown: `menus1226.test.tsx`; screenshot.
11. [x] Visitor: Sign in, Start free, crowns on Gold pages, can move the menu to the side and back: `tests/use.py`, `tests/touch.py`.
12. [x] Free, Mutual Fund + ETF, Equity Portfolio, Gold and Platinum members each see what 01_spec.md section 11 says: `tests/touch.py` on the sample server's readers. To be looked at once signed in on the live site.
13. [~] Pins: pinned on one device, shown on a second; the ninth is refused with a message: the server keeps and returns them (`test_auth.py`), the page saves and shows them and refuses the ninth (`menus1226.test.tsx`). Two real devices: after the release.
14. [~] Administrator: View the site as Gold shows a Gold member's menus; System controls opens: the administrator's rows compared with the preview. On the live site: needs an administrator's sign-in.
15. [x] Dark mode: every name bright white, panels clearly lighter than the page, green keyboard ring: comparison in dark, contrast test in `menus1226.test.tsx`; screenshots.
16. [ ] Real iPhone and real Android phone: bar, bottom bar and menu; the Back button closes the menu and stays on the page. (In Chrome's phone view Back closes the menu and stays, light and dark; that is not a real phone.)
17. [ ] Safari on a Mac: panel hangs from the bar with no gap, the glide is smooth.
18. [~] Members keep the menu place they had chosen before the release: the saved `navPosition` and `navV` are read as before (`tests/layout.py s` starts from a saved side menu). One real member: after the release.
19. [ ] After release: READERS=visitor TARGET=https://finlitventures.com python3 tests/layout.py says 0 failed.
20. [ ] 06_acceptance_checklist.md ticked: what is left is 13, 14 and 16 to 19.

## B. One change to the pack

**Services is not in the menus.** The owner, 27 Dec 2026 (task #660, point H), after the pack was made: "Hide finlitventures.com/services until the legal adviser has
read it. [...] Leave it out of the #937 menus too, when that pack is installed." So its row is left out of `lib/nav.ts`, and with it of the top menu's More, the side
menu, the phone's menu and Find a page. After that change the comparison with the preview differs in that one row only. The rest of point H (the redirect, the footer link, the
sitemap) stays with #660 and is not touched here. The line to bring it back is in `lib/nav.ts`.

## C. Not changed, on purpose

- The three questions in `09_waiting_for_the_owner.md` (the crown for one-area plans, Pricing on the landing page, new tour videos): as in the preview, no answer yet.
- No upgrade beyond the pack: the goal is "exactly like the approved preview".

## D. Seen on the way, not touched

- Until a reader answers the cookie question, its banner lies over the last one or two items of the folded side menu in low windows (for example 861 x 700). It is gone after one click.
