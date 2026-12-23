"""A Learn section's stored HTML as simple crawler HTML (task #913; seo.render_learn_doc calls it).

Until 22 Dec 2026 a doc's crawler page (and its Markdown copy, finlit/seo_md.py) held each section as ONE paragraph with every tag removed, cut at
1,500 characters: tables ran together into a row of numbers, the questions were not headings, the source links were lost and long sections stopped
in the middle of a word. This keeps what gives the text its meaning, and nothing that only draws the page:
  - paragraphs, lists, tables, sub-headings, definition lists, bold and italic stay, without classes or styles;
  - a question that opens (<details><summary>) becomes a heading with its answer under it, always open;
  - links stay (http(s) or a site path); a sort button in a table head keeps its words; pictures (svg) are left out.
The input is already cleaned (learn/sanitize.py) and holds only what a signed-out visitor receives (learn/site.py); no word is added.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import List, Tuple

KEEP = {"p", "ul", "ol", "li", "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption", "h3", "h4", "dl", "dt", "dd", "b", "strong", "em", "i", "sup", "sub", "div"}
BOX = {"details": "div", "summary": "h3"}                    # a question that opens: a heading, then its answer
INLINE = {"b", "strong", "em", "i", "sup", "sub", "a", "span", "small", "time", "button"}
CELL = {"rowspan", "colspan"}
EMPTY = re.compile(r"<(p|div|li|b|strong|em|i|sup|sub|h3|h4|dt|dd|ul|ol|dl)>\s*</\1>")


class _Simple(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: List[str] = []
        self.stack: List[Tuple[str, str]] = []               # (tag as read, tag as written; "" when only its words are kept)
        self.svg = 0
        self.after = False                                   # an inline element has just closed with no text since

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "svg" or self.svg:
            self.svg += tag == "svg"
            return
        if tag == "br":
            self.out.append("<br>")
            self.after = False
            return
        if tag in INLINE and self.after:
            self.out.append(" ")                             # "<small>RBI target</small><b>4%</b>": two things side by side on the page
        self.after = False
        a = dict(attrs)
        name = BOX.get(tag, tag if tag in KEEP else "")
        attr = ""
        if tag == "a":
            href = a.get("href") or ""
            if href.startswith(("https://", "http://", "/")) and not href.startswith("//"):
                name = "a"
                attr = f' href="{html.escape(href, quote=True)}"' + (' rel="noopener" target="_blank"' if href.startswith("http") else "")
        elif tag in ("td", "th"):
            attr = "".join(f' {k}="{int(v)}"' for k, v in a.items() if k in CELL and str(v or "").isdigit())
        self.stack.append((tag, name))
        if name:
            self.out.append(f"<{name}{attr}>")

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "br" and not self.svg:
            self.out.append("<br>")

    def handle_endtag(self, tag: str) -> None:
        if self.svg:
            self.svg -= tag == "svg"
            return
        at = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i][0] == tag), None)
        if at is None:
            return
        while len(self.stack) > at:
            name = self.stack.pop()[1]
            if name:
                self.out.append(f"</{name}>")
        self.after = tag in INLINE

    def handle_data(self, data: str) -> None:
        if not self.svg and data:
            self.out.append(html.escape(data, quote=False))
            self.after = False

    def result(self) -> str:
        while self.stack:
            name = self.stack.pop()[1]
            if name:
                self.out.append(f"</{name}>")
        text = "".join(self.out)
        while True:
            less = EMPTY.sub("", text)
            if less == text:
                return text.strip()
            text = less


def simple(body_html: str) -> str:
    """The section's HTML with its structure and links kept and its styling dropped; "" when it has no words."""
    p = _Simple()
    p.feed(body_html or "")
    p.close()
    out = p.result()
    if not re.sub(r"<[^>]+>", "", out).strip():
        return ""
    return out if out.startswith("<") else f"<p>{out}</p>"
