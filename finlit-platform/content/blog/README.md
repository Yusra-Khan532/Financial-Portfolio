# FinLit Ventures blog: developer handoff

Static HTML, CSS and JS for the blog section of finlitventures.com: a blog home, four full articles, a PDF of each article, and the docs to build it into the site. No framework and no libraries; it runs as it is.

**Start here:** give `DEVELOPER_PROMPT.md` to the developer (or paste it into an AI coding assistant). It describes the job, the steps and when it is done.

## Preview it in two minutes

```bash
cd finlit-blog
python3 -m http.server 8000
# open http://localhost:8000/blog/
```

Paths start from the site root (`/assets/…`, `/blog/…`), so open it through a server, not by double-clicking the files.

## What's in the folder

```
finlit-blog/
├── DEVELOPER_PROMPT.md        The brief: steps, rules, definition of done
├── README.md                  This file
├── requirements.txt           Python packages for the build scripts
├── build.py                   Article data (text, sources, glossary, FAQs, SEO) + page, sitemap, RSS and share-image builder
├── pdfbuild.py                PDF layout pages, PDF export (headless Chromium), full rebuild
├── blog/
│   ├── index.html             Blog home
│   ├── sitemap.xml            Blog sitemap (with images)
│   ├── rss.xml                RSS feed
│   └── <slug>/
│       ├── index.html         Article
│       └── pdf.html           Article as A4 pages (source of the PDF, noindex)
├── assets/
│   ├── blog.css               All web styles, built on design tokens
│   ├── blog.js                All web behaviour
│   ├── pdf.css, pdf.js        PDF layout and page breaking
│   ├── fonts.css, fonts/      Inter + Source Serif 4, self-hosted (SIL Open Font License)
│   ├── img/                   Logos (light, dark), favicon, app icon
│   ├── og/                    1200×630 share images
│   └── pdf/                   The four finished PDFs
└── docs/
    ├── DESIGN_SPEC.md         Colours, type, spacing, layout, every component and state, the PDF spec
    ├── tokens.json            The same tokens as data
    ├── UI_AUDIT.md            What the pre-handoff UI review checked and fixed
    ├── QA_CHECKLIST.md        Tests to pass on staging
    ├── CONTENT_GUIDE.md       How to add or edit an article
    └── screenshots/           Every page at 1440, 768 and 390px, plus interactive states
```

## The four articles

| URL | Category | Type |
|---|---|---|
| `/blog/rbi-repo-rate-hike-december-2026/` | Hot Topics | Article |
| `/blog/sip-stoppage-ratio-october-2026/` | Hot Topics | Report |
| `/blog/gold-silver-etf-inflows-2026/` | Industry Insights | Report |
| `/blog/what-is-repo-rate/` | Explainers | Article (evergreen) |

## Features

- **Blog home:** category chips, Everything / Articles / Reports & data switch, live search, a "Latest" feature, one section per category, empty state, filters kept in the URL.
- **Article:**
  - Listen free (the reader's own browser voice, with speed and stop).
  - Download PDF, copy link and text size (remembered).
  - Reading progress, a contents list that follows the page, and tough words that open a plain meaning.
  - Numbered citations linked to the sources, FAQs, a plain-language word list, "Was this helpful?", Keep reading tabs and the newsletter.
- **PDF (4 A4 pages each):**
  - A cover with a QR code, a running header, and a footer with page numbers.
  - Live links everywhere, including citations that jump to the sources.
- **SEO:**
  - Title, description, canonical, Open Graph and Twitter tags.
  - JSON-LD: Article or Report, BreadcrumbList and FAQPage.
  - Sitemap with images, RSS feed and share images.

## Rebuilding after a content change

```bash
pip install -r requirements.txt
python -m playwright install chromium
python3 pdfbuild.py
```

This rebuilds every article page, the blog home, the sitemap, the RSS feed, the share images and the PDFs. `python3 pdfbuild.py <folder>` also writes a copy with relative links for previewing outside a web server. See `docs/CONTENT_GUIDE.md` for the article fields.

## Before going live

1. Wire the newsletter forms (`action="#"`) to the email provider.
2. Check the header nav routes against the real ones (see `DEVELOPER_PROMPT.md`, step 11).
3. Replace "FinLit research team" with a named author if you have one; it helps search ranking.
4. Re-check the figures against their sources if publishing after December 2026.
5. Run `docs/QA_CHECKLIST.md`.
