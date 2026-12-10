# UI audit: what was checked and fixed

Reviewed on 7 December 2026, as a senior UI/UX pass before developer handoff. Every page (blog home, four articles, four PDF views, four PDFs) was rendered in Chromium at 1440, 768 and 390px. The browser measured every visible element, then each page was looked at by eye.

## Result

| Check | Before | After |
|---|---|---|
| Left edges of logo, headings, cards, footer, legal line | Logo at 28px while content at 124px (1440); legal line 24px off | All on one edge: 100px (1440), 24px (768), 16px (390) |
| Font sizes in use (article page) | 26 different sizes, including 9.66px, 13.5px, 14.04px, 15.3px, 16.56px | 10 sizes, all on the type scale (12, 14, 16, 18, 20, 24, 32, 40, 56, 64) |
| Font sizes in use (blog home) | 11, including 13px and 15px off-scale | 9, all on the scale |
| Corner radii | 11 values (3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 999) | 6 tokens (4, 8, 12, 16, 24, pill) |
| Button and input heights | 8 values (24 to 50px) | 44px everywhere, 36px for secondary controls |
| Header nav tap targets | 17–24px tall | 44px |
| Horizontal scroll on a 390px phone | Blog home was 466px wide (hero illustration overflowed) | None at any width |
| Phone header | Nav wrapped onto three lines | Menu button with a full-width panel (Esc closes) |
| Phone article | Contents and word list pushed the article ~900px down | Collapsible "On this page" at the top; words stay highlighted inline |
| Phone action bar | Buttons wrapped unevenly | Two clean rows: Listen, then PDF / Copy link / text size |
| Phone key figures | Three tall boxes stacked | Compact rows (figure left, label right) |
| Byline | Separator dots wrapped onto their own line | Name above one meta line |
| Inline styles in templates | 25 one-off `style=""` attributes | 0; everything uses classes and tokens |
| Text size (A−/A+) | Scaled every element by em, creating fractional sizes | Scales only paragraphs and lists; everything else stays on the scale |
| Colour contrast | Not checked | All text pairs pass WCAG AA (lowest: 5.45:1) |
| PDF type sizes | 15 different sizes | 7 (7, 8, 9, 10.5, 12, 16, 24pt) |
| PDF page breaks | Headings stranded at page bottoms; paragraphs jumped whole, leaving gaps; one PDF had a page holding only the disclaimer | Headings stay with their text; paragraphs split at a word with at least two lines each side; every PDF is 4 full pages |
| PDF links | Working | Still working: 24–37 live links per PDF, checked in the files |
| Console errors | None | None |

## Kept on purpose

- Category chips scroll sideways on phones rather than wrapping onto four lines.
- The article reading column stays at 720px with space to its right on wide screens; longer lines are harder to read.
- Inline text links (breadcrumb, "7 sources", sources list) are smaller than 44px; they sit in running text, as WCAG allows.
- The "FINLIT BLOG" eyebrow and hero stack labels stay in capitals because the live site uses them.
