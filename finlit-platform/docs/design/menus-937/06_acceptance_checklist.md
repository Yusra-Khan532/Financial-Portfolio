# 06 · Acceptance checklist

Tick only what you have seen. Open Reliance's company report unless a line says otherwise. Do it as a visitor, a Free member, a Gold member and an administrator, in light and dark.

**Before release**
- [ ] Server tests and page tests pass
- [ ] `tests/run_all.sh` ends with ALL PASSED: comparison 0 with differences, the others 0 failed
- [ ] The test address shows the same as `screenshots/`

**Top menu**
- [ ] Seven names, all equally clear; the section you are in is bold with a straight green line on the bar's edge
- [ ] No yellow, no glow, no box when the pointer passes over a name
- [ ] Moving from name to name, one sheet glides; crossing a name on the way into the open panel changes nothing
- [ ] A row is an icon, a name, marks and an (i). No line of explanation anywhere
- [ ] The (i) opens on hover and stays on a click; Esc closes it first, then the menu
- [ ] Research at 1,440, 1,366 and 1,200 px: no name is cut
- [ ] Plans: every plan has its own icon, only Platinum has the diamond, no price is shown
- [ ] More: Raise a Query opens its form; Use the side menu moves the menu; Undo brings it back

**Side menu**
- [ ] With it on, the bar has no menu names, and the search stands in the middle
- [ ] It touches the bar and the window's left edge and reaches the foot of the window; it is still there beside the disclaimer and the questions at the end of the page
- [ ] Find a page: "fund", "chart", a word that does not exist
- [ ] Folded: every section's pages open beside it; after scrolling the menu with the wheel too
- [ ] 1,366 × 768: the page has enough room; nothing is squeezed
- [ ] The last name is as clear as the first; the arrow at the foot goes to the end
- [ ] On /results the folded name reads Results, on /ipo IPO
- [ ] Narrow window (1,100 px): the open menu lies over the page and closes after a pick

**Readers**
- [ ] Visitor: Sign in and Start free; crowns on the Gold pages; My portfolio offers Start free; no pins
- [ ] Free: crowns, and See the plans in the foot
- [ ] Gold and Platinum: no crown, no See the plans; "Your plan" on their own row
- [ ] Pin a page, reload, sign in on a second device: the pin is there. A ninth pin is refused with a message
- [ ] Administrator: View the site as… Gold shows a Gold member's menus; System controls opens

**Phone, on a real iPhone and a real Android phone**
- [ ] Bar, bottom bar and menu, light and dark; nothing under the notch or the home line
- [ ] Menu opens at the current section; the Back button closes it and stays on the page
- [ ] A visitor's Sign in and Start free stay at the foot while the list scrolls
- [ ] 360 px wide: nothing past the edge

**Safari on a Mac**
- [ ] The panel hangs from the bar with no gap or line between them; the glide is smooth
- [ ] The search is in the middle with the side menu on; the key hint says ⌘K

**Keyboard**
- [ ] Tab, Enter, arrows, Esc through one menu, one flyout and Find a page; the ring is green in both themes

**On the live site, straight after**
- [ ] `READERS=visitor TARGET=https://finlitventures.com python3 tests/layout.py` says 0 failed
- [ ] One member with a saved side menu still has it
