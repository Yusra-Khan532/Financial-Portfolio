"""FinLit AI: section chunks, smaller pieces and question routing (spec section 10; the pack's reference/chunker.py, ported).

chunks(doc, as_of) -> one chunk per section with doc_id, section, access, as_of, sources, the one-line answer, prose without tables and table rows as
"label · value · date" lines, so the AI reads only the sections it needs and can cite them. route(question) -> (doc slugs, section keys) from the
synonyms, the company -> doc map and the question words.

pieces(doc, as_of) -> the same sections cut at their own sub-headings (task #760, docs/finlit-ai/PLAN.md B2): each <h3>/<h4> part, each drop-down
(<details>: a company profile, a question and its answer) is one piece, and a part still longer than MAX_WORDS is cut between paragraphs. In the
risk and driver sections each row of the table is one piece, with the industry's name and the table's header row (task #844). Each piece
keeps its doc, section, heading, access and as-of date, so a search can return the one company snapshot or the one risk a question is about instead
of a 1,500-word section, and still cite it exactly.
"""
from __future__ import annotations

import re
from html import unescape as _unescape
from typing import Any, Dict, List, Optional, Tuple

from .sanitize import glue

TABLE_ROW_LIMIT = 40


def _text(html: str) -> Tuple[str, List[str]]:
    """Prose without tables, plus tables as 'cell · cell · cell' lines, so numbers stay with their labels. As a reader sees it: "P&amp;K" in the
    page is "P&K" here, so the stored text, the keyword index and our own vectors read what a member reads, and a card quoting a piece
    (ask/cards.section_card) shows no entity (AI-CONTENT, 24 Dec 2026: about 3,400 pieces carried one; content_hash "v6")."""
    html = glue(html)                                   # "Trading day</span>s" reads as "Trading days", not "Trading day s"
    rows: List[str] = []
    for tbl in re.findall(r"<table[\s\S]*?</table>", html):
        head = [_unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<th[^>]*>([\s\S]*?)</th>", tbl)]
        if head:
            rows.append(" · ".join(" ".join(h.split()) for h in head))
        for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", tbl)[:TABLE_ROW_LIMIT]:
            cells = [" ".join(_unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr)]
            if any(cells):
                rows.append(" · ".join(c for c in cells if c))
    prose = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", html)
    prose = _steps(" ".join(_unescape(re.sub(r"<[^>]+>", " ", prose)).split()))
    return prose, rows


# a numbered step inside prose: "… rate. 1. Find the …", after a sentence end and before a capital, a figure or a quote
_STEP = re.compile(r"(?<=[.:;!?])\s+(\d{1,2})\.\s+(?=[A-Z₹$\"“(])")


def first_words(text: str, limit: int, mark: str = "") -> str:
    """The first `limit` words of `text`, keeping its line breaks (a how-to's steps, _steps), with `mark` after the last word when it was cut.
    Where a piece's text is shortened (Learn search's result, the no-model answer's quote), so its steps stay steps. Pure: tested."""
    out: List[str] = []
    left = limit
    for ln in (text or "").split("\n"):
        w = ln.split()
        if not w:
            continue
        if left <= 0:
            out[-1] += mark
            return "\n".join(out)
        out.append(" ".join(w[:left]) + (mark if len(w) > left else ""))
        if len(w) > left:
            return "\n".join(out)
        left -= len(w)
    return "\n".join(out)


def _steps(prose: str) -> str:
    """Prose with each numbered step of a run 1., 2., 3. ... (two or more, in order) on its own line, as the page shows it: a how-to's steps reach
    FinLit AI's answer as steps, not one run-on line (AI-CONTENT, 24 Dec 2026: CUR-15 "no steps in order"; content_hash "v7"). A lone "1." or
    numbers out of order are left as they are. Every other run of whitespace is still one space."""
    marks = list(_STEP.finditer(prose))
    keep, run = [], []
    for m in marks:
        n = int(m.group(1))
        if run and n == int(run[-1].group(1)) + 1:
            run.append(m)
            continue
        if len(run) >= 2:
            keep += run
        run = [m] if n == 1 else []
    if len(run) >= 2:
        keep += run
    for m in reversed(keep):
        prose = prose[:m.start()] + "\n" + m.group(1) + ". " + prose[m.end():]
    return prose


def chunks(doc: Dict[str, Any], as_of: str, sources_by_section: Optional[Dict[str, list]] = None) -> List[Dict[str, Any]]:
    out = []
    for i, s in enumerate(doc["sections"], 1):
        if s.get("held") or s.get("writing"):
            continue                                   # FinLit AI reads only what the page shows
        prose, rows = _text(s.get("body_html") or "")
        lead = _plain(s.get("lead") or "")
        out.append({
            "chunk_id": f"{doc['doc_id']}#{s['key']}",
            "doc_id": doc["doc_id"], "doc_title": doc["title"], "section_no": i, "section_key": s["key"], "section_title": s["title"],
            "access": s["access"], "as_of": as_of, "sources": (sources_by_section or {}).get(s["key"], []),
            "answer_line": lead, "text": prose, "table_rows": rows,
            "tokens_est": (len(lead.split()) + len(prose.split()) + sum(len(r.split()) for r in rows)) * 4 // 3,
        })
    return out


MAX_WORDS = 320          # a part longer than this is cut between paragraphs ...
PART_WORDS = 220         # ... into parts of about this many words
MIN_WORDS = 20           # a part shorter than this (a one-line intro) joins the next part of its section
TABLE_ROWS = 12          # a long table is cut into runs of this many rows, each with the table's header row again
_BOUNDARY = re.compile(r"<(h3|h4)\b[^>]*>([\s\S]*?)</\1>|<details\b[^>]*>([\s\S]*?)</details>", re.I)
_BLOCK_END = re.compile(r"(</p>|</table>|</ul>|</ol>|</dl>|</div>|<br\s*/?>)", re.I)
_SYMBOL = re.compile(r"href=[\"']/stocks/([A-Za-z0-9&._-]{1,24})[\"'/?#]")


def _plain(html: str) -> str:
    return " ".join(_unescape(re.sub(r"<[^>]+>", " ", glue(html))).split())


def _words(prose: str, rows: List[str]) -> int:
    return len(prose.split()) + sum(len(r.split()) for r in rows)


def _heading(html: str) -> str:
    """A sub-heading or a FAQ question as a reader sees it: "Why did BEL&#x27;s order book fall?" is "Why did BEL's order book fall?". A member who
    asks a FAQ's question word for word then matches its heading (ladder.written_for, search.is_asked and the search's FAQ-first lead read the
    stored heading as it is); 169 FAQ headings across the library carried an entity (AI-CONTENT, 24 Dec 2026). Pure: tested."""
    return _plain(html)                                # _plain reads as a reader sees it since "v6"; kept as its own name for the heading rule


def parts_of(html: str) -> List[Tuple[Optional[str], str]]:
    """A section's body as (heading, html) parts, in page order: the text before the first sub-heading (heading None), each <h3>/<h4> with what
    follows it up to the next boundary, and each <details> on its own (heading = its <summary>). Text after a drop-down and before the next heading
    stays with the last heading. Pure: tested."""
    html = html or ""
    out: List[Tuple[Optional[str], str]] = []
    heading: Optional[str] = None
    buf: List[str] = []
    pos = 0
    for m in _BOUNDARY.finditer(html):
        buf.append(html[pos:m.start()])
        if m.group(1):                                  # a sub-heading: what came before is one part; a new part starts
            out.append((heading, "".join(buf)))
            heading, buf = _heading(m.group(2)) or None, []
        else:                                           # a drop-down is a whole part of its own
            out.append((heading, "".join(buf)))
            buf = []
            inner = m.group(3)
            sm = re.search(r"<summary\b[^>]*>([\s\S]*?)</summary>", inner, re.I)
            title = _heading(sm.group(1)) if sm else ""
            out.append((title or heading, inner[sm.end():] if sm else inner))
        pos = m.end()
    buf.append(html[pos:])
    out.append((heading, "".join(buf)))
    return out


def _table_runs(html: str) -> List[str]:
    """A block holding a table of more than TABLE_ROWS body rows, cut into the text before the table and runs of TABLE_ROWS rows, each run a table of
    its own with the header row repeated (so a row is never read without its column names). Any other block comes back whole."""
    m = re.search(r"<table\b[^>]*>([\s\S]*?)</table>", html, re.I)
    if not m:
        return [html]
    trs = re.findall(r"<tr\b[^>]*>[\s\S]*?</tr>", m.group(1), re.I)
    head = [t for t in trs if "<th" in t.lower() and "<td" not in t.lower()]
    body = [t for t in trs if t not in head]
    if len(body) <= TABLE_ROWS:
        return [html]
    out = [html[:m.start()]] if _plain(html[:m.start()]) else []
    for i in range(0, len(body), TABLE_ROWS):
        out.append("<table>" + "".join(head) + "".join(body[i:i + TABLE_ROWS]) + "</table>")
    if _plain(html[m.end():]):
        out.append(html[m.end():])
    return out


def _long_table(html: str) -> bool:
    """Whether a part holds a table of more than TABLE_ROWS body rows (cut even when the part is short in words: the section chunks keep only the
    first TABLE_ROW_LIMIT rows of a table, the pieces keep them all)."""
    for t in re.findall(r"<table\b[^>]*>([\s\S]*?)</table>", html, re.I):
        if sum(1 for tr in re.findall(r"<tr\b[^>]*>[\s\S]*?</tr>", t, re.I) if "<td" in tr.lower()) > TABLE_ROWS:
            return True
    return False


def _split_long(html: str) -> List[str]:
    """A long part cut between paragraphs, tables and lists into runs of about PART_WORDS words (never inside a paragraph; a long table between its
    rows, with its header row again). A last run shorter than a third of PART_WORDS joins the run before it."""
    blocks, pos = [], 0
    for m in _BLOCK_END.finditer(html):
        if m.group(1).lower() == "</div>" or m.group(1).lower().startswith("<br"):
            continue
        blocks += _table_runs(html[pos:m.end()])
        pos = m.end()
    if html[pos:].strip():
        blocks += _table_runs(html[pos:])
    # task #777: a list longer than a run (a report's "Not covered here, and why") is cut between its items, never inside one
    cut: List[str] = []
    for b in blocks:
        if "<table" not in b.lower() and re.search(r"</li>", b, re.I) and _words(*_text(b)) > PART_WORDS:
            items = re.split(r"(?<=</li>)", b, flags=re.I)
            cut += [x for x in items if x.strip()]
        else:
            cut.append(b)
    blocks = cut
    runs: List[str] = []
    cur, n, has_table = "", 0, False
    for b in blocks:
        prose, rows = _text(b)
        w = _words(prose, rows)
        table = "<table" in b.lower()
        if cur and (n + w > PART_WORDS or (table and has_table)):      # two runs of one table never share a piece
            runs.append(cur)
            cur, n, has_table = "", 0, False
        cur, n, has_table = cur + b, n + w, has_table or table
    if cur:
        if runs and n < PART_WORDS // 3 and not (has_table and "<table" in runs[-1].lower()):
            runs[-1] += cur
        else:
            runs.append(cur)
    return runs or [html]


# Task #844 (PLAN B2): in these sections each risk and each driver is its own piece: a question about one risk finds it. In a pack page each is a
# row of a table (Risk · Most exposed · Why; Driver · What it means · The evidence), cut into one piece per row read with its column names; in a
# deep report (docs/learn-deep/STANDARD.md) each is an <h3> with its text, one piece per heading, never joined to its neighbour.
ITEM_SECTIONS = ("risk", "drivers")


def item_rows(html: str) -> Optional[Tuple[str, str, List[Tuple[str, str]]]]:
    """A part that is one table of items: (the text outside the table, the table's header row, [(the item's name, its row as written)]), else None
    (no table, more than one table, no header row, or fewer than two rows). Each row keeps its own HTML, so its words and company links are as on
    the page. Pure: tested."""
    m = re.findall(r"<table\b[^>]*>([\s\S]*?)</table>", html or "", re.I)
    if len(m) != 1:
        return None
    trs = re.findall(r"<tr\b[^>]*>[\s\S]*?</tr>", m[0], re.I)
    head = [t for t in trs if "<th" in t.lower() and "<td" not in t.lower()]
    items = []
    for tr in trs:
        if tr in head:
            continue
        cells = [_plain(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr, re.I)]
        if cells and cells[0]:
            items.append((cells[0], tr))
    if len(head) != 1 or len(items) < 2:
        return None
    outside = _plain(re.sub(r"<table\b[\s\S]*?</table>", " ", html, flags=re.I))
    return outside, head[0], items


def _join(first: Tuple[Optional[str], str], second: Tuple[Optional[str], str]) -> Tuple[Optional[str], str]:
    """Two parts made one: the first part's heading leads (else the second's), and a second heading that differs stays in the text, in bold, so no
    word of the page is lost (a short question of a FAQ joined to the next one keeps both questions)."""
    (h1, a), (h2, b) = first, second
    head = h1 or h2
    if h2 and h2 != head:
        b = f"<p><b>{h2}</b></p>" + b          # h2 is text of the page's own HTML already (entities as written there)
    return head, a + b


def pieces(doc: Dict[str, Any], as_of: str) -> List[Dict[str, Any]]:
    """Every readable section of the doc cut into pieces (see the module text). A section with no sub-headings and no more than MAX_WORDS words is one
    piece, the whole section. Held and still-being-written sections are skipped, as in chunks(). Pure: tested."""
    out: List[Dict[str, Any]] = []
    for i, s in enumerate(doc["sections"], 1):
        if s.get("held") or s.get("writing"):
            continue
        lead = _plain(s.get("lead") or "")
        made: List[Tuple[Optional[str], str]] = []
        for heading, html in parts_of(s.get("body_html") or ""):
            prose, rows = _text(html)
            if not prose and not rows:
                continue
            if _words(prose, rows) > MAX_WORDS or _long_table(html):
                runs = _split_long(html)
                made += [(heading, r) for r in runs]
            else:
                made.append((heading, html))
        if not made:
            made = [(None, "")]
        # a short part (a one-line intro, a stray sentence) joins the part after it in the same section, keeping the first heading it has
        merged: List[Tuple[Optional[str], str]] = []
        carry: Optional[Tuple[Optional[str], str]] = None
        for heading, html in made:
            if carry is not None:
                heading, html = _join(carry, (heading, html))
                carry = None
            prose, rows = _text(html)
            # in a risks or drivers section a part under its own heading is one risk or driver: it stays its own piece however short
            # (task #844; a deep report writes each one as <h3> and text, not as a table row)
            own_item = s["key"] in ITEM_SECTIONS and heading is not None
            if _words(prose, rows) < MIN_WORDS and len(made) > 1 and not own_item:
                carry = (heading, html)
                continue
            merged.append((heading, html))
        if carry is not None:
            if merged:
                merged[-1] = _join(merged[-1], carry)
            else:
                merged.append(carry)
        if s["key"] in ITEM_SECTIONS:        # each risk or driver its own piece (task #844)
            split: List[Tuple[Optional[str], str]] = []
            headed = sum(1 for h, _ in merged if h) >= 2          # a deep report: each risk or driver an <h3> and its text
            for heading, html in merged:
                # only a section that is one table of risks or drivers; a part under its own sub-heading is already one risk or driver,
                # and a table inside it lists companies, not items
                got = item_rows(html) if heading is None and len(merged) == 1 else None
                if got is None:
                    # a deep report's risk or driver says which industry and section it is about, as a table row's piece does, so
                    # "The rupee: exporters gain." is not read as the rupee of another industry (task #844, B7's note)
                    pre = f"<p>{doc['title']}, {s['title']}: {heading}.</p>" if headed and heading else ""
                    split.append((heading, pre + html))
                    continue
                outside, head, items = got
                for j, (name, tr) in enumerate(items):
                    pre = f"<p>{outside}</p>" if j == 0 and outside else ""
                    # the row says which industry it is about, so "Rupee" in Textiles is not read as "Rupee" in IT (a short row has no other
                    # context), and it is read with its column names (the header row again)
                    split.append((name, f"{pre}<p>{doc['title']}, {s['title']}: {name}.</p><table>{head}{tr}</table>"))
            merged = split
        total = len(merged)
        titles = [h or s["title"] for h, _ in merged]
        seen: Dict[str, int] = {}
        for n, (heading, html) in enumerate(merged, 1):
            prose, rows = _text(html)
            if n == 1 and lead:
                prose = (lead + " " + prose).strip()
            title = titles[n - 1]
            seen[title] = seen.get(title, 0) + 1
            if titles.count(title) > 1:
                title = f"{title} (part {seen[title]})"
            out.append({
                "piece_id": f"{doc['doc_id']}#{s['key']}~{n}", "piece_no": n, "pieces_in_section": total,
                "doc_id": doc["doc_id"], "doc_title": doc["title"], "section_no": i, "section_key": s["key"], "section_title": s["title"],
                "heading": title, "access": s["access"], "as_of": as_of, "text": prose, "table_rows": rows,
                "symbols": sorted(set(m.upper() for m in _SYMBOL.findall(html))),
                "tokens_est": _words(prose, rows) * 4 // 3,
            })
    return out


def embed_context(doc_title: str, section_title: str, heading: str) -> str:
    """A piece's context line for our own vectors, in words the model reads: 'FinLit Learn: IT - Software › Risks › 2. AI price cuts on routine
    work' (a heading equal to its section's title is said once). Pure: tested."""
    parts = [x for x in (doc_title, section_title, heading) if x]
    parts = [x for i, x in enumerate(parts) if i == 0 or x != parts[i - 1]]
    return "FinLit Learn: " + " › ".join(parts)


def embed_text(text: str, table_rows: Optional[List[str]]) -> str:
    rows = [t for t in (table_rows or []) if t]
    return (text or "") + ("\n" + "\n".join(rows) if rows else "")


def embed_sha(context: str, text: str) -> str:
    """The first 16 hex of the sha1 of what our model reads for a piece (context line and text): kept on the piece by the loader and on its vector
    by the own-embed job, so a piece the loader rewrote is embedded again and an unchanged one never is. Pure: tested."""
    import hashlib
    return hashlib.sha1((context + "\n" + text).encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


# Plain words -> doc slugs (spec 7: "retail inflation" to CPI, "factory output" to IIP, "tariffs" to Trade policy). doc.synonyms (the pack's
# doc_list_non_tree.csv) are added by the loader; these are the reference's own.
SYNONYMS = {
    "/learn/economy/cpi-inflation": ["retail inflation", "cpi", "food inflation", "core inflation", "inflation"],
    "/learn/economy/rbi-monetary-policy": ["repo", "rbi", "mpc", "rate hike", "rate cut", "policy rate"],
    "/learn/economy/iip": ["factory output", "industrial production", "iip"],
    "/learn/economy/gdp-and-gva": ["gdp", "growth rate", "gva"],
    "/learn/economy/trade-policy-and-tariffs": ["tariff", "tariffs", "section 301", "trade deal", "fta", "anti-dumping", "safeguard duty"],
    "/learn/economy/trade": ["exports", "imports", "trade deficit"],
    "/learn/economy/fpi-and-dii-flows": ["fii", "fpi", "dii", "foreign investors", "foreign selling"],
    "/learn/economy/rupee-and-forex-reserves": ["rupee", "usd inr", "forex reserves"],
    "/learn/economy/union-budget": ["budget"],
}
SECTION_HINTS = [
    (r"\b(what changed|latest|this month|this week|now)\b", ["changed", "glance", "now"]),
    (r"\b(which compan|who (are|is) the|largest|biggest)\b", ["cos", "peer"]),
    (r"\b(valuation|expensive|cheap|p/?e|p/?b)\b", ["val", "glance"]),
    (r"\b(risk|shock|what could go wrong)\b", ["risk"]),
    (r"\b(results?|quarter|q[1-4])\b", ["res", "num", "key"]),
    (r"\b(fii|dii|institution|superinvestor|who is buying|who\'s buying)\b", ["buy", "who", "own"]),
    (r"\b(order book|orders)\b", ["ob"]),
    (r"\b(next release|when is|next)\b", ["next", "cal", "glance"]),
    (r"\b(indicator|indicators)\b", ["ind"]),
    (r"\b(my |i hold|i own|portfolio)\b", ["you"]),
]


def route(question: str, company_to_doc: Optional[Dict[str, str]] = None, synonyms: Optional[Dict[str, List[str]]] = None) -> Tuple[List[str], List[str]]:
    q = (question or "").lower()
    docs: List[str] = []
    for doc, words in (synonyms or SYNONYMS).items():
        if any(re.search(r"\b" + re.escape(w.lower()) + r"\b", q) for w in words):
            docs.append(doc)
    for name, doc in (company_to_doc or {}).items():
        if name and re.search(r"\b" + re.escape(name.lower()) + r"\b", q) and doc not in docs:
            docs.append(doc)
    secs: List[str] = []
    for pat, keys in SECTION_HINTS:
        if re.search(pat, q):
            secs += [k for k in keys if k not in secs]
    return docs, (secs or ["glance", "changed"])
