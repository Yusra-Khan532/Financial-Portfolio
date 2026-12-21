"""Task #594: put the blog handoff (this folder, from Chinmay's FinLit-Blog-Developer-Handoff.zip of 7 Dec 2026) into the website.

The handoff builds static pages (build.py, then pdfbuild.py for the PDFs). The website is a React app, so this script turns the built pages into the
site's own files, and is run again after every content change:

    cd finlit-platform/content/blog
    pip install -r requirements.txt && python3 -m playwright install chromium   # once
    python3 pdfbuild.py           # rebuilds blog/, the share images and the PDFs (the handoff's own builder)
    python3 port_to_site.py       # writes the files below

What it writes (never by hand: edit build.py and run the two commands):
  frontend/src/content/blog594/blog594.css     assets/blog.css, every class renamed blg-<name> and every rule scoped under .blg (no global class names;
                                               the site's own header, footer and fonts replace the blog's copies)
  frontend/src/content/blog594/<slug>.html     each article's content (the <main> of blog/<slug>/index.html), classes renamed, links made site-relative
  frontend/src/content/blog594/articles.json   what the blog home and the article page need to know about each article (title, card, date, SEO)
  frontend/src/content/blog594/glossary.json   the tough words' plain meanings (GLOSS)
  frontend/public/blog/og/<slug>.png           share images (1200 x 630)
  frontend/public/blog/pdf/<slug>.pdf          the four-page PDFs
  frontend/public/blog/rss.xml                 the RSS feed, with the site's addresses
  backend/finlit/blog_articles.py              the same article facts for the server's page head, JSON-LD and sitemap (finlit/seo.py)
"""
from __future__ import annotations

import html
import json
import os
import pprint
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLATFORM = os.path.normpath(os.path.join(HERE, "..", ".."))
FRONT = os.path.join(PLATFORM, "frontend")
OUT_CSS = os.path.join(FRONT, "src", "content", "blog594", "blog594.css")   # with the other generated files: the UI check (scripts/check-ui.mjs) reads hand-written source, not content/
OUT_CONTENT = os.path.join(FRONT, "src", "content", "blog594")
OUT_PUBLIC = os.path.join(FRONT, "public", "blog")
OUT_BACKEND = os.path.join(PLATFORM, "backend", "finlit", "blog_articles.py")
SITE = "https://finlitventures.com"
P = "blg-"   # every class of the blog gets this prefix; grep shows no other file uses it

# Ids the behaviour script looks up; they get the prefix too so they never meet an id of the site's own (the section and source ids that the
# contents list, the citations and the PDFs link to keep their names).
FUNCTION_IDS = ("listen", "copy", "pdf", "rate", "stop", "keep-h", "news-h", "nl-a", "nl-h", "panel-rel", "panel-start", "panel-tools", "tab-rel", "tab-start",
                "tab-tools", "popover", "glossary", "listing", "latest", "latest-h", "empty", "reset", "post-search")
# The blog's copies of the site header and footer, and its skip link: the site renders its own, so their rules are dropped.
DROP_CLASSES = {"site-header", "site-nav", "menu", "menu-btn", "head-actions", "logo", "bar", "site-footer", "foot-brand", "cols", "legal", "skip", "btn-ai", "btn-ghost"}


def sys_path_build():
    sys.path.insert(0, HERE)
    import build   # noqa: E402  (the handoff's data: ARTICLES, SRC, GLOSS, CATS)
    return build


# ------------------------------------------------------------------------------------------------------------------------ CSS
def split_rules(css: str):
    """Top-level blocks of a stylesheet as (prelude, body) pairs; nested @media bodies are split again by the caller."""
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        prelude = css[i:j].strip()
        depth, k = 1, j + 1
        while depth and k < n:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        out.append((prelude, css[j + 1:k - 1]))
        i = k
    return out


def rename_classes(sel: str) -> str:
    sel = re.sub(r"#(" + "|".join(map(re.escape, FUNCTION_IDS)) + r")(?![\w-])", lambda m: "#" + P + m.group(1), sel)
    # every class in the selector, chained ones too (.cover.dark), but never text inside quotes (a[href^="http"])
    parts = re.split(r'("[^"]*"|\'[^\']*\')', sel)
    return "".join(x if x[:1] in "\"'" else re.sub(r"\.([a-zA-Z][\w-]*)", lambda m: "." + P + m.group(1), x) for x in parts)


def scope_selector(sel: str) -> str | None:
    s = sel.strip()
    if any(re.search(r"\." + re.escape(c) + r"(?![\w-])", s) for c in DROP_CLASSES) and not s.startswith(".progress"):
        return None
    if s == ":root":
        return ".blg"
    if s in ("html",):
        return ":root:has(.blg)"
    if s.startswith("body"):
        rest = s[4:]
        return ".blg" + rename_classes(rest).replace(" ", " ", 1) if rest.startswith(".") else (".blg" + rename_classes(rest))
    if s.startswith(".home"):
        return ".blg.blg-home" + rename_classes(s[5:])
    return ".blg " + rename_classes(s)


def scope_block(css: str) -> str:
    parts = []
    for prelude, body in split_rules(css):
        if prelude.startswith("@media") or prelude.startswith("@supports"):
            inner = scope_block(body)
            if inner.strip():
                parts.append(f"{prelude}{{{inner}}}")
        elif prelude.startswith("@page") or prelude.startswith("@font-face") or prelude.startswith("@keyframes"):
            if prelude.startswith("@page"):
                parts.append(f"{prelude}{{{body}}}")
        else:
            sels = [x for x in (scope_selector(s) for s in prelude.split(",")) if x]
            if sels:
                parts.append(",".join(sels) + "{" + body.strip() + "}")
    return "\n".join(parts)


def port_css(src: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", open(src, encoding="utf-8").read(), flags=re.S)
    # The site already loads Inter and Source Serif 4 (variable fonts, main.tsx), so the blog uses the site's families (handoff step 8).
    css = css.replace('--serif:"Source Serif 4",Georgia,"Times New Roman",serif;', "--serif:var(--font-serif);")
    css = css.replace('--sans:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;', "--sans:var(--font-sans);")
    head = ("/* Task #594: the FinLit blog (Chinmay's handoff of 7 Dec 2026, assets/blog.css), written by content/blog/port_to_site.py; do not edit by hand.\n"
            "   Every class is blg-<name> and every rule sits under .blg, so nothing here reaches another page and no other page's rule reaches the blog\n"
            "   (blog594-site.css adds the fitting to the site: its header, dark theme and phone bar). Values are the handoff's tokens (docs/DESIGN_SPEC.md). */\n")
    return head + scope_block(css) + "\n"


# ------------------------------------------------------------------------------------------------------------------------ HTML
def port_html(fragment: str) -> str:
    def cls(m):
        return 'class="' + " ".join(P + c for c in m.group(1).split()) + '"'
    h = re.sub(r'class="([^"]*)"', cls, fragment)
    for i in FUNCTION_IDS:
        h = h.replace(f'id="{i}"', f'id="{P}{i}"').replace(f'for="{i}"', f'for="{P}{i}"').replace(f'aria-controls="{i}"', f'aria-controls="{P}{i}"')
        h = h.replace(f'aria-labelledby="{i}"', f'aria-labelledby="{P}{i}"')
    # Site addresses: the React routes have no trailing slash; the PDFs and share images live under /blog/.
    h = re.sub(r'href="(?:https://finlitventures\.com)?/blog/([a-z0-9-]+)/"', r'href="/blog/\1"', h)
    h = h.replace('href="/blog/"', 'href="/blog"').replace('href="/blog/?cat=', 'href="/blog?cat=')
    h = re.sub(r'href="/assets/pdf/([a-z0-9-]+)\.pdf"(?! download=)', r'href="/blog/pdf/\1.pdf" download="FinLit-\1.pdf"', h)
    h = re.sub(r'href="/assets/pdf/([a-z0-9-]+)\.pdf"', r'href="/blog/pdf/\1.pdf"', h)   # the handoff's own download name stays
    h = h.replace('href="https://finlitventures.com/', 'href="/')
    # The print header's logo: the site's own lockup (task #900: finlit-lockup-light.svg, made from the team's logo PNGs; no background, never
    # stretched: 30 px high, its width from the lockup's 1268 x 372 frame).
    h = h.replace('<img src="/assets/img/finlit-logo-light.png" alt="FinLit Ventures" width="102" height="30">',
                  '<img src="/brand/finlit-lockup-light.svg?v=901" alt="FinLit Ventures" width="102" height="30" loading="lazy" decoding="async">')
    # The title takes the site's long-read title class: its size and look still come from .blg .blg-a-head h1 (the handoff's 56px, 36px on a
    # phone); the class keeps the site's phone rule for unclassed titles (luxe.css, 28px !important) off it, and marks it as the page title.
    h = h.replace("<h1>", '<h1 class="ui-title ui-title--read">', 1)
    return h.strip() + "\n"


def popover_of(page: str) -> str:
    tail = page[page.index("</footer>"):]
    m = re.search(r'(<div[^>]*id="popover".*?)<script', tail, flags=re.S)
    return m.group(1).strip() if m else ""


# ------------------------------------------------------------------------------------------------------------------------ data
def text_of(fragment: str) -> str:
    t = re.sub(r"<sup>.*?</sup>", "", fragment, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def article_data(b, a) -> dict:
    lbl, frm, to, sub, kpis, hsrc = a["hero"]
    sections = []
    for sid, head, body in a["sections"]:
        paras = [text_of(p) for p in re.findall(r"<p>(.*?)</p>", body.replace("{{FEATURE}}", ""), flags=re.S)]
        sections.append({"id": sid, "heading": head, "paragraphs": [p for p in paras if p]})
    order = a["_prep"]["order"]
    return {
        "slug": a["slug"], "cat": a["cat"], "type": a["type"], "title": a["title"], "seoTitle": a["seo_title"], "description": a["description"],
        "keywords": a["keywords"], "date": a["date"], "read": a["read"], "cardIcon": a["card_icon"], "cardTone": a["card_tone"], "cardDesc": a["card_desc"],
        "dek": a["dek"], "topic": a["topic"], "hero": {"label": lbl, "from": frm, "to": to, "sub": sub},
        "faq": [{"q": q, "a": ans} for q, ans in a["faq"]],
        "summary": [text_of(re.sub(r"\s?\[\[\w+\]\]", "", x)) for x in a["summary"]],
        "sections": sections,
        "sources": [{"publisher": b.SRC[k][0], "title": b.SRC[k][1], "url": b.SRC[k][2], "date": b.SRC[k][3]} for k in order],
    }


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main() -> None:
    b = sys_path_build()
    for a in b.ARTICLES:   # the cited order of sources is worked out while an article is built
        b.build_article(a) if "_prep" not in a else None
    write(OUT_CSS, port_css(os.path.join(HERE, "assets", "blog.css")))
    arts = sorted(b.ARTICLES, key=lambda x: x["date"], reverse=True)
    for a in arts:
        page = open(os.path.join(HERE, "blog", a["slug"], "index.html"), encoding="utf-8").read()
        body = page[page.index('<main id="main">') + len('<main id="main">'):page.index("</main>")]
        write(os.path.join(OUT_CONTENT, f"{a['slug']}.html"), port_html(body + "\n" + popover_of(page)))
    data = [article_data(b, a) for a in arts]
    cats = [{"name": c, "blurb": t} for c, t in b.CATS]
    lead = b.BY["rbi-repo-rate-hike-december-2026"]
    home = open(os.path.join(HERE, "blog", "index.html"), encoding="utf-8").read()   # the "Latest" figure is written into build_home(), so it is read back
    art = re.search(r'<div class="art"><span class="lbl">(.*?)</span><span class="big"><span class="from">(.*?)</span>.*?<span class="to">(.*?)</span></span>'
                    r'<span class="fig-sub">(.*?)</span>', home, flags=re.S)
    lead_art = {"label": html.unescape(art.group(1)), "from": html.unescape(art.group(2)), "to": html.unescape(art.group(3)), "sub": html.unescape(art.group(4))}
    write(os.path.join(OUT_CONTENT, "articles.json"), json.dumps({"cats": cats, "lead": lead["slug"], "leadArt": lead_art, "articles": data}, ensure_ascii=False, indent=1) + "\n")
    write(os.path.join(OUT_CONTENT, "glossary.json"), json.dumps({k: list(v) for k, v in b.GLOSS.items()}, ensure_ascii=False, indent=1) + "\n")
    os.makedirs(os.path.join(OUT_PUBLIC, "og"), exist_ok=True)
    os.makedirs(os.path.join(OUT_PUBLIC, "pdf"), exist_ok=True)
    for a in arts:
        shutil.copyfile(os.path.join(HERE, "assets", "og", f"{a['slug']}.png"), os.path.join(OUT_PUBLIC, "og", f"{a['slug']}.png"))
        shutil.copyfile(os.path.join(HERE, "assets", "pdf", f"{a['slug']}.pdf"), os.path.join(OUT_PUBLIC, "pdf", f"{a['slug']}.pdf"))
    shutil.copyfile(os.path.join(HERE, "assets", "og", "blog.png"), os.path.join(OUT_PUBLIC, "og", "blog.png"))
    rss = open(os.path.join(HERE, "blog", "rss.xml"), encoding="utf-8").read()
    rss = re.sub(r"(https://finlitventures\.com/blog/[a-z0-9-]+)/", r"\1", rss).replace("https://finlitventures.com/blog/</link>", "https://finlitventures.com/blog</link>")
    write(os.path.join(OUT_PUBLIC, "rss.xml"), rss)
    seo = [{k: d[k] for k in ("slug", "cat", "type", "title", "seoTitle", "description", "keywords", "date", "dek", "faq", "summary", "sections", "sources")} for d in data]
    write(OUT_BACKEND, '"""The blog\'s articles (task #594), for the server\'s page head, JSON-LD and sitemap (finlit/seo.py).\n\n'
          "Written by content/blog/port_to_site.py from the handoff's build.py; do not edit by hand. tests/test_blog_articles.py checks it matches\n"
          'frontend/src/content/blog594/articles.json, the copy the page itself shows."""\n'
          "from typing import Any, Dict, List\n\n"
          f"ARTICLES: List[Dict[str, Any]] = {pprint.pformat(seo, width=150, sort_dicts=False)}\n"
          f"BLOG_UPDATED = {json.dumps(arts[0]['date'])}\n")
    print("ported", len(arts), "articles")


if __name__ == "__main__":
    main()
