# 03 · Colours and styles

Measured values for every part are in `03b_computed_styles.md`. The names and values of the colours are in `design_tokens.css`. **All of it is in the patch; this page says why, so nobody undoes it.**

## Rules
1. **Raw colours live in one file**, `styles/ui-tokens.css`, under names that start with `--ui-`. The bar's own small set sits on the bar's own elements in `flh.css`, not on the page. Both are checked by the site's tests.
2. **Ink for every name.** No menu name is greyed, in either theme. "You are here" is told by green, weight and a line.
3. **Green has four jobs**: you are here, the row in hand, a link, the one main button. **Gold has three**: the Gold plan's crown, the arc in FinLit's own mark, the dot for a new word. **Red has one**: a count of something new.
4. **No glow, no gradient, no box behind an icon or a name.** Hover changes a colour, nothing else moves except the row's icon, which grows by a tenth.
5. **One pair of heights**: everything in the bar is 40 px high in a 64 px bar. A row is 40 px, a page inside the open side menu 32 px, a phone row 48 px.

## Colour
| Job | Light | Dark |
|---|---|---|
| Bar and side menu | #f7f3ea | #0d1b15 |
| Panel, flyout, phone's bottom bar | #fcfaf5 | #1b3127 |
| Name | #1c1a15 | #fbf9f3 |
| Quieter words (search, plan name, foot) | #4a463b | #dbe5df |
| Key hint, small print | #665f50 | #bfcdc5 |
| Green: here, in hand, links, main button | #1f6b49 | #8eddb2 |
| Words on the green button | #ffffff | #0d1b15 |
| Search field and tray | #efe9da | #1f372c |
| Hairline | #e1d8c5 | #2d4f40 |
| Dot for a new word | #c9a24e | #d4b26a |
| Count | #b3261e | #c62f35 |

**Contrast** (WCAG asks for 4.5 to 1 for words):

| | Light | Dark |
|---|---|---|
| Name on the bar | 15.7 | 16.8 |
| Name on a panel | 16.7 | 13.2 |
| Quieter words on the bar, on the search field | 8.5, 7.8 | 13.7, 9.9 |
| Key hint | 5.2 | 7.8 |
| Green name on a panel | 6.2 | 8.7 |
| Words on the green button | 6.4 | 11.1 |
| Count on red | 6.5 | 5.4 |

The (i) uses the site's own ring and ink (task #508).

In the dark theme a panel is clearly lighter than the page behind it, and its lines are lighter again. An (i) explanation is always the other theme's sheet, so it never melts into the panel.

## Type
| Part | Font |
|---|---|
| Names, rows, buttons | Inter 14/20, 500; where you are 600 |
| Headings in a panel, block names in the side menu | Source Serif 4, 16/22, 600 |
| A page inside an open section | Inter 13/20, 500 |
| Folded side menu | Inter 13/16, 500; windows under 768 px high 12/14 |
| Marks: New, Your plan, prices | Inter 13/18, 600, figures of equal width |
| Explanation behind the (i) | Inter 13/18, 400 |
| Phone | rows 16 px, bottom bar 12/14 |

## Spacing
- Panel: 24 px above, 28 px at the sides, 22 px below. Columns 44 px apart. A heading has a hairline 10 px under it, the first row 8 px below that.
- Row: icon 24 px, 8 px, name, 6 px, mark; the (i) at the right edge.
- Between two groups in one column 24 px.
- Flyout: 18 px above, 24 px at the sides, 16 px below.
- Corners: panels 18 px at the free corners only, controls 12 px. A side that touches the bar or the window's edge is straight and has no line.

## Icons (`icons/`, `components/nav/pageIcons.tsx`)
- One drawing for each page, section and plan, 24 px in a 24 grid, solid shapes in tints of one green. No outline drawings, no gradient. The same thing keeps its drawing: ETFs and ETF portfolio share the basket, Markets and Markets today the candles.
- Edges sit on whole pixels; that is why they are sharp. **Do not scale them**: a different size needs a different drawing.
- The colours are the tokens `--ui-fi-*`, one set for each theme, so one drawing serves both.
- Only the crown (Gold) and the diamond (Platinum) carry their metal's colour.
- To add a page: add its drawing to `PAGE_ICON` in `pageIcons.tsx`. A test fails if a page in the menus has none.

## Motion
| What | Time |
|---|---|
| Panel opens | 180 ms, 6 px down |
| Panel glides and grows to the next menu, the line slides | 280 ms, `cubic-bezier(.3, .7, .2, 1)` |
| New panel's words | fade 220 ms |
| Colour on hover | 160 ms |
| Flyout, menu button's list | 200 ms |
| Veil over the page | 240 ms |
| "Less motion" set in the system | none of it |

## Layers, from the bottom
page → bar (40) → its panels → phone's bottom bar (50) → phone's menu (320) → side menu's list over the page, flyouts → (i) explanation. The Feedback tab is hidden while a menu is open.
