"""The shape of a finished answer (task: the founder, 25 Nov 2026, answer structure): tidy small slips without a model, and measure the shape.

`tidy(text)` mends what the panel would draw badly and changes no fact: an opening filler line ("Sure, here is ...", "Based on the data ..."),
headings written as "**1. Title**" or "## 1. Title", bullets written as "•" or "*", runs of blank lines, a second "Sources:" line.
`measure(text)` counts the shape: the lead line and its words, the sections, the points, the figures and how many carry a source, the longest
point. The Answer check (ask/check.py) scores answers with it, and every answer's measures are logged.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Sequence

_FILLER = re.compile(r"^\s*(sure|certainly|of course|great question|here(?:'s| is| are)|based on (?:the|my|what)|let me|i(?:'ll| will) (?:look|check|answer)|"
                     r"according to (?:the )?(?:data|tools?)|okay|alright)\b[^\n]{0,120}?[:.!]?\s*$", re.I)
_HEAD_DECOR = re.compile(r"^\s*(?:#{1,4}\s*)?\*{0,2}\s*(\d{1,2})[.)]\s+(.+?)\s*\*{0,2}\s*:?\s*$")
_BULLET = re.compile(r"^\s*(?:[•*·▪–]|-(?=\S))\s*")
_SOURCES = re.compile(r"^\s*sources?\s*:", re.I)
_FIG = re.compile(r"(?:₹\s?[\d,]+(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:%|×|x\b|crore|cr\b|lakh|bps|pts?\b))", re.I)
_CITE = re.compile(r"\[[^\]\n]{3,120}\]\s*\.?\s*$")
_TROW = re.compile(r"^\s*\|.*\|\s*$")                                  # task #601: a comparison table's line ("| aspect | A | B |", "|---|")
_TRULE = re.compile(r"^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$")


def tidy(text: str) -> str:
    lines = (text or "").replace("\r", "").split("\n")
    while lines and (not lines[0].strip() or _FILLER.match(lines[0]) and len(lines) > 1):
        lines.pop(0)                                                     # an opening filler line (never the only line)
    out: List[str] = []
    seen_sources = False
    for raw in lines:
        line = raw.rstrip()
        h = _HEAD_DECOR.match(line)
        if h and not line.lstrip().startswith(("-", "•", "*  ")) and len(h.group(2)) <= 60 and not _FIG.search(h.group(2)):
            line = f"{h.group(1)}. {h.group(2).strip('*').strip()}"     # "**2. Asset quality**" -> "2. Asset quality"
        elif _BULLET.match(line) and not line.lstrip().startswith("**"):
            line = "- " + _BULLET.sub("", line, count=1).strip()
        if _SOURCES.match(line):
            if seen_sources:
                continue                                                 # one "Sources:" line is enough
            seen_sources = True
        if not line.strip() and out and not out[-1].strip():
            continue                                                     # one blank line at most
        out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


# Task #610 (owner, 7 Dec 2026: "why the links are been showing into chat ... seems too bad"): the ChatGPT engine's web search writes each source
# into the text as a Markdown link in brackets, "([federalreserve.gov](https://www.federalreserve.gov/...pdf?utm_source=openai))", and the panel showed
# it raw. clean_links() keeps the link (the panel draws it as a small clickable source label, components/AnswerText.tsx) and drops what is noise:
# the brackets around it, tracking parameters, and the same link again in the same line. Every answer goes through it, whichever engine wrote it.
_MDLINK = r"\[([^\]\n]{1,120})\]\((https?://[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)\)"
_WRAPPED = re.compile(r"\(\s*((?:" + _MDLINK + r"[\s,;]*)+)\s*\)")
_LINK = re.compile(_MDLINK)
_TRACKING = re.compile(r"^(?:utm_[a-z_]+|fbclid|gclid|mc_[a-z]+|ref|ref_src|srsltid)$", re.I)


def _plain_url(url: str) -> str:
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    try:
        u = urlsplit(url)
    except ValueError:
        return url
    q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not _TRACKING.match(k)]
    return urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))


def clean_links(text: str) -> str:
    def one_line(line: str) -> str:
        line = _WRAPPED.sub(lambda m: " " + m.group(1).strip().rstrip(",;"), line)
        seen: set = set()

        def link(m: "re.Match[str]") -> str:
            url = _plain_url(m.group(2))
            if url in seen:
                return ""
            seen.add(url)
            return f"[{m.group(1).strip()}]({url})"
        line = _LINK.sub(link, line)
        return re.sub(r"[ \t]{2,}", " ", line).rstrip()
    return "\n".join(one_line(l) for l in (text or "").split("\n"))


# Task #628 (the team's chatbot review of 8 Dec 2026, issues 4 and 5): words about how the model was given its facts reached members ("The supplied
# excerpts substantiate …"), and a Brief comparison printed "Sources: FinLit company pages, 8 Dec 2026." twice. plain_words() names FinLit's
# sources instead and keeps one copy of a repeated "Sources:" line. Every answer goes through it, whichever engine and style wrote it.
_INNER = re.compile(r"\b(?:the|these|those)\s+(?:(?:supplied|provided|given|retrieved|attached|shared)\s+)"
                    r"(excerpts?|passages?|snippets?|chunks?|extracts?|documents?|data|context|tool (?:results?|outputs?)|cards?)\b", re.I)
_INNER_BARE = re.compile(r"\b(?:the|these|those)\s+(excerpts|snippets|chunks|tool (?:results|outputs))\b", re.I)


def plain_words(text: str) -> str:
    def name(m: "re.Match[str]") -> str:
        word = m.group(1).lower()
        if word in ("data", "context"):
            return "FinLit's data"
        return "FinLit's sources" if word.endswith("s") else "FinLit's source"
    out: List[str] = []
    seen: set = set()
    for line in (text or "").split("\n"):
        if _SOURCES.match(line):
            k = re.sub(r"[\s.]+", " ", line.lower()).strip()
            if k in seen:
                continue                                                 # the same "Sources:" line twice
            seen.add(k)
        out.append(_INNER_BARE.sub(name, _INNER.sub(name, line)))
    return "\n".join(out)


# Task #867 (the owner's signed-in check of 21 Dec 2026): an answer about TCS's dividends ended with two different "Sources:" lines. plain_words()
# drops only a line repeated word for word, and tidy() keeps the first and drops the rest with their sources. one_sources() merges every
# "Sources:" line, written inline ("Sources: A; B.") or as a list under a bare "Sources:" line, into one line where the last one stood, each
# source once, in the order written. Sources are split on ";" only: a source's own name can hold commas ("TCS annual report, FY26").
_SRC_ITEM = re.compile(r"^\s*(?:[-•*·▪–]|\d{1,2}[.)])\s+(.+?)\s*$")


def one_sources(text: str) -> str:
    lines = (text or "").split("\n")
    blocks: List[tuple] = []                       # (first line, last line + 1, items)
    i = 0
    while i < len(lines):
        if not _SOURCES.match(lines[i]):
            i += 1
            continue
        start, rest = i, _SOURCES.sub("", lines[i], count=1).strip()
        items = [x for x in (y.strip() for y in rest.split(";")) if x]
        i += 1
        if not items:                              # "Sources:" alone: the list under it
            while i < len(lines) and _SRC_ITEM.match(lines[i]):
                items.append(_SRC_ITEM.match(lines[i]).group(1))
                i += 1
        blocks.append((start, i, items))
    if len(blocks) < 2:
        return text
    seen, merged = set(), []
    for _, _, items in blocks:
        for item in items:
            item = item.rstrip(" .")
            key = re.sub(r"\s+", " ", item.lower())
            if item and key not in seen:
                seen.add(key)
                merged.append(item)
    out: List[str] = []
    drop = {n for a, b, _ in blocks[:-1] for n in range(a, b)}
    last_a, last_b, _ = blocks[-1]
    for n, line in enumerate(lines):
        if n in drop or last_a < n < last_b:
            continue
        out.append("Sources: " + "; ".join(merged) + "." if n == last_a else line)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text)


# Task #867 (the owner's member run of 20 Dec 2026): an answer named its source "portfolio_risk, FinLit, 1 year daily to 17 Dec 2026", the internal
# name of the tool it called. tool_names() writes each tool's own title instead ("Portfolio risk"), with or without code marks around it, wherever
# the model wrote the name; a word that is not a tool's name is never touched. Every answer goes through it, whichever engine wrote it.
# Task #867 (the owner's check of 22 Dec 2026): a watchlist answer cited every name as "... FinLit watchlists, date not given". A note that a date is
# not given, said on two names or more, is said on none: the list is the member's own, today, and the note told them nothing. Said once, it stays.
_NO_DATE_WORDS = r"(?:as[- ]of date|the date|date|dated)\s+(?:not given|not stated|not known|unknown|not available|n/?a)\b"
_NO_DATE = re.compile(r"\s*[(\[]\s*" + _NO_DATE_WORDS + r"\s*[)\]]" + r"|(?:\s*,\s*|\s+[—–-]\s+)" + _NO_DATE_WORDS, re.I)


def one_date_note(text: str) -> str:
    """A repeated "date not given" note dropped from every place it was written; one alone is kept. Pure: tested."""
    hits = list(_NO_DATE.finditer(text or ""))
    if len(hits) < 2:
        return text
    out = _NO_DATE.sub("", text)
    return re.sub(r"\(\s*\)|\[\s*\]", "", out)


# The same check: the portfolio-risk answer said "Your portfolio's risk cannot be measured yet" and still ended "Stance: Mixed". A stance describes
# what the figures above show, so an answer that says its measure could not be made gives none: its "Stance:" line is dropped (the plain summary
# line under it stays).
_UNMEASURED = re.compile(r"\b(?:cannot|can ?not|can'?t|could not|couldn'?t|unable to)\s+(?:yet\s+|now\s+|currently\s+)?(?:be\s+)?(?:measured|measure"
                         r"|worked out|work (?:it )?out|calculated|calculate|assessed|assess)\b|\bnot possible to (?:measure|work out|calculate|assess)\b", re.I)
_STANCE_LINE = re.compile(r"^\s*(?:[-•*]\s+)?(?:\*\*|__)?\s*stance\s*:", re.I)


def no_stance_unmeasured(text: str) -> str:
    """The "Stance:" line dropped from an answer that says its measure could not be made. Pure: tested."""
    if not _UNMEASURED.search(text or ""):
        return text
    lines = text.split("\n")
    kept = [x for x in lines if not _STANCE_LINE.match(x)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).rstrip() if len(kept) != len(lines) else text


# The same check: that answer read the member's portfolio and FinLit's risk figures and named no source. An answer about the member's own data
# (it read one of their own lists: get_my_* or portfolio_risk) with no "Sources:" line ends with one naming its FinLit reads by their titles
# ("Sources: FinLit: My equity portfolio, Portfolio risk"); the web search is never named here. Other answers carry FinLit's page links as before.
OWN_DATA = re.compile(r"^(?:get_my_\w+|portfolio_risk)$")
_HAS_SOURCES = re.compile(r"^\s*(?:[-•*]\s+)?(?:\*\*|__)?\s*sources?\s*(?:\*\*|__)?\s*:", re.I | re.M)


def sources_line(text: str, tools_read: Sequence[str], titles: Dict[str, str]) -> str:
    """One "Sources:" line naming the FinLit reads of an answer about the member's own data that has none. Pure: tested."""
    if not (text or "").strip() or _HAS_SOURCES.search(text) or not any(OWN_DATA.match(t) for t in tools_read):
        return text
    names = list(dict.fromkeys(titles[t] for t in tools_read if t in titles))
    if not names:
        return text
    return text.rstrip() + "\n\nSources: FinLit: " + ", ".join(names)


# Task #867 (the owner's check of 22 Dec 2026): the UltraTech answer said its "Since you last asked" line twice. The note with the question asks
# for one such line first; any later line that opens the same way is dropped (with its bullet or bold marks), so the answer says it once.
_SINCE_LINE = re.compile(r"^\s*(?:[-•*·]\s+)?(?:\*\*|__)?\s*since you last asked\b", re.I)


def one_since(text: str) -> str:
    """The first "Since you last asked" line kept, every later one dropped. Pure: tested."""
    lines = (text or "").split("\n")
    seen, out = False, []
    for line in lines:
        if _SINCE_LINE.match(line):
            if seen:
                continue
            seen = True
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)) if len(out) != len(lines) else text


def tool_names(text: str, titles: Dict[str, str]) -> str:
    names = sorted((n for n in titles if "_" in n), key=len, reverse=True)       # only snake_case names: never an everyday word
    if not text or not names:
        return text or ""
    pat = re.compile(r"`?\b(" + "|".join(re.escape(n) for n in names) + r")\b`?")
    return pat.sub(lambda m: titles[m.group(1)], text)


# Task #867 (point 4): never a competitor as a source. A credit ("via Multibagg", "(Multibagg)", "from Multibagg's page") and a link to a
# competitor's site are taken out of every answer; the source the competitor named stays ("UltraTech presentation"). Counted by the caller.
COMPETITOR_NAMES = ("Multibagg",)
_COMP_NAME = "|".join(re.escape(n) for n in COMPETITOR_NAMES)
_COMP_LINK = re.compile(r"\[[^\]\n]{0,120}\]\(https?://(?:www\.)?(?:" + _COMP_NAME.lower() + r")\.[a-z.]{2,8}[^)\s]*\)", re.I)
_COMP_URL = re.compile(r"https?://(?:www\.)?(?:" + _COMP_NAME.lower() + r")\.[a-z.]{2,8}\S*", re.I)
_COMP_CREDIT = re.compile(r"(?:,\s*|\s+)(?:via|from|on|per|according to|as shown on|as per)\s+(?:the\s+)?(?:" + _COMP_NAME + r")(?:'s)?(?:\.(?:ai|com|in))?"
                          r"(?:\s+(?:page|site|website|data|platform|AI|Iris))?\b", re.I)
_COMP_LEAD = re.compile(r"(^|(?<=[.!?]\s)|(?<=\n))(?:as per|according to|per|from|on)\s+(?:the\s+)?(?:" + _COMP_NAME + r")(?:'s)?(?:\.(?:ai|com|in))?"
                        r"(?:\s+(?:page|site|website|data|platform|AI|Iris))?\s*,\s*(\w)", re.I | re.M)
_COMP_PAREN = re.compile(r"\s*\((?:" + _COMP_NAME + r")(?:\.(?:ai|com|in))?\)", re.I)


def competitors(text: str) -> str:
    """The answer without a competitor's credit or link (task #867). Pure: tested."""
    if not text or not re.search(_COMP_NAME, text, re.I):
        return text or ""
    out = _COMP_LINK.sub("", text)
    out = _COMP_URL.sub("", out)
    out = _COMP_LEAD.sub(lambda m: m.group(1) + m.group(2).upper(), out)           # "As per Multibagg data, margins rose." -> "Margins rose."
    out = _COMP_CREDIT.sub("", out)
    out = _COMP_PAREN.sub("", out)
    out = re.sub(r":[ \t]*(?:and|,)[ \t]+", ": ", out)                            # "Source: [link] and RBI" -> "Source: RBI"
    return re.sub(r"[ \t]+([,.;)])", r"\1", re.sub(r"[ \t]{2,}", " ", out))


def measure(text: str) -> Dict[str, Any]:
    """Task #601: a comparison table counts as one block ("tables", its rows in "tableRows"); its cells are not counted as words, points or
    paragraphs, so a comparison answer is measured on the lead line and the points around the table."""
    every = [l.strip() for l in (text or "").split("\n") if l.strip()]
    trows = [l for l in every if _TROW.match(l)]
    tables = sum(1 for i, l in enumerate(every) if _TROW.match(l) and (i == 0 or not _TROW.match(every[i - 1])))
    lines = [l for l in every if not _TROW.match(l)]
    text = "\n".join(lines)
    heads = [l for l in lines if re.match(r"^\d{1,2}\.\s+\S", l) and not _FIG.search(l)]
    points = [l for l in lines if l.startswith("- ")]
    body = [l for l in lines if l not in heads and not _SOURCES.match(l)]
    lead = body[0] if body and not body[0].startswith("- ") else ""
    with_fig = [p for p in points + ([lead] if lead else []) if _FIG.search(p)]
    cited = [p for p in with_fig if _CITE.search(p) or "[" in p]
    words = len(re.findall(r"\S+", text or ""))
    longest = max((len(p.split()) for p in points), default=0)
    paras = [l for l in body if not l.startswith("- ") and l != lead and len(l.split()) > 70]
    return {"words": words, "lead": bool(lead), "leadWords": len(lead.split()) if lead else 0, "sections": len(heads), "points": len(points),
            "figures": len(with_fig), "citedFigures": len(cited), "longestPoint": longest, "paragraphs": len(paras),
            "tables": tables, "tableRows": sum(1 for l in trows if not _TRULE.match(l)) - tables}


SHORT_KINDS = (None, "lookup", "concept", "howto", "greeting")


def problems(m: Dict[str, Any], kind: str | None, level: str | None = None) -> List[str]:
    """What is off in the shape, in words (empty when the shape is right for its blueprint). `level` is the answering level (ask/depth.py; the
    owner, 7 Dec 2026: no 200-word cap, every part of the question covered): its limits replace the old 200 words in 2 to 4 sections."""
    from .depth import LIMITS
    level = level if level in LIMITS else ("brief" if kind in SHORT_KINDS else "standard")
    lim = LIMITS[level]
    out: List[str] = []
    sectioned = level != "brief" and kind not in (None, "lookup", "howto", "greeting")
    compare = kind in ("compare", "compare_concept")             # task #601: a comparison is a table first
    if sectioned:
        if not m["lead"]:
            out.append("no lead line")
        elif m["leadWords"] > 40:
            out.append(f"lead line of {m['leadWords']} words (at most 30)")
        if compare:
            if not m.get("tables"):
                out.append("no comparison table")
            elif m.get("tableRows", 0) < 3:
                out.append(f"a table of {m.get('tableRows', 0)} rows (4 to 8 expected)")
        least = 4 if level == "deep" else (0 if compare else 2)
        if m["sections"] < least:
            out.append(f"{m['sections']} sections (at least {least} at this level)")
        elif m["sections"] > lim["sections"]:
            out.append(f"{m['sections']} sections (at most {lim['sections']} at this level)")
    if m["figures"] and m["citedFigures"] < m["figures"]:
        out.append(f"{m['figures'] - m['citedFigures']} of {m['figures']} lines with a figure have no source")
    if m["longestPoint"] > 60:
        out.append(f"a point of {m['longestPoint']} words (one or two sentences expected)")
    if m["paragraphs"] and sectioned:
        out.append(f"{m['paragraphs']} long paragraph(s) instead of points")
    if m["words"] > lim["words"]:
        out.append(f"{m['words']} words (about {lim['words'] * 4 // 5} at most at this level)")
    return out
