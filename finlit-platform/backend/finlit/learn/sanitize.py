"""The doc HTML the page receives: an allow-list cleaner (standard library only) for the pack's stored sections.

The pack's six sample docs were written for its preview: their HTML carries preview-only buttons (data-go / data-live page switches, data-g glossary
pop-ups, data-toast notes that say "On the live site this ...", data-arrow sort buttons). The cleaner keeps the text and the tables as written and:
  - turns a data-go or data-live button into a link to that doc when the doc is published, else into its plain words (never a dead link);
  - drops the glossary "i" buttons and the preview's toast buttons;
  - keeps a table's sort buttons as plain <button class="kd-sort"> (the page sorts the rows in the browser);
  - keeps only listed tags, attributes and style properties; links only http(s) or a site path, opened outside with rel="noopener noreferrer".
Anything else (script, iframe, event handlers, javascript: links, url() in styles) never reaches the page.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Callable, List, Optional

TAGS = {"td", "span", "b", "strong", "em", "tr", "p", "div", "th", "a", "li", "small", "details", "summary", "table", "thead", "tbody", "tfoot",
        "time", "dt", "dd", "dl", "h3", "h4", "ul", "ol", "sup", "sub", "i", "br", "caption",
        "svg", "g", "text", "circle", "path", "line", "rect", "title", "polyline", "polygon"}
VOID = {"br"}
SVG_TAGS = {"svg", "g", "text", "circle", "path", "line", "rect", "title", "polyline", "polygon"}
COMMON_ATTRS = {"class", "title", "role", "aria-label", "aria-sort", "colspan", "rowspan", "open", "style"}
SVG_ATTRS = {"viewbox", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx", "ry", "d", "fill", "stroke", "stroke-width", "stroke-dasharray",
             "text-anchor", "width", "height", "points", "transform", "opacity"}
STYLE_PROPS = {"width", "max-width", "min-width", "height", "margin", "margin-top", "margin-bottom", "margin-left", "margin-right", "display",
               "white-space", "left", "font-weight", "grid-template-columns", "paint-order", "stroke", "stroke-width", "fill", "background",
               "border-top", "text-align", "padding"}
SAFE_VALUE = re.compile(r"^[a-z0-9 .,%()#\-+/]*$", re.I)
CLASS_OK = re.compile(r"^[a-z0-9_\- ]*$", re.I)
NUM_OK = re.compile(r"^[a-z0-9 .,%#\-()]*$", re.I)
LV_OK = re.compile(r"^[A-Za-z0-9_.:&/\-]+$")      # task #764: a deep report's live figure (<span class="lv" data-lv="c:HDFCBANK:pe:1">, learn/figures.py)


def clean_style(v: str) -> str:
    out = []
    for part in (v or "").split(";"):
        if ":" not in part:
            continue
        k, val = part.split(":", 1)
        k, val = k.strip().lower(), val.strip()
        if k in STYLE_PROPS and SAFE_VALUE.match(val) and "url" not in val.lower() and "expression" not in val.lower():
            out.append(f"{k}:{val}")
    return ";".join(out)


def clean_href(v: str) -> Optional[str]:
    v = (v or "").strip()
    if re.match(r"^https?://[^\s\"'<>]+$", v, re.I) or re.match(r"^/[a-z0-9/_\-?=&#.]*$", v, re.I):
        return v
    return None


class _Cleaner(HTMLParser):
    def __init__(self, link_for: Callable[[str], Optional[str]], go_for: Callable[[str], Optional[str]]):
        super().__init__(convert_charrefs=True)
        self.out: List[str] = []
        self.stack: List[str] = []          # open tags as written ("" for a dropped tag whose text is kept)
        self.skip = 0                       # inside a dropped button: its text is dropped too
        self.link_for, self.go_for = link_for, go_for

    def _attrs(self, tag: str, attrs: List[tuple]) -> str:
        keep: List[str] = []
        for k, v in attrs:
            k = (k or "").lower()
            v = "" if v is None else str(v)
            if k == "style":
                v = clean_style(v)
                if not v:
                    continue
            elif k == "class":
                if not CLASS_OK.match(v):
                    continue
            elif k == "href" and tag == "a":
                h = clean_href(v)
                if not h:
                    continue
                v = h
            elif tag in SVG_TAGS and k in SVG_ATTRS:
                if not NUM_OK.match(v) and k not in ("d", "points", "transform"):
                    continue
                if k in ("d", "points", "transform") and not re.match(r"^[a-z0-9 .,\-()]*$", v, re.I):
                    continue
                if k == "viewbox":
                    k = "viewBox"
            elif k == "data-lv" and tag == "span":
                if not LV_OK.match(v):
                    continue
            elif k not in COMMON_ATTRS:
                continue
            keep.append(f'{k}="{html.escape(v, quote=True)}"')
        if tag == "a" and any(a.startswith('href="http') for a in keep):
            keep = [a for a in keep if not a.startswith(("target=", "rel="))] + ['target="_blank"', 'rel="noopener noreferrer"']
        return (" " + " ".join(keep)) if keep else ""

    def handle_starttag(self, tag: str, attrs: List[tuple]) -> None:
        tag = tag.lower()
        a = {(k or "").lower(): (v or "") for k, v in attrs}
        if self.skip:
            if tag == "button":
                self.skip += 1
            return
        if tag == "button":
            if "data-g" in a or "data-toast" in a:
                self.skip = 1                       # the glossary "i" and the preview's notes: dropped with their text
                return
            target = self.link_for(a["data-live"]) if "data-live" in a else self.go_for(a["data-go"]) if "data-go" in a else None
            if "data-live" in a or "data-go" in a:
                if target:
                    self.out.append(f'<a class="kd-lk2" href="{html.escape(target, quote=True)}">')
                    self.stack.append("a")
                else:
                    self.out.append('<span class="kd-lk0">')
                    self.stack.append("span")
                return
            if "data-arrow" in a:
                self.out.append('<button type="button" class="kd-sort">')
                self.stack.append("button")
                return
            self.stack.append("")
            return
        if tag not in TAGS:
            if tag in ("script", "style", "iframe", "object", "embed", "form", "input", "textarea", "select"):
                self.skip = 1
                self.stack.append("!" + tag)
            else:
                self.stack.append("")
            return
        self.out.append(f"<{tag}{self._attrs(tag, attrs)}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: List[tuple]) -> None:
        tag = tag.lower()
        if self.skip or tag not in TAGS:
            return
        if tag in SVG_TAGS:
            self.out.append(f"<{tag}{self._attrs(tag, attrs)}></{tag}>")
        elif tag in VOID:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.skip:
            if tag == "button" or (self.stack and self.stack[-1] == "!" + tag):
                self.skip -= 1
                if self.stack and self.stack[-1] == "!" + tag:
                    self.stack.pop()
            return
        if tag in VOID:
            return
        # close up to the matching open tag
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == tag or (tag == "button" and self.stack[i] in ("a", "span", "button", "")):
                while len(self.stack) > i:
                    t = self.stack.pop()
                    if t and not t.startswith("!"):
                        self.out.append(f"</{t}>")
                return

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        while self.stack:
            t = self.stack.pop()
            if t and not t.startswith("!"):
                self.out.append(f"</{t}>")
        return "".join(self.out)


def clean(text: str, link_for: Optional[Callable[[str], Optional[str]]] = None, go_for: Optional[Callable[[str], Optional[str]]] = None) -> str:
    p = _Cleaner(link_for or (lambda _x: None), go_for or (lambda _x: None))
    p.feed(text or "")
    p.close()
    return p.result()


_GLOSS_BUTTON = re.compile(r"<button\b[^>]*\bdata-(?:g|toast)=[^>]*>[\s\S]*?</button>", re.I)
# an inline closing tag with a suffix or punctuation written straight after it: "Trading day</span>s", "Price index</span>, so"
_GLUED = re.compile(r"</(?i:span|b|strong|i|em|a|small|sup|sub|time|abbr)>(?=[a-z,.;:!?)%’'])")


def glue(text: str) -> str:
    """HTML ready to be read as plain text: the glossary "i" buttons (and preview notes) go with their text, and an inline tag that closes straight
    onto a lowercase letter or punctuation is taken out, so a converter that puts a space for every tag reads "Trading days" and "Price index,",
    not "Trading day s" and "Price index ,". A capital after a closing tag (a tile's "<b>₹5 lakh</b><span>Per ...") still starts a new part.
    Pure: tested (tests/test_learn_glued_terms.py)."""
    return _GLUED.sub("", _GLOSS_BUTTON.sub("", text or ""))


def plain(text: str) -> str:
    """The words of an HTML fragment, one space apart."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", glue(text))).split())


def sample_marks(text: str) -> int:
    """How many sample values the pack's preview marked (class kd-s / kd-sk): each one holds the section (spec section 11)."""
    return len(re.findall(r'class="kd-s"|class="kd-sk"', text or ""))


# Task #640 rework (point 1): the pack's sample docs were written for its preview, and some of their sentences talk about the preview itself ("Values
# with a dashed underline are sample values in this preview", "On the live page this list holds ...", "this page shows it on the live site ...").
# They are not true of the site, so they are deleted when a doc is stored (whole sentences; a clause after a semicolon goes with its semicolon).
# A sentence ends at the first full stop followed by a space, a tag or the end, and never crosses a tag.
_SENT_END = r"[^<]*?\.(?=\s|<|$)"
PREVIEW_SENTENCES = (
    re.compile(r"\s*Values with a dashed underline are sample values in this preview\."),
    re.compile(r"\s*[^<.>]*\bin this preview\."),                                  # "Tracked investors: sample values in this preview."
    re.compile(r"\s*On the live (?:page|site)" + _SENT_END),
    re.compile(r"\s*The live (?:page|site)" + _SENT_END),
    re.compile(r"\s*Where [^<.]*?, the live (?:page|site)" + _SENT_END),
    re.compile(r";\s*(?:the live (?:page|site)|this page shows it on the live site)[^<]*?(?=\.(?:\s|<|$))"),
    re.compile(r"\s*·\s*(?:<span class=\"kd-term\">[^<]*</span>\s*)?[^<·]*\bon the live (?:page|site)"),       # a tile's note: "Largest 5 · P/B on the live page"
)
PREVIEW_WORDS = re.compile(r"\blive (?:page|site)\b|\bin this preview\b|\bdashed underline\b", re.I)


def drop_preview(text: str) -> str:
    """The HTML with the preview's own sentences deleted, and a paragraph or list item they leave empty removed."""
    out = text or ""
    for rx in PREVIEW_SENTENCES:
        out = rx.sub("", out)
    return re.sub(r"<(p|li)(?: [^>]*)?>\s*</\1>", "", out)


def preview_words(text: str) -> bool:
    """True when the words of a fragment still talk about the preview (the tests run this over every stored doc)."""
    return bool(PREVIEW_WORDS.search(plain(text)))
