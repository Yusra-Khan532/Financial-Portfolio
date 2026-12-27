"""Task #923 (the coordinator, 27 Dec 2026): the SEBI Regulation 52(4) disclosure read by its own shape, by rules (no model).

Every company with listed debt prints with its results a table of ratios "in compliance with Regulation 52(4)" (debt-equity, interest
cover, net worth ...), and a lender adds its sector's own (gross and net Stage 3, the capital ratio). Bajaj Finance's filing of 19 Oct 2026
prints it on its own page per basis ("... for Standalone financial results"): a head that repeats each date (the quarter and the half year
both end 30 September), and a ratio at a date printed ONCE per distinct date ("Gross NPA ... ratio 1.33% 1.59%"). The shared reader
(bank_results.read_table) borrowed the results statement's six-column head and refused every line; the registry then said "not printed".

The rules (the coordinator's rulings of 27 Dec):
- a page is this table's only when its first lines name the disclosure, its head repeats a date, and a ratio line prints one figure per
  distinct date; any other page is left to the shared reader;
- the basis is the table's own title ("for Standalone" / "for Consolidated"), never borrowed; both bases are kept, each named;
- the page's head names the filer or no company (a subsidiary's table inside the parent's filing is never the parent's);
- a ratio at a date: one figure per distinct date of an evenly repeating head, or one per column when the columns of one date agree;
  a flow ratio (an average, a margin) only when it fills every column;
- a figure a scan damaged ("214.0B%") is never repaired: the line is dropped;
- sanity, after the read: standalone and consolidated more than SPREAD points apart, net Stage 3 above gross, a capital ratio under
  CAR_FLOOR: held (left out, listed in the checks for the eye).
Pure functions: no database, no network. Built for any reader's labels, so the same table of a non-lender can be read later.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from . import bank_results as BR
from .bank_results import Label

REG52 = re.compile(r"regulation\s*52\s*\(\s*4\s*\)", re.I)
_STAND = re.compile(r"\bfor\s+(?:the\s+)?standalone\b", re.I)
_CONS = re.compile(r"\bfor\s+(?:the\s+)?consolidated\b", re.I)
_VERB = re.compile(r"\b(?:was|were|is|are|stood\s+at|at)\s*$", re.I)
_WORD = re.compile(r"[A-Za-z]{3,}")
_DECIMAL = re.compile(r"(?<![\w.,])\d{1,3}\.\d{1,2}%?(?![\w.,%])")
_COMPANY = re.compile(r"\b([A-Z][A-Za-z&.'-]*(?:\s+[A-Z&][A-Za-z&.'-]*){0,6})\s+(?:Limited|Ltd\.?)(?![A-Za-z])")
_NOT_FILER = re.compile(r"stock\s+exchange|\bBSE\b|\bNSE\b|depository|registrar|trustee|exchange\s+of\s+india", re.I)
SPREAD = 3.0        # points between standalone and consolidated gross Stage 3
CAR_FLOOR = 10.0    # % : a capital ratio below it is held for the eye
Skip = Callable[[str, str, Any], bool]


def companies(text: str) -> List[str]:
    """The company names ("... Limited", "... Ltd") written in a text, the exchanges and agents left out. Pure."""
    return [re.sub(r"\s+", " ", m.group(1)).strip().lower() for m in _COMPANY.finditer(text or "") if not _NOT_FILER.search(m.group(0))]


def filer(pages: Sequence[str]) -> Optional[str]:
    """The company the filing is of: the name most pages open with (their first 200 characters). None when no name leads alone. Pure."""
    c = Counter(n for p in pages for n in dict.fromkeys(companies(p[:200])))
    if not c:
        return None
    (top, k), *rest = c.most_common(2) + [("", 0)]
    return top if k > rest[0][1] else None


def _head_dates(head: str) -> List[date]:
    """The columns' dates: the head's line with the most dates (two at least; a title's own date is on another line). Pure."""
    best: List[date] = []
    for ln in head.splitlines():
        ds = [d for _, d in BR.dates_in(ln)]
        if len(ds) >= 2 and len(ds) > len(best):
            best = ds
    return best


def _hit(line: str, labels: Sequence[Label], at_date: Iterable[str], skip: Optional[Skip]) -> Optional[Tuple[str, Any, float, float]]:
    for kpi, pat, lo, hi in labels:
        m = pat.search(line)
        if m and not (skip and skip(kpi, line, (m, None))):
            return kpi, m, lo, hi
    return None


def _figures(line: str, m: Any) -> Tuple[str, List[Tuple[Optional[float], bool]]]:
    """The text after the label and its figures. The PDF can set a row's figures inside its printed formula ("Debt-Equity ratio {Debt
    securities+Borrowings (other than debt 3.34 3.18 securities)+ ...}/ Total Equity"): taken then only when the line holds no other digit
    than those plain decimals. Pure."""
    rest = BR._wordless(line[m.end():])
    figs = BR.tokens_pct(rest)
    if not figs:
        raw = line[m.end():]
        dec = _DECIMAL.findall(raw)
        if dec and not re.search(r"\d", _DECIMAL.sub(" ", raw)):
            rest = " ".join(dec)
            figs = BR.tokens_pct(rest)
    return rest, figs


def read(pages: Sequence[Any], filed: Optional[date], labels: Sequence[Label], at_date: Sequence[str], unit: Dict[str, str],
         skip: Optional[Skip] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The 52(4) table's values: (values, checks). `labels` as the shared reader's; `at_date`: the kpis that are ratios at a date (the rest
    of the labels are flow ratios, read only when they fill every column); `unit`: a kpi's unit when not "%". Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    who = filer(texts)
    got: Dict[Tuple[str, date, str], Dict[str, Any]] = {}
    seen: set = set()
    clash: set = set()
    tables = 0
    for n, page in enumerate(texts, 1):
        top = page[:700]
        m = REG52.search(top)
        if not m:
            continue
        lines = BR._lines(page, labels)
        first = next((i for i, ln in enumerate(lines) if _hit(ln, labels, at_date, skip)), None)
        if first is None:
            continue
        cols = _head_dates("\n".join(lines[:first]))
        dates = list(dict.fromkeys(cols))

        def short(ln: str) -> bool:
            h = _hit(ln, labels, at_date, skip)
            return bool(h and h[0] in at_date and len(_figures(ln, h[1])[1]) == len(dates))
        if len(dates) == len(cols) or not any(short(ln) for ln in lines[first:]):
            continue          # no date repeats, or every ratio line has a figure per column: the shared reader's shape (read_table)
        title = top[m.start():m.start() + 260]
        st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
        if st == co:
            drop("52(4) table: basis not printed")
            continue
        named = set(companies(top[:m.start() + 260]))
        if named and (who is None or named != {who}):
            drop("52(4) table: another company's")
            continue
        if any(not BR._quarter_end(d) for d in cols):
            drop("52(4) table: a column not at a quarter's end")
            continue
        if filed and any(d > filed for d in cols):
            drop("52(4) table: a date after the filing")
            continue
        basis = "standalone" if st else "consolidated"
        tables += 1
        even = len({cols.count(d) for d in dates}) == 1
        for ln in lines[first:]:
            h = _hit(ln, labels, at_date, skip)
            if not h:
                continue
            kpi, hit, lo, hi = h
            seen.add(kpi)
            raw_rest = ln[hit.end():]
            if BR._GARBLED.search(BR._wordless(raw_rest)):
                drop(f"{kpi}: a garbled figure")
                continue
            rest, figs = _figures(ln, hit)
            spans = [t.span() for t in BR._TOKEN.finditer(rest)]
            if spans and (_VERB.search(rest[:spans[0][0]]) or any(_WORD.search(rest[a[1]:b[0]]) for a, b in zip(spans, spans[1:]))):
                drop(f"{kpi}: a sentence, not a row")
                continue
            if kpi not in at_date:
                drop(f"{kpi}: a flow ratio, not read from this table yet")      # an average or a margin: by column kind, a later step
                continue
            if len(figs) == len(cols):
                by: Dict[date, set] = {}
                for d, (v, _pct) in zip(cols, figs):
                    by.setdefault(d, set()).add(v)
                if any(len(vs) > 1 for vs in by.values()):
                    drop(f"{kpi}: columns of one date disagree")
                    continue
                pairs = [(d, next(iter(by[d]))) for d in dates]
            elif len(figs) == len(dates) and even:
                pairs = [(d, v) for d, (v, _pct) in zip(dates, figs)]
            else:
                drop(f"{kpi}: {len(figs)} figures for {len(cols)} columns of {len(dates)} dates")
                continue
            for end, v in pairs:
                if v is None:
                    continue
                if not (lo <= v <= hi):
                    drop(f"{kpi}: outside the plausible range")
                    continue
                key = (kpi, end, basis)
                if key in clash:
                    continue
                if key in got and got[key]["value"] != v:
                    del got[key]
                    clash.add(key)
                    drop(f"{kpi}: two lines of one table disagree")      # which line is the ratio is not clear: neither is read
                    continue
                got.setdefault(key, {"kpi": kpi, "period": BR._label_of(end), "period_end": end, "value": v, "unit": unit.get(kpi, "%"),
                                     "page": n, "quote": BR._ROMAN.sub("", ln)[:300], "basis": basis})
    for k in at_date:
        if tables and k not in seen:
            drop(f"52(4) table: {k} not in it")
    return _sane(got, drop), checks


def _sane(got: Dict[Tuple[str, date, str], Dict[str, Any]], drop: Callable[[str], None]) -> List[Dict[str, Any]]:
    """The sanity checks (the coordinator, 27 Dec): a value that fails one is held, left out and named in the checks for the eye."""
    held: set = set()
    for (k, end, b), r in got.items():
        g = got.get(("gnpa", end, b))
        if k == "nnpa" and g and r["value"] > g["value"] + 1e-9:
            held |= {(k, end, b), ("gnpa", end, b)}
            drop(f"held: nnpa above gnpa, {r['period']} {b}")
        if k == "car" and r["value"] < CAR_FLOOR:
            held.add((k, end, b))
            drop(f"held: car under {CAR_FLOOR:g}%, {r['period']} {b}")
        if k == "gnpa" and b == "standalone":
            c = got.get(("gnpa", end, "consolidated"))
            if c and abs(c["value"] - r["value"]) > SPREAD:
                held |= {(k, end, b), ("gnpa", end, "consolidated")}
                drop(f"held: gnpa standalone and consolidated more than {SPREAD:g} points apart, {r['period']}")
    return sorted((r for key, r in got.items() if key not in held), key=lambda r: (r["kpi"], r["period_end"], r["basis"]))
