"""Markdown copies of the public pages (task #678, search pipeline S10; docs/search-growth/PROGRESS.md).

Every public page that has its own crawler text (seo.py, web.py rendered()) is also served as plain Markdown at the same address with ".md" added:
/glossary/loan-spread.md, /stocks/TCS.md, /funds/154427.md; the home page is /index.md. AI assistants read and cite such copies (P9, 13 Dec
2026: Claude cited 15 .md pages, most of another site's; FinLit's answered 404), and llms.txt lists the rule.

The copy is the page's OWN part of its crawler text, the same words a crawler reads: the heading, the opening text, the page's own content
(tables included) and its note. Left out: the "Main pages" link list and the block every page shares ("What you can do on FinLit", well-known
companies, terms, sources, share links), which say nothing about this page. Links are made absolute. Each copy names its source page, and the
response carries `Link: <page>; rel="canonical"`, so search engines keep the HTML page as the one to index.

Only a page answering 200 that may be indexed has a copy: a 404, a private page (account, admin), a page marked noindex and an address that
moved get no copy (404, the move's target is not followed), so nothing reaches a copy that the page itself does not show to everybody.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import List, Optional

SHARED = "<h2>What you can do on FinLit</h2>"            # seo._explore: the block every page shares starts here
_NAV = re.compile(r'<nav aria-label="Main pages">.*?</nav>', re.S)
_MAIN = re.compile(r"<main\b[^>]*>", re.S)
_SPACE = re.compile(r"[ \t\r\n]+")
_BLANKS = re.compile(r"\n{3,}")


def own_part(body: str) -> str:
    """The page's own part of its crawler body: inside <main>, before the shared block, without the main-pages link list."""
    m = _MAIN.search(body)
    start = m.end() if m else 0
    end = body.find(SHARED, start)
    if end < 0:
        end = body.rfind("</main>")
    if end < start:
        end = len(body)
    return _NAV.sub("", body[start:end])


class _Markdown(HTMLParser):
    """Headings, paragraphs, lists, links, bold and italic, line breaks and simple tables; any other tag keeps only its text."""

    SKIP = {"script", "style", "svg", "noscript", "template", "button", "form"}

    def __init__(self, site: str) -> None:
        super().__init__(convert_charrefs=True)
        self.site = site.rstrip("/")
        self.out: List[str] = []
        self.buf: List[str] = []           # the text of the block being read
        self.skip = 0
        self.lists: List[str] = []         # "ul" or "ol" for each open list
        self.counts: List[int] = []
        self.href: List[Optional[str]] = []
        self.link_at: List[int] = []
        self.table: Optional[List[List[str]]] = None
        self.row: Optional[List[str]] = None

    # -- blocks
    def _flush(self, prefix: str = "") -> None:
        text = _SPACE.sub(" ", "".join(self.buf)).strip()
        self.buf = []
        if text:
            self.out.append(prefix + text)

    def handle_starttag(self, tag: str, attrs) -> None:
        a = dict(attrs)
        if tag in self.SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "section", "article", "header", "footer", "aside", "blockquote", "dl", "dt", "dd"):
            if self.row is None:
                self._flush(self._prefix())
        elif tag in ("ul", "ol"):
            self._flush(self._prefix())          # inside a list item: the item's own text, before its sub-list
            self.lists.append(tag)
            self.counts.append(0)
        elif tag == "li":
            self._flush(self._prefix())
            if self.counts:
                self.counts[-1] += 1
        elif tag == "br":
            self.buf.append("\n" if self.row is None else " ")
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("_")
        elif tag == "code":
            self.buf.append("`")
        elif tag == "a":
            href = a.get("href") or ""
            if href.startswith("/"):
                href = self.site + href
            self.href.append(href if href.startswith(("https://", "http://", "mailto:")) else None)
            self.link_at.append(len(self.buf))
            self.buf.append("[")
        elif tag == "table":
            self._flush(self._prefix())
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush("#" * int(tag[1]) + " ")
        elif tag in ("p", "div", "section", "article", "header", "footer", "aside", "dt", "dd"):
            if self.row is None:
                self._flush(self._prefix())
        elif tag == "blockquote":
            self._flush("> ")
        elif tag in ("li", "ul", "ol"):
            self._flush(self._prefix())
            if tag != "li" and self.lists:
                self.lists.pop()
                self.counts.pop()
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("_")
        elif tag == "code":
            self.buf.append("`")
        elif tag == "a" and self.href:
            href, at = self.href.pop(), self.link_at.pop()
            text = "".join(self.buf[at + 1:]).strip()
            if href and text:
                self.buf[at:] = [f"[{text}]({href})"]
            else:
                self.buf[at:] = [text]
        elif tag in ("td", "th") and self.row is not None:
            self.row.append(_SPACE.sub(" ", "".join(self.buf)).strip().replace("|", "\\|"))
            self.buf = []
        elif tag == "tr" and self.table is not None and self.row is not None:
            if self.row:
                self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.out.append(_table(self.table))
            self.table, self.row = None, None

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.buf.append(data)

    def _prefix(self) -> str:
        """Inside a list: the item marker for the text being flushed (indented for a sub-list); outside one, nothing."""
        if not self.lists:
            return ""
        indent = "  " * (len(self.lists) - 1)
        return indent + (f"{max(1, self.counts[-1])}. " if self.lists[-1] == "ol" else "- ")

    def markdown(self) -> str:
        self._flush()
        text = ""
        for block in self.out:
            is_item = bool(re.match(r"\s*(- |\d+\. )", block))
            prev_item = bool(text) and bool(re.match(r"\s*(- |\d+\. )", text.rsplit("\n\n", 1)[-1].rsplit("\n", 1)[-1]))
            text += ("\n" if is_item and prev_item else "\n\n") + block if text else block
        return _BLANKS.sub("\n\n", text).strip() + "\n"


def _table(rows: List[List[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    head, rest = rows[0], rows[1:]
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join(" --- " for _ in head) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rest]
    return "\n".join(lines)


def to_markdown(body: str, site: str, page_url: str) -> str:
    """The Markdown copy of a crawler body: its own part, then one line naming the page it copies."""
    parser = _Markdown(site)
    parser.feed(re.sub(r'<nav aria-label="Breadcrumb">.*?</nav>', "", own_part(body), count=1))      # task #921: a copy opens with the page's title
    parser.close()
    return parser.markdown() + f"\n---\n\nSource: [{html.unescape(page_url)}]({page_url}), FinLit Ventures. Information only, not investment advice.\n"


# Pages whose copy is never made: robots.txt tells the AI crawlers not to read /prism (FinLit Prism, FinLit's own work, llms.txt says so too),
# and a copy is a file made for them. /api never reaches here (web.py answers it first).
NO_COPY = ("prism",)


def page_of(md_path: str) -> Optional[str]:
    """The page a .md address copies ("glossary/loan-spread.md" -> "glossary/loan-spread", "index.md" -> the home page ""), or None."""
    if not md_path.endswith(".md"):
        return None
    p = md_path[:-3].strip("/")
    if p == "index":
        return ""
    if not p or p.endswith("/index") or "." in p.rsplit("/", 1)[-1]:
        return None
    return p


def copied(page: str) -> bool:
    """False for a page that never has a Markdown copy (NO_COPY and everything under it)."""
    return not any(page == x or page.startswith(x + "/") for x in NO_COPY)


_CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)">')
_SAFE_URL = re.compile(r"https?://[^\s<>\"]+")


def canonical_of(head: str) -> Optional[str]:
    """The page's canonical address from its head (seo._head writes one only for a page that may be indexed), or None."""
    m = _CANONICAL.search(head)
    if not m:
        return None
    url = html.unescape(m.group(1))
    return url if _SAFE_URL.fullmatch(url) else None
