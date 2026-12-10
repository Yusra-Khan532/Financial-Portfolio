# Developer brief (paste this to the developer or to an AI coding assistant)

Copy everything inside the box below. It is written to work on its own.

```text
You are integrating the FinLit Ventures blog into finlitventures.com. The finished design is in this folder as working static HTML, CSS and JS. Your job is to move it into the site's codebase without changing how it looks or behaves.

WHAT IS IN THE FOLDER
- blog/index.html: the blog home (hero, category chips, type switch, search, Latest, one section per category, newsletter).
- blog/<slug>/index.html: four full articles. blog/<slug>/pdf.html: the A4 PDF layout of each article.
- assets/blog.css: all web styles, built on design tokens in :root. assets/pdf.css: the PDF layout.
- assets/blog.js: menu, reading progress, Listen (Web Speech API), PDF download, copy link, text size, word pop-overs, contents highlight, Keep reading tabs, filters, newsletter checks. No libraries.
- assets/pdf.js: lays an article out on A4 pages (cover, running header and footer, page numbers, splitting rules).
- assets/fonts/ (Inter and Source Serif 4, self-hosted), assets/img/ (logos, favicon), assets/og/ (1200x630 share images), assets/pdf/ (finished PDFs).
- blog/sitemap.xml, blog/rss.xml.
- build.py + pdfbuild.py: the article data (text, sources, glossary, FAQs, SEO fields) and the generator for every page, PDF and share image.
- docs/DESIGN_SPEC.md (every token and component), docs/tokens.json, docs/QA_CHECKLIST.md, docs/UI_AUDIT.md, docs/CONTENT_GUIDE.md, docs/screenshots/ (1440, 768 and 390px, plus states).

GOAL
Serve the blog at /blog/ and /blog/<slug>/ on finlitventures.com, using the site's own header and footer components, so that it is pixel-identical to docs/screenshots and passes docs/QA_CHECKLIST.md.

STEPS
1. Read docs/DESIGN_SPEC.md and open the HTML files in a browser first. Run a local server from this folder (python3 -m http.server) so the root-relative paths work.
2. Decide the integration route with the team:
   a) Static: copy assets/ and blog/ to the web root as they are. Fastest; replace only the header and footer markup.
   b) Framework (Next.js, Astro, Remix, etc.): turn the pages into templates. Put the article data from build.py (ARTICLES, SRC, GLOSS, TOOLS) into the CMS or into content files (MDX, JSON or a database). Render the same HTML structure and class names; import assets/blog.css as is; load assets/blog.js on blog pages only.
3. Keep the design tokens. Map the :root variables in assets/blog.css (or docs/tokens.json) into the site's theme. Do not introduce new font sizes, spacing, radii or control heights; use the nearest token.
4. Header and footer: the blog copies the live site's header (nav, Ask FinLit AI, Sign in, Start free) and footer. If the site already renders these, use the site's components and delete the blog's copies, but keep the reading progress bar under the header on articles and keep the content container at 1240px + 24px gutters so the left edges line up.
5. Fonts: serve assets/fonts/ with long cache headers and preload inter-latin-400-normal.woff2. If the site already loads Inter and Source Serif 4, remove assets/fonts.css and use the site's.
6. SEO: keep, per article, the <title>, meta description, canonical, Open Graph and Twitter tags, and the three JSON-LD blocks (Article or Report, BreadcrumbList, FAQPage). Keep one h1 per page. Add blog/sitemap.xml to the site sitemap index and submit it in Search Console. Keep pdf.html as noindex.
7. PDF download: the article's Download PDF button links to /assets/pdf/<slug>.pdf. Generate the PDFs at build or publish time by opening blog/<slug>/pdf.html in headless Chromium, waiting until <html data-paged> is set, then saving with page.pdf({ preferCSSPageSize: true, printBackground: true }). See render_pdfs() in pdfbuild.py. Links stay live in the PDF. If you use a CMS, regenerate the PDF whenever an article is published or updated.
8. Share images: regenerate assets/og/<slug>.png per article (og_image() in build.py shows the layout) or use the site's own image service at 1200x630.
9. Newsletter: forms use action="#" and only show a message. Wire them to the email provider's API; keep the client-side check and the inline success and error lines.
10. Analytics (suggested events): listen_start, listen_complete, pdf_download, copy_link, glossary_open (term), helpful_vote (yes/no), keep_reading_click (tab, slug), newsletter_submit, filter_change (category, type), search (query length only).
11. Check the header nav routes (/portfolio, /research, /markets, /results, /ai, /sign-in, /sign-up) against the real ones. Tool links (/prism, /research/stress-lab, /sectors, /screener, /funds, /funds/compare, /fund-score-screener, /glossary, /plans) come from the live site.

RULES
- Do not change copy, figures, sources or the disclaimer. Every figure is cited; content changes go through the content team (docs/CONTENT_GUIDE.md).
- No buy, sell or hold language anywhere. FinLit Ventures is information and education only.
- Keep all accessibility behaviour: 44px controls, the focus ring, skip link, aria-selected and aria-pressed states, the pop-over's focus handling, reduced-motion support.
- Keep the page fast: no new libraries for the blog. Target Lighthouse 90+ performance and 95+ accessibility, SEO and best practices.

DONE WHEN
- /blog/ and the four article URLs are live on staging and match docs/screenshots at 1440, 768 and 390px.
- Every item in docs/QA_CHECKLIST.md passes.
- The four PDFs download from the articles, are 4 pages each, and every link in them works.
- Rich Results Test shows Article/Report, BreadcrumbList and FAQPage with no errors for each article.
```
