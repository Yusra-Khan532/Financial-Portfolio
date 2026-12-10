# Task #594: the blog handoff (Chinmay, 7 Dec 2026), checklist

Task text: "add this in blog section" with FinLit-Blog-Developer-Handoff.zip. Each line below is copied from the handoff's DEVELOPER_PROMPT.md (GOAL, STEPS, RULES, DONE WHEN) and docs/QA_CHECKLIST.md, word for word; one requirement per line.


## Brief: GOAL
1. [done (pre-merge): /blog and /blog/<slug> inside the site's own header and footer; /blog/ and /blog/<slug>/ open the same pages (the site's addresses have no trailing slash; canonical has none)] Serve the blog at /blog/ and /blog/<slug>/ on finlitventures.com, using the site's own header and footer components, so that it is pixel-identical to docs/screenshots and passes docs/QA_CHECKLIST.md.

## Brief: STEPS
2. [done: DESIGN_SPEC read; the handoff's build served with python3 -m http.server and compared side by side] Read docs/DESIGN_SPEC.md and open the HTML files in a browser first. Run a local server from this folder (python3 -m http.server) so the root-relative paths work.
3. [done: route b (the site is a React app), decided without a meeting per the house rule] Decide the integration route with the team:
4. [not taken: route b chosen instead] a) Static: copy assets/ and blog/ to the web root as they are. Fastest; replace only the header and footer markup.
5. [done: build.py's data -> content/blog594/articles.json + glossary.json + one HTML file per article (same structure, classes blg-<name>); blog.css ported as is under .blg; blog.js ported to lib/blog594Page.ts, blog pages only] b) Framework (Next.js, Astro, Remix, etc.): turn the pages into templates. Put the article data from build.py (ARTICLES, SRC, GLOSS, TOOLS) into the CMS or into content files (MDX, JSON or a database). Render the same HTML structure and class names; import assets/blog.css as is; load assets/blog.js on blog pages only.
6. [done: the handoff's :root tokens kept as is under .blg; site names only where the value is the same (999px, 12px)] Keep the design tokens. Map the :root variables in assets/blog.css (or docs/tokens.json) into the site's theme. Do not introduce new font sizes, spacing, radii or control heights; use the nearest token.
7. [done: site header and footer; handoff copies dropped; reading bar under the header; container 1240 + 24px gutters] Header and footer: the blog copies the live site's header (nav, Ask FinLit AI, Sign in, Start free) and footer. If the site already renders these, use the site's components and delete the blog's copies, but keep the reading progress bar under the header on articles and keep the content container at 1240px + 24px gutters so the left edges line up.
8. [done: the site already loads Inter and Source Serif 4, so fonts.css is not used] Fonts: serve assets/fonts/ with long cache headers and preload inter-latin-400-normal.woff2. If the site already loads Inter and Source Serif 4, remove assets/fonts.css and use the site's.
9. [partly: title, description, canonical, OG, Twitter and the three JSON-LD blocks per article; one h1; articles added to the site's sitemap.xml (the site has one sitemap, no index); Search Console submission is the founder's step; pdf.html is not served at all] SEO: keep, per article, the <title>, meta description, canonical, Open Graph and Twitter tags, and the three JSON-LD blocks (Article or Report, BreadcrumbList, FAQPage). Keep one h1 per page. Add blog/sitemap.xml to the site sitemap index and submit it in Search Console. Keep pdf.html as noindex.
10. [partly: the handoff's four PDFs (content unchanged) at /blog/pdf/<slug>.pdf; pdfbuild.py kept for the next regeneration; not regenerated in this change] PDF download: the article's Download PDF button links to /assets/pdf/<slug>.pdf. Generate the PDFs at build or publish time by opening blog/<slug>/pdf.html in headless Chromium, waiting until <html data-paged> is set, then saving with page.pdf({ preferCSSPageSize: true, printBackground: true }). See render_pdfs() in pdfbuild.py. Links stay live in the PDF. If you use a CMS, regenerate the PDF whenever an article is published or updated.
11. [done: the handoff's 1200x630 share images at /blog/og/<slug>.png] Share images: regenerate assets/og/<slug>.png per article (og_image() in build.py shows the layout) or use the site's own image service at 1200x630.
12. [done: wired to /api/mail/subscribe (the 'Blog newsletter' list in the admin mail screen), inline check and lines kept] Newsletter: forms use action="#" and only show a message. Wire them to the email provider's API; keep the client-side check and the inline success and error lines.
13. [not done: the site has no event analytics (page counts only); open item] Analytics (suggested events): listen_start, listen_complete, pdf_download, copy_link, glossary_open (term), helpful_vote (yes/no), keep_reading_click (tab, slug), newsletter_submit, filter_change (category, type), search (query length only).
14. [done: the header is the site's own; every tool link (/prism, /research/stress-lab, /sectors, /screener, /funds, /funds/compare, /fund-score-screener, /glossary, /plans) answers 200 live] Check the header nav routes (/portfolio, /research, /markets, /results, /ai, /sign-in, /sign-up) against the real ones. Tool links (/prism, /research/stress-lab, /sectors, /screener, /funds, /funds/compare, /fund-score-screener, /glossary, /plans) come from the live site.

## Brief: RULES
15. [done: copy, figures, sources and disclaimer byte-for-byte from build.py] Do not change copy, figures, sources or the disclaimer. Every figure is cited; content changes go through the content team (docs/CONTENT_GUIDE.md).
16. [done: tested (no buy/sell/hold outside the disclaimer)] No buy, sell or hold language anywhere. FinLit Ventures is information and education only.
17. [done: 44px controls, gold focus ring, skip link, aria-selected/aria-pressed, pop-over focus, reduced motion (checked in Chromium)] Keep all accessibility behaviour: 44px controls, the focus ring, skip link, aria-selected and aria-pressed states, the pop-over's focus handling, reduced-motion support.
18. [partly: no new libraries; Lighthouse run after deploy] Keep the page fast: no new libraries for the blog. Target Lighthouse 90+ performance and 95+ accessibility, SEO and best practices.

## Brief: DONE WHEN
19. [after deploy] /blog/ and the four article URLs are live on staging and match docs/screenshots at 1440, 768 and 390px.
20. [see each QA line] Every item in docs/QA_CHECKLIST.md passes.
21. [done: 4 pages each, download as FinLit-<slug>.pdf; every link annotation listed and points at a live page] The four PDFs download from the articles, are 4 pages each, and every link in them works.
22. [founder step: Google's Rich Results Test (blocks checked by tests)] Rich Results Test shows Article/Report, BreadcrumbList and FAQPage with no errors for each article.

## QA: Layout and visual
23. [not met: the site header puts its logo 24px from the edge on every page, the content sits in the 1240px container; header is outside this task] Logo, page headings, cards, footer columns and the legal line start on the same left edge at every width.
24. [not met at 360px: 3px from the site header's Start free button (same on /about); the blog itself has none] No horizontal scroll at 360px (the category chips row may scroll on its own).
25. [done: 44px and 36px; the sidebar's glossary words (33px) and A-/A+ (42px) are the same size in the handoff's own build] Every button, input, tab, chip and nav link is 44px tall; secondary controls are 36px.
26. [done: computed sizes 12/14/16/18/20/24/32/40/56/64 only] Only the type sizes in `docs/DESIGN_SPEC.md` appear (check with the browser's computed styles).
27. [done: the site's Inter and Source Serif 4 (route b), no fallback flash] Fonts are Source Serif 4 (headlines) and Inter (everything else), loading from `/assets/fonts/`, with no flash of fallback fonts on a normal connection.
28. [done locally at 1440/768/390; live after deploy] The pages match `docs/screenshots/` at all three widths.

## QA: Header and navigation
29. [done: site menu opens, Esc closes, focus returns] Below 1100px the Menu button opens and closes the panel; Esc closes it and focus returns to the button.
30. [done on desktop (More > Insights & blog marked current); the phone menu keeps More collapsed (site header)] "Blog" shows as the current page in the header.
31. [done] The reading progress bar fills as the article scrolls.

## QA: Blog home
32. [done] Each category chip shows only its section; "All Articles" shows every section.
33. [done] "Everything / Articles / Reports & data" filters cards; the count updates.
34. [done] Search filters as you type; an unmatched word shows "Nothing matches that yet", and "Show all articles" resets everything.
35. [done] Filters survive a reload through the URL (`?cat=`, `?type=`, `?q=`).
36. [done] "See all …" opens that category.

## QA: Article
37. [done in Chromium (Chrome/Edge engine); Safari not available here] Listen free reads the article aloud in Chrome, Edge and Safari; Pause, Resume, the speed button (1×, 1.25×, 1.5×, 0.75×) and Stop work; leaving the page stops the voice.
38. [done (no-voice error line, tested)] In Firefox without a voice, the error line appears instead.
39. [done] Download PDF downloads `FinLit-<slug>.pdf`.
40. [done] Copy link copies the canonical URL (on phones it opens the share sheet).
41. [done] A− / A+ change paragraph size between 15 and 24px and the choice is remembered.
42. [done] Clicking a highlighted word opens its meaning; Esc, the × button or a click outside closes it; keyboard focus moves in and back.
43. [done] Clicking a word in the sidebar scrolls to it and opens its meaning.
44. [done] Every citation number jumps to the right source; every source link opens in a new tab.
45. [done] The contents list highlights the section in view (desktop); "On this page" opens on tablet and phone.
46. [done] The FAQ rows open and close.
47. [done] "Was this helpful?" swaps to a thank-you line.
48. [done] The Keep reading tabs switch with mouse and with the arrow keys.
49. [done (abc rejected inline; a real address lands on the list, tested)] The newsletter rejects "abc" with an inline message and accepts a real address (once it is wired to your email provider).

## QA: PDF
50. [done: 4 pages each, 'Page X of 4' present (handoff's PDFs)] Each PDF is 4 A4 pages with the cover on page 1, the header on pages 2–4 and the footer with "Page X of 4" on every page.
51. [handoff's PDFs unchanged] No page ends with a heading; no page starts with a stray word or footnote number.
52. [done: link annotations checked] Every link works: logo, "Open on FinLit", "Read online", footer link, citation numbers (jump to the sources), each source, both QR codes (scan with a phone) and the tool link.
53. [done: text extracts] Text is selectable and searchable.

## QA: SEO and sharing
54. [partly: one h1 each; titles 58-61 characters and one description 167 kept as the handoff wrote them (rule 15); flagged to Chinmay] Each article has one h1, a unique title under 60 characters and a description under 160.
55. [after deploy] The canonical URL matches the live URL.
56. [founder step] Google's Rich Results Test finds Article (or Report), BreadcrumbList and FAQPage with no errors.
57. [partly: og/twitter tags with the right image and title; real WhatsApp/LinkedIn previews after deploy] Sharing a link on WhatsApp and LinkedIn shows the right social image and title.
58. [partly: rss.xml served; Search Console is the founder's step] `blog/sitemap.xml` is submitted in Search Console; `blog/rss.xml` validates.
59. [n/a: pdf.html is not served] The PDF view (`pdf.html`) is `noindex`.

## QA: Accessibility
60. [done] Tab order runs top to bottom; every control shows the gold focus ring.
61. [done] "Skip to content" appears on the first Tab and works.
62. [partly: roles and states in the markup; no real screen reader here] VoiceOver or NVDA reads the chips and tabs as selected or not, the pop-over as a dialog, and the newsletter messages.
63. [done] With "reduce motion" on, the page doesn't smooth-scroll and cards don't lift.
64. [after deploy] Lighthouse accessibility score is 95 or more on both page types.

## QA: Content and compliance
65. [done: three source checks; one wording note on the gold article flagged to Chinmay] Every figure matches its cited source as of the date shown.
66. [done: every article and every PDF] The information-only disclaimer appears on every page and in every PDF.
67. [done] No buy, sell or hold recommendation anywhere.

## Standing rules
68. [done] Numbers correct and current, and every blank says why (each article figure checked against its source and FinLit's own data).
69. [open: lines that tell the reader what to do are kept (rule 15) and listed for the founder] Describe, never advise (no buy, sell, hold, target, "best"); lines that tell the reader what to do go to the founder (asked 10 Dec).
70. [done] The disclaimer stays (and the site's Disclaimer drop-down of tasks #593 / #627).
71. [done: free to read] Silver and Gold see what their plan allows (the blog is free to read).
72. [done] Desktop and phone, light and dark.
73. [done] No job is stopped or weakened.
