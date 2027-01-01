"""Task #762 (FinLit AI plan, step B4): every figure of an answer checked against what that answer read, before it is kept.

The answer's figures are found in its text (a number with its unit: "41.2%", "₹1,95,550 Cr", "18.3x", "₹2.4 lakh crore"; never a year, a quarter
or financial-year name, a date, a list number or a lone digit) and each is looked for in the tool results of the same answer (memory.tool_results_of:
the company cards read first, the reads made before the model and the model's own rounds). A figure is "found" when one of the numbers read, in
one of the scales a writer uses (as read; x100 for a fraction written as a percent; /100; rupees as thousand, lakh or crore; crore as lakh crore;
millions and billions), rounds or cuts to the figure as written. What is not found was worked out from what was read (a growth rate, a sum), came
from the web search, or is not in FinLit's data: it is said as "not found in what FinLit read", never called wrong.

What the member sees (the done event's `figureCheck`, components/Assistant.tsx): "12 of 14 figures found in the data FinLit read for this answer", opening
to each figure with where it was found (the FinLit page of that read) or that it was not found. Kept with the cached answer, so a repeat shows it too.

Removing (switch "ask_figure_check_hold", Console > Data health > Features, off until the counts show how often a worked-out figure is caught): a
point ("- ...") whose figure was not found is taken out of the answer, with a line saying how many points were left out and why. The lead line and
tables are never cut. Every fresh answer is counted (Redis ask:figcheck:<day>: answers, figures, found, notFound, cut), so the switch is turned on
numbers, not on a guess.

Pure functions, no model and no reading: a few milliseconds and well under 1 MB for an answer that read 200 KB (tests/test_ask_figcheck_762.py).
"""
from __future__ import annotations

import bisect
import hashlib
import json
from urllib.parse import quote
import logging
import math
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.figcheck")

FLAG = "ask_figure_check_hold"
COUNT_KEY = "ask:figcheck:{day}"
MAX_ITEMS = 40                 # figures listed under an answer (all are counted)
MAX_SOURCE_CHARS = 2_000_000   # the reads looked at, at most (an answer reads far less)
_flag = {"on": False, "at": 0.0, "read": False}
# Said at the end of an answer when the switch is on (or cannot be read) and the check itself could not run: the member is told the figures
# were not checked, never shown them as if they had been (fail closed, before launch).
NOT_CHECKED = "FinLit could not check this answer's figures against the data it read this time."

MONTHS = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
# a number as written: Indian or Western grouping, or plain; with its unit around it
_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
FIGURE = re.compile(
    r"(?P<pre>(?:₹|rs\.?\s?|inr\s?|\$|us\$)\s?)?"
    r"(?<![\w.,/-])(?P<sign>[-−+])?(?P<num>" + _NUM + r")(?!\d)"
    r"(?P<post>\s?(?:%|per\s?cent\b|percent\b|x\b|times\b|bps\b|basis points\b|lakh crore\b|lakh cr\b|l\s?cr\b|crore\b|cr\b|lakh\b|lac\b|"
    r"bn\b|billion\b|mn\b|million\b|tn\b|trillion\b|k\b))?", re.I)
SOURCE_NUM = re.compile(r"(?<![\w.])-?(?:" + _NUM + r")(?:[eE][-+]?\d+)?")
# a date or a clock time in a read ("2026-12-21", "2026-12-21T16:37:51.204+00:00", "15:59:02+05:30", "09:15"): never a figure's source. A read
# stamps the time it was made, so without this an answer's "37.5%" was "found" in a stamp whose seconds read 37.5 (test_ask_figcheck_762 failed
# about once in a few hundred runs, in whichever CI shard the clock fell that way). Each part is a fixed run of digits, so the text is read once.
SOURCE_TIME = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?(?:Z|[+-]\d{2}:?\d{2})?(?!\d)"
                         r"|(?<![\d.:])\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?(?![\d:])")
YEAR = re.compile(r"(19|20)\d\d")
DATE_AFTER = re.compile(r"^\s?(?:" + MONTHS + r")\b", re.I)
DATE_BEFORE = re.compile(r"\b(?:" + MONTHS + r")\.?\s?$", re.I)   # a month, never "Margin" or "Market"
# a table's rule line ("|---|", "| :-- |", "---"). One optional "|" and the spaces after it in one group, so a line of spaces is read once, not once per
# space (CodeQL polynomial-regex alert on #1800: "^\s*\|?\s*" let two runs of spaces share the same spaces)
TABLE_RULE = re.compile(r"^\s*(?:\|\s*)?:?-{2,}")
# a link's address (never a figure). The address stops at a space or a bracket, so text full of "](" is read once, not once per "](" (CodeQL
# polynomial-regex alert on #1800: the figure check now also reads text built from a member's request)
LINK = re.compile(r"\]\([^()\s]*\)|https?://\S+")


def _after_mark(line: str) -> str:
    r"""The line without its list number ("1."), bullet ("-", "*") or heading mark ("##") and the spaces after it, as the old pattern
    r"^\s*(?:\d{1,2}\.|[-*]|#+)\s+" did, but by plain code that reads each character once (CodeQL polynomial-regex alert on #1800: the figure
    check reads text built from a member's request, and a regex there took time growing with the square of a run of '#' or spaces). A mark
    with no space after it ("-5%", "#1", "12.5") is not a mark. Pure: tested."""
    n = len(line)
    i = 0
    while i < n and line[i].isspace():
        i += 1
    j = i
    if j < n and line[j] in "-*":
        j += 1
    elif j < n and line[j] == "#":
        while j < n and line[j] == "#":
            j += 1
    else:
        while j < n and j - i < 2 and line[j].isdecimal():     # what \d reads
            j += 1
        if j == i or j >= n or line[j] != ".":
            return line
        j += 1
    k = j
    while k < n and line[k].isspace():
        k += 1
    return line[k:] if k > j else line


def _value(num: str) -> float:
    return float(num.replace(",", ""))


def _decimals(num: str) -> int:
    return len(num.split(".", 1)[1]) if "." in num else 0


def figures_in(text: str) -> List[Dict[str, Any]]:
    """The figures an answer states, in order: {text (as written), value, decimals, unit, line (its line number), lead (on the lead line), table
    (in a table row)}. A year (2026), a quarter or year name (Q2, FY26, H1), a date (17 Dec), a list number ("1."), a lone digit, a figure in a link,
    are not figures to check. Pure: tested."""
    out: List[Dict[str, Any]] = []
    lead_at: Optional[int] = None
    for i, raw in enumerate((text or "").split("\n")):
        line = LINK.sub(" ", raw)
        s = line.strip()
        if not s or TABLE_RULE.match(s):
            continue
        is_table = s.startswith("|")
        marked = s.startswith(("- ", "* ", "#", "|")) or bool(re.match(r"^\d{1,2}\.\s", s))
        if lead_at is None and not marked:
            lead_at = i
        body = _after_mark(line)                                          # the list number, bullet or heading mark of the line (one pass)
        for m in FIGURE.finditer(body):
            num = m.group("num")
            pre, post = (m.group("pre") or ""), (m.group("post") or "").strip().lower()
            after = body[m.end():]
            if not post and re.match(r"[A-Za-z]", after):
                continue                                              # 3rd, 5G, 2W: a name, not a figure
            plain = num.replace(",", "")
            if len(plain.replace(".", "")) < 2 and not pre and not post:
                continue                                              # a lone digit ("3 companies") is not checked
            if YEAR.fullmatch(plain) and not pre and not post:
                continue
            if not pre and not post and (DATE_AFTER.match(after) or DATE_BEFORE.search(body[:m.start()])):
                continue                                              # 17 Dec, Dec 17
            out.append({"text": m.group(0).strip(), "value": _value(num), "decimals": _decimals(num), "unit": post, "money": bool(pre),
                        "line": i, "lead": i == lead_at, "table": is_table, "negative": (m.group("sign") or "") in ("-", "−")})
    return out


# the scales a figure as written can be of a number as read, by the figure's unit: a percent may be read as a fraction (x100), crore as rupees
# (x1e-7) or lakh crore (x1e5), lakh crore as crore (x1e-5), and so on. Only the few scales of the figure's own unit are tried, so a figure is not
# "found" by chance in a large read: with every scale for every figure, 40 of 41 random figures were "found" in 240 KB of random numbers; with
# these, none (tests/test_ask_figcheck_762.py), in 25 ms.
SCALES: Dict[str, Tuple[float, ...]] = {
    "%": (1.0, 100.0), "bps": (1.0, 1e4, 100.0),           # as read; a fraction (x100); bps as a fraction or as a percent
    "x": (1.0,),
    "lakh crore": (1.0, 1e-5, 1e-12),                      # as read; crore (FinLit's own unit); rupees
    "crore": (1.0, 1e-7, 1e5),                             # as read; rupees; lakh crore
    "lakh": (1.0, 1e-5, 100.0),                            # as read; rupees; crore
    "billion": (1.0, 1e-9, 0.01),                          # as read; units; crore
    "million": (1.0, 1e-6, 10.0),                          # as read; units; crore
    "trillion": (1.0, 1e-12, 1e-5),                        # as read; units; crore
    "k": (1.0, 1e-3),
    "money": (1.0,),                                       # a rupee or dollar amount with no unit (a share price): as read
    "": (1.0, 100.0, 0.01),                                # a plain figure (a ratio): as read, or a fraction and a percent of each other
}
UNIT_OF = {"%": "%", "per cent": "%", "percent": "%", "bps": "bps", "basis points": "bps", "x": "x", "times": "x", "lakh crore": "lakh crore",
           "lakh cr": "lakh crore", "crore": "crore", "cr": "crore", "lakh": "lakh", "lac": "lakh", "bn": "billion", "billion": "billion",
           "mn": "million", "million": "million", "tn": "trillion", "trillion": "trillion", "k": "k"}


def scale_key(unit: str, money: bool) -> str:
    """The SCALES row of a figure's unit as written ("per cent" -> "%", "l cr" -> "lakh crore"). Pure."""
    u = re.sub(r"\s+", " ", (unit or "").strip().lower())
    if u in ("l cr", "lcr"):
        u = "lakh crore"
    key = UNIT_OF.get(u, "")
    return key or ("money" if money else "")


DOC_READS = ("search_documents", "read_company_document", "search_company_filings")


def doc_pages(res: Any) -> List[Dict[str, Any]]:
    """Task #840 (plan D7): the filing pages inside a document read's result, each {link, page, document, filed, text}, so a figure is traced to
    its page and not only to the read. Any dict with a page number and its text counts; its link, document and date come from it or from the
    nearest dict above it that has them. Pure: tested."""
    try:
        data = json.loads(res) if isinstance(res, str) else res
    except (TypeError, ValueError):
        return []
    out: List[Dict[str, Any]] = []

    def walk(x: Any, ctx: Dict[str, Any]) -> None:
        if isinstance(x, dict):
            here = {**ctx, **{k: x[k] for k in ("link", "document", "filed") if isinstance(x.get(k), str)}}
            if isinstance(x.get("page"), int) and isinstance(x.get("text"), str) and here.get("link"):
                out.append({"link": here["link"], "page": x["page"], "document": here.get("document") or "",
                            "filed": here.get("filed") or "", "text": x["text"]})
                return
            for v in x.values():
                walk(v, here)
        elif isinstance(x, list):
            for v in x:
                walk(v, ctx)
    walk(data, {})
    return out


def filing_id(link: str) -> str:
    """The short id of a kept filing (the first 16 hex of its link's md5), as GET /api/filings/page and the /filing page read it. Pure: tested."""
    return hashlib.md5((link or "").encode("utf-8")).hexdigest()[:16]  # nosec B324 - an id, not a secret


class Sources:
    """The numbers an answer read, with the read each came from, sorted once per scale for quick look-ups. A filing read is split into one read per
    page (task #840, plan D7), so a figure found in it carries its document, date and page."""

    def __init__(self, reads: Sequence[Tuple[str, Dict[str, Any], Any]]):
        expanded: List[Tuple[str, Dict[str, Any], Any]] = []
        for name, args, res in reads:
            pages = doc_pages(res) if name in DOC_READS else []
            if pages:
                expanded += [(name, {**(args or {}), "_link": p["link"], "_page": p["page"], "_doc": p["document"], "_filed": p["filed"]}, p["text"])
                             for p in pages]
            else:
                expanded.append((name, args, res))
        reads = expanded
        self.reads: List[Tuple[str, Dict[str, Any]]] = []
        vals: List[Tuple[float, int]] = []
        seen = 0
        for idx, (name, args, res) in enumerate(reads):
            txt = res if isinstance(res, str) else json.dumps(res, default=str, ensure_ascii=False) if res is not None else ""
            if seen >= MAX_SOURCE_CHARS:
                break
            txt = txt[: MAX_SOURCE_CHARS - seen]
            seen += len(txt)
            self.reads.append((name, args or {}))
            for m in SOURCE_NUM.finditer(SOURCE_TIME.sub(" ", txt)):
                try:
                    v = abs(float(m.group(0).replace(",", "")))
                except ValueError:
                    continue
                if math.isfinite(v):
                    vals.append((v, len(self.reads) - 1))
        vals.sort()
        self.values = [v for v, _ in vals]
        self.owner = [o for _, o in vals]
        self.count = len(self.values)

    def find(self, value: float, decimals: int, scales: Sequence[float] = SCALES[""]) -> Optional[int]:
        """The read holding a number that, in one of `scales` (the figure's unit's row of SCALES), rounds or cuts to `value` at `decimals`
        places; None when no read does."""
        v = abs(value)
        unit = 10.0 ** (-decimals)
        for k in scales:
            lo, hi = (v - unit) / k, (v + unit) / k
            if lo > hi:
                lo, hi = hi, lo
            i = bisect.bisect_left(self.values, lo)
            while i < self.count and self.values[i] <= hi:
                c = self.values[i] * k
                if _same(c, v, decimals):
                    return self.owner[i]
                i += 1
        return None


def _same(c: float, v: float, decimals: int) -> bool:
    """c rounds or cuts to v at `decimals` places. Pure."""
    eps = 1e-9 * max(1.0, abs(v))
    if abs(round(c, decimals) - v) <= eps:
        return True
    f = 10 ** decimals
    return abs(math.floor(c * f + 1e-9) / f - v) <= eps


def check(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]], link_of=None) -> Dict[str, Any]:
    """Each figure of `text` against the reads. Returns {figures, found, notFound, items: [{text, found, source?: {label, to?}}], lines: the line
    numbers of points with a figure not found}. `link_of(name, args)` gives the FinLit page of a read ({label, to}) or None. Pure: tested."""
    figs = figures_in(text)
    src = Sources(reads)
    items: List[Dict[str, Any]] = []
    found = 0
    missing_lines: List[int] = []
    for f in figs:
        who = src.find(f["value"], f["decimals"], SCALES[scale_key(f["unit"], f["money"])]) if src.count else None
        it: Dict[str, Any] = {"text": f["text"][:40], "found": who is not None}
        if who is not None:
            found += 1
            name, args = src.reads[who]
            page = None
            if args.get("_link"):            # task #840 (D7): the filing page itself, the figure to highlight in the address
                from ..report_format import date_in
                day = date_in(str(args.get("_filed") or "")[:10]) if args.get("_filed") else ""
                label = ", ".join(x for x in (str(args.get("_doc") or "Filing"), day) if x) + f", p.{args['_page']}"
                page = {"label": label[:80], "to": f"/filing/{filing_id(args['_link'])}/{int(args['_page'])}?f={quote(f['text'][:40], safe='')}"[:199]}
            else:
                try:
                    page = link_of(name, args) if link_of else None
                except Exception:
                    page = None
            it["source"] = page or {"label": source_label(name, args)}
        elif not f["lead"] and not f["table"]:
            missing_lines.append(f["line"])
        items.append(it)
    return {"figures": len(figs), "found": found, "notFound": len(figs) - found, "items": items[:MAX_ITEMS],
            "lines": sorted(set(missing_lines)), "reads": len(src.reads)}


def unsourced_lines(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> List[int]:
    """The points with a figure found in no read and not worked out from two figures of the same line that were (task #961): "₹346.2 billion, up
    9.7% from ₹315.5 billion" keeps its 9.7% whether or not it was read. Pure: tested."""
    src = Sources(reads)
    by_line: Dict[int, List[Tuple[Dict[str, Any], bool]]] = {}
    for f in figures_in(text):
        ok = bool(src.count) and src.find(f["value"], f["decimals"], SCALES[scale_key(f["unit"], f["money"])]) is not None
        by_line.setdefault(f["line"], []).append((f, ok))
    out: List[int] = []
    for line, figs in by_line.items():
        have = [abs(f["value"]) for f, ok in figs if ok]
        pairs = [(a, b) for i, a in enumerate(have) for j, b in enumerate(have) if i != j]

        def worked(f: Dict[str, Any]) -> bool:
            v, d = abs(f["value"]), f["decimals"]
            made = [x for a, b in pairs for x in ((a - b), (a - b) * 100, *(((a / b - 1) * 100, a / b * 100, a / b) if b else ()))]
            return any(_same(abs(x), v, d) for x in made)

        if any(not ok and not f["lead"] and not f["table"] and not worked(f) for f, ok in figs):
            out.append(line)
    return sorted(out)


def source_label(name: str, args: Dict[str, Any]) -> str:
    """A read named for the member ("TCS: get ratios" -> "TCS ratios"). Pure."""
    from . import tools as T
    try:
        label = T.label(name, args or {})
    except Exception:
        label = ""
    label = re.sub(r"^(Reading|Looking up|Searching|Checking|Opening)\s+", "", label or "").strip()
    return label[:1].upper() + label[1:] if label else "FinLit's data"


# ---------------------------------------------------------------------------------------------------------------- the basis of a figure
# The upgrade plan's target "0 wrong or mixed-basis figures" and task #867 point 5 (HDFC Bank's profit given without saying it was standalone):
# get_financials says which statements its figures are (statementBasis, and otherBasis when both are stored) and the instructions ask that every
# profit, EPS and P/E figure name its basis; this checks the written answer does. A line with a profit or EPS figure needs "standalone" or
# "consolidated", a line with a P/E figure needs its period (TTM, trailing, a year); the line itself, its table's header row or the heading above
# it may say it, or one line of the answer may say it for all of them ("figures are consolidated").
PROFIT_EPS = re.compile(r"\b(?:net profits?|profits? after tax|pat|net income|eps|earnings per share)\b", re.I)
PE = re.compile(r"\bp/e\b|\bprice[- ]to[- ]earnings\b|\bpe (?:ratios?|multiples?|of|at)\b|\bpe\s*(?:\(|\d)", re.I)
STATEMENT = re.compile(r"\b(?:standalone|consolidated)\b", re.I)
PE_BASIS = re.compile(r"\b(?:ttm|trailing|fy ?\d{2,4}|forward|12[- ]months?|latest (?:year|quarter)|annuali[sz]ed|year[- ]end)\b", re.I)
ALL_BASIS = re.compile(r"\b(?:all |the |these )?(?:figures|profits?|numbers)(?: [\w ]{0,30})? (?:are|is) (?:the )?(?:standalone|consolidated)\b", re.I)
BASIS_SAID = "The profit and EPS figures in this answer are {basis}, as FinLit read them."
_HEAD = re.compile(r"^\s*(?:#{1,6}\s|\*\*[^*]+\*\*\s*:?\s*$|\d{1,2}\.\s+[A-Z][^|]{0,80}$)")


def basis_gaps(text: str) -> Dict[str, List[int]]:
    """The lines whose profit / EPS figure names no statement basis ("profit") and whose P/E figure names no period ("pe"). Pure: tested."""
    lines = (text or "").split("\n")
    out: Dict[str, List[int]] = {"profit": [], "pe": []}
    every = bool(ALL_BASIS.search(text or ""))
    head = ""          # the heading above, or the table's header row
    in_table = False
    for i, line in enumerate(lines):
        raw = line.strip()
        is_row = raw.startswith("|")
        if is_row and not in_table:
            head, in_table = raw, True
        elif not is_row:
            in_table = False
            if _HEAD.match(line):
                head = raw
        if not raw or TABLE_RULE.match(raw) or not FIGURE.search(LINK.sub("", raw)):
            continue
        ctx = f"{head} {raw}"
        if PROFIT_EPS.search(raw) and not every and not STATEMENT.search(ctx):
            out["profit"].append(i)
        if PE.search(raw) and not PE_BASIS.search(ctx):
            out["pe"].append(i)
    return out


def read_basis(reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Optional[str]:
    """The one statement basis of everything this answer read ("standalone" or "consolidated"), or None when it read none, or both (then the
    answer alone can say which figure is which). Pure: tested."""
    seen = set()
    for _, _, res in reads:
        body = res if isinstance(res, str) else json.dumps(res, default=str) if res is not None else ""
        seen.update(m.lower() for m in re.findall(r'"statement(?:Basis)?"\s*:\s*"(standalone|consolidated)"', body, re.I))
        if '"otherBasis"' in body:
            return None
    return next(iter(seen)) if len(seen) == 1 else None


def say_basis(text: str, gaps: Dict[str, List[int]], basis: Optional[str]) -> Tuple[str, bool]:
    """With the switch on: when profit or EPS lines name no basis and all FinLit read was one basis, one line saying which. Pure: tested."""
    if not gaps.get("profit") or basis not in ("standalone", "consolidated"):
        return text, False
    return text.rstrip() + "\n\n" + BASIS_SAID.format(basis=basis), True


# Task #867 (the owner's check of 22 Dec 2026): one answer said HDFC Bank's quarterly profit was "₹19.5 billion" and, further down, "₹195.1 billion",
# the figure FinLit's results hold (₹19,510 Cr). A call's "19.5 thousand crore" read as billions gives exactly that: a figure ten times off. An
# answer must never state one amount at two scales, so a money figure that is not found in what the answer read, while the same answer states a
# found figure 10, 100 or 1,000 times it (or a tenth, a hundredth, a thousandth), is that figure at the wrong scale: it is replaced by the found
# figure as the answer wrote it. Always on (not behind the cut switch): it changes no figure that the reads do not hold, only a slip of one that
# the answer itself states correctly elsewhere. The slipped figure has three significant digits at least, so two unrelated amounts (a dividend
# and a profit) are not taken for one by chance.
RUPEES = {"crore": 1e7, "lakh crore": 1e12, "lakh": 1e5, "billion": 1e9, "million": 1e6, "trillion": 1e12, "k": 1e3, "money": 1.0}
SLIP_POWERS = (1, 2, 3, -1, -2, -3)


def _amount(f: Dict[str, Any]) -> Optional[Tuple[str, float]]:
    """(unit key, the multiplier to rupees) of a money figure, or None: a figure with ₹, Rs or $ before it, or in crore or lakh (rupees by name)."""
    key = scale_key(f["unit"], f["money"])
    if key not in RUPEES or not (f["money"] or key in ("crore", "lakh crore", "lakh")):
        return None
    return key, RUPEES[key]


def scale_slips(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Tuple[str, List[Dict[str, str]]]:
    """The answer with each money figure that is a power-of-ten slip of another figure in the same answer replaced by that figure (see above),
    and the slips mended ([{"was", "now"}]). A figure is a slip only when it is not found in the reads and the other one is. Pure: tested."""
    figs = figures_in(text)
    if len(figs) < 2:
        return text, []
    src = Sources(reads)
    if not src.count:
        return text, []
    money = []
    for f in figs:
        a = _amount(f)
        if a:
            found = src.find(f["value"], f["decimals"], SCALES[scale_key(f["unit"], f["money"])]) is not None
            money.append((f, a, found))
    lines = text.split("\n")
    mended: List[Dict[str, str]] = []
    for f, (_, mult_f), found_f in money:
        if found_f or not f["value"] or len(re.sub(r"\D", "", f["text"]).lstrip("0")) < 3:
            continue                    # three significant digits at least ("19.5"), so a slip is never matched by chance
        for g, (_, mult_g), found_g in money:
            if g is f or not found_g or g["negative"] != f["negative"]:
                continue
            rupees_g = g["value"] * mult_g
            if any(_same(rupees_g / (10.0 ** k) / mult_f, f["value"], f["decimals"]) for k in SLIP_POWERS):
                line = lines[f["line"]]
                if f["text"] in line:
                    lines[f["line"]] = line.replace(f["text"], g["text"], 1)
                    mended.append({"was": f["text"], "now": g["text"]})
                break
    return ("\n".join(lines), mended) if mended else (text, [])


# Task #867 (the same answer, point 5): its profit figure named neither standalone nor consolidated. A profit figure the answer leaves unlabelled is
# labelled with the basis of the results read it is found in ("₹195.1 billion (standalone)"): the read's statementBasis, or otherBasis's when it
# is found only there. A figure not found in a read with a basis (a call's words alone) is left as written: its basis is not known, never guessed.
PROFIT = re.compile(r"\b(?:net profits?|profits? after tax|net income|PAT|earnings|profits?)\b", re.I)
BASIS_WORD = re.compile(r"\b(?:standalone|stand-alone|consolidated)\b", re.I)


def _basis_reads(reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> List[Tuple[str, "Sources"]]:
    """(basis, the read's numbers) for each read that names its statementBasis: the main figures, and otherBasis's apart from them. Pure."""
    out: List[Tuple[str, Sources]] = []
    for name, args, res in reads:
        try:
            got = json.loads(res) if isinstance(res, str) else res
        except (TypeError, ValueError):
            continue
        data = got.get("data") if isinstance(got, dict) and isinstance(got.get("data"), dict) else got
        if not isinstance(data, dict) or data.get("statementBasis") not in ("standalone", "consolidated"):
            continue
        other = data.get("otherBasis") if isinstance(data.get("otherBasis"), dict) else None
        main = {k: v for k, v in data.items() if k != "otherBasis"}
        out.append((data["statementBasis"], Sources([(name, args, json.dumps(main, default=str))])))
        if other and other.get("statementBasis") in ("standalone", "consolidated"):
            out.append((other["statementBasis"], Sources([(name, args, json.dumps(other, default=str))])))
    return out


def profit_basis(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Tuple[str, int]:
    """The answer with each unlabelled profit figure followed by its basis in brackets (see above), and how many were labelled. A line that
    already names a basis is left alone. Pure: tested."""
    bases = _basis_reads(reads)
    if not bases or not PROFIT.search(text or ""):
        return text, 0
    lines = text.split("\n")
    done = 0
    for f in figures_in(text):
        line = lines[f["line"]]
        if not _amount(f) or not PROFIT.search(line) or BASIS_WORD.search(line) or f["text"] not in line:
            continue
        keys = SCALES[scale_key(f["unit"], f["money"])]
        hit = [b for b, src in bases if src.find(f["value"], f["decimals"], keys) is not None]
        if len(set(hit)) != 1:
            continue                    # not found in a read with a basis, or found in both: nothing is said that is not known
        lines[f["line"]] = line.replace(f["text"], f"{f['text']} ({hit[0]})", 1)
        done += 1
    return ("\n".join(lines), done) if done else (text, 0)


# Task #867 point 5 (c) (the owner's check of 22 Dec 2026 asks for both bases when the company files both): when an answer gives a profit figure on
# one basis, and the results read it is found in also holds the other basis's figure for the same period (get_financials' otherBasis), and the
# answer names that other basis nowhere, one line under that figure gives it from FinLit's data: "- Consolidated net profit, Sep 2026: ₹20,403 Cr
# (FinLit's results)". Only once an answer, and only from the read: no figure is worked out or guessed.
OTHER_LINE = "- {basis} net profit, {period}: ₹{value} Cr (FinLit's results)"


def _indian(v: float) -> str:
    """₹ crore as FinLit writes it: Indian grouping, no decimals from 1,000 up (19,510; 1,95,104), else one decimal."""
    if abs(v) < 1000:
        return f"{v:,.1f}".rstrip("0").rstrip(".")
    n = str(int(round(abs(v))))
    head, tail = n[:-3], n[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("-" if v < 0 else "") + (head + "," + tail if head else tail)


def _profit_rows(data: Dict[str, Any]) -> Optional[Tuple[List[Any], List[Any]]]:
    pl = data.get("profitAndLoss") if isinstance(data.get("profitAndLoss"), dict) else None
    rows = (pl or {}).get("rows") if isinstance((pl or {}).get("rows"), dict) else None
    if not rows or not isinstance(rows.get("netProfit"), list) or not isinstance(pl.get("periods"), list):
        return None
    return pl["periods"], rows["netProfit"]


def both_bases(text: str, reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> Tuple[str, Optional[str]]:
    """The answer with the other basis's net profit for the same period under its first profit figure (see above), and the line added."""
    if not text or not PROFIT.search(text):
        return text, None
    named = {w.lower().replace("-", "") for w in BASIS_WORD.findall(text)}
    for name, args, res in reads:
        try:
            got = json.loads(res) if isinstance(res, str) else res
        except (TypeError, ValueError):
            continue
        data = got.get("data") if isinstance(got, dict) and isinstance(got.get("data"), dict) else got
        if not isinstance(data, dict) or data.get("statementBasis") not in ("standalone", "consolidated") or not isinstance(data.get("otherBasis"), dict):
            continue
        main, other = _profit_rows(data), _profit_rows(data["otherBasis"])
        o_basis = data["otherBasis"].get("statementBasis")
        if not main or not other or o_basis not in ("standalone", "consolidated") or o_basis in named:
            continue
        lines = text.split("\n")
        for f in figures_in(text):
            if not _amount(f) or not PROFIT.search(lines[f["line"]]):
                continue
            keys = SCALES[scale_key(f["unit"], f["money"])]
            for period, value in zip(*main):
                if not isinstance(value, (int, float)):
                    continue
                if Sources([(name, args, json.dumps(value))]).find(f["value"], f["decimals"], keys) is None:
                    continue
                theirs = dict(zip(*other)).get(period)
                if not isinstance(theirs, (int, float)):
                    return text, None
                line = OTHER_LINE.format(basis=o_basis.capitalize(), period=period, value=_indian(theirs))
                lines[f["line"] + 1:f["line"] + 1] = [line]
                return "\n".join(lines), line
    return text, None


# One place decides the basis line under an answer (the coordinator, 22 Dec 2026): with everything read on one basis and the switch on, B7's one
# line saying it (say_basis); with both bases read (otherBasis), the other basis's figure for the same period from the read (both_bases, always on:
# it adds a figure FinLit holds, never a guess).
def basis_line(text: str, gaps: Dict[str, List[int]], reads: Sequence[Tuple[str, Dict[str, Any], Any]], switch_on: bool) -> Tuple[str, Optional[str]]:
    """The answer with its basis line, and which was added: "both", "one" or None. Pure: tested."""
    basis = read_basis(reads)
    if basis is None:
        paired, line = both_bases(text, reads)
        if line:
            return paired, "both"
    if switch_on:
        said_text, said = say_basis(text, gaps, basis)
        if said:
            return said_text, "one"
    return text, None


LEFT_OUT = "{n} point{s} left out: {its} figure{fs} could not be found in what FinLit read for this answer."


def cut(text: str, result: Dict[str, Any]) -> Tuple[str, int]:
    """With the switch on: the points whose figure was not found taken out of the answer (never the lead line or a table), and one line saying how
    many and why. Returns (text, points cut). Pure: tested."""
    drop = set(result.get("lines") or [])
    if not drop:
        return text, 0
    lines = text.split("\n")
    kept = [l for i, l in enumerate(lines) if i not in drop or not re.match(r"^\s*(?:[-*]|\d{1,2}\.)\s+", l)]
    n = len(lines) - len(kept)
    if not n:
        return text, 0
    note = LEFT_OUT.format(n=n, s="" if n == 1 else "s", its="its" if n == 1 else "their", fs="" if n == 1 else "s")
    return "\n".join(kept).rstrip() + "\n\n" + note, n


def summary_line(result: Dict[str, Any]) -> str:
    """The line under an answer ("12 of 14 figures found in the data FinLit read for this answer"). Pure: tested."""
    n, f = int(result.get("figures") or 0), int(result.get("found") or 0)
    if not n:
        return ""
    if f == n:
        return f"All {n} figure{'s' if n != 1 else ''} found in the data FinLit read for this answer"
    return f"{f} of {n} figures found in the data FinLit read for this answer"


async def hold_on(pool) -> bool:
    """The switch, read at most once a minute. Fails closed: when it cannot be read (a loaded server, a database error) the last value read is
    kept, and if it was never read it counts as on, so a failed read never lets unchecked points through; it is tried again within 5 seconds."""
    if time.monotonic() - _flag["at"] < 60:
        return bool(_flag["on"])
    try:
        async with pool.acquire() as conn:
            _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        _flag["read"] = True
        _flag["at"] = time.monotonic()
    except Exception:
        log.warning("ask: the figure check switch could not be read; %s", "the last value is kept" if _flag["read"] else "it counts as on")
        if not _flag["read"]:
            _flag["on"] = True
        _flag["at"] = time.monotonic() - 55
    return bool(_flag["on"])


def reset() -> None:
    _flag["at"] = 0.0
    _flag["read"] = False


async def count(redis, result: Dict[str, Any], cut_points: int, tz) -> None:
    """One day's totals for the scorecard (Redis ask:figcheck:<day>, kept 120 days); never breaks an answer."""
    try:
        k = COUNT_KEY.format(day=datetime.now(tz).date().isoformat())
        async with redis.pipeline(transaction=False) as p:
            p.hincrby(k, "answers", 1)
            for f, v in (("figures", result.get("figures")), ("found", result.get("found")), ("notFound", result.get("notFound")), ("cut", cut_points),
                         ("noBasis", result.get("noBasis")), ("basisSaid", 1 if result.get("basisSaid") else 0)):
                if v:
                    p.hincrby(k, f, int(v))
            p.expire(k, 120 * 86400)
            await p.execute()
    except Exception:   # nosec B110 - a counter must never break an answer
        pass


def public(result: Dict[str, Any]) -> Dict[str, Any]:
    """What the done event carries: the counts, the line and the figures (no line numbers)."""
    return {"figures": result["figures"], "found": result["found"], "line": summary_line(result), "items": result["items"],
            **({"noBasis": result["noBasis"]} if result.get("noBasis") else {})}
