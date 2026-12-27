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


def _spaced(word: str) -> str:
    """A word's pattern that a scan's spaces inside it do not break ("Regul ati on", "Standa lone"). Pure."""
    return r"\s?".join(re.escape(c) for c in word)


REG52 = re.compile(_spaced("regulation") + r"\s*52\s*\(\s*4\s*\)", re.I)
_STAND = re.compile(r"\bfor\s+(?:the\s+)?" + _spaced("standalone") + r"\b", re.I)
_CONS = re.compile(r"\bfor\s+(?:the\s+)?" + _spaced("consolidated") + r"\b", re.I)
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_MONTH_SPACED = re.compile(r"\b(" + "|".join(_spaced(mo) for mo in _MONTHS) + r")\b", re.I)
_YEAR_SPACED = re.compile(r"\b2\s?0\s?(\d)\s?(\d)\b")


def unspace_dates(line: str) -> str:
    """A head line's dates with a scan's spaces taken out of the month and the year ("31 Ma rch 20 2 5" -> "31 March 2025") and its comma
    for a date's first dot ("31,03.2025"); no digit changed, nothing else touched. Pure."""
    line = re.sub(r"\b([0-3]\d),([01]\d)\.(20\d\d)\b", r"\1.\2.\3", line)          # a scan's comma for a date's first dot ("31,03.2025")
    line = _MONTH_SPACED.sub(lambda mo: re.sub(r"\s", "", mo.group(0)), line)
    return _YEAR_SPACED.sub(lambda mo: f"20{mo.group(1)}{mo.group(2)}", line)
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
        ds = [d for _, d in BR.dates_in(unspace_dates(ln))]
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


# a bracket holding both words and a figure with decimals: the PDF put some of the row's figures inside its label
_IN_LABEL = re.compile(r"\([^()]*(?:[A-Za-z]{2,}[^()]*\d\.\d|\d\.\d[^()]*[A-Za-z]{2,})[^()]*\)")
_PROOF = re.compile(r"(?:net\s*)?profit\s*after\s*tax|net\s*worth|total\s*income", re.I)
_NUM = re.compile(r"\d[\d,.]*\d|\d")


def _key(token: str) -> str:
    """A figure's digits alone, so that a scan's "12.447.17" and the statement's "12,447.17" are one figure. Pure."""
    return re.sub(r"\D", "", token)


def _fig(token: str) -> str:
    """A figure to compare by: its digits alone (as _key) and the count of digits after its last mark, so that "12.447.17" and "12,447.17"
    are one figure while "1,244.717", the same digits ten times smaller, is another (the coordinator, 27 Dec 2026). Pure."""
    tail = re.search(r"[.,](\d+)\D*$", token)
    return f"{_key(token)}/{len(tail.group(1)) if tail else 0}"


def head_holds(head: str, cols: Sequence[date]) -> bool:
    """Proof (i) for a jumbled head: every day, month and year of the borrowed columns is in it exactly as many times as the columns hold it
    ("ended30 ended ended30 30 September September 2026 30 September 2025 September 2025 2026" holds 30 Sep 2026 twice and 30 Sep 2025
    twice). Pure."""
    text = unspace_dates(head)
    want_day, want_mon, want_year = Counter(d.day for d in cols), Counter(d.month for d in cols), Counter(d.year for d in cols)
    if any(len(re.findall(rf"(?<!\d){y}(?!\d)", text)) != c for y, c in want_year.items()):
        return False
    if any(len(re.findall(rf"(?<![\d.]){dd}(?![\d.])", re.sub(r"(?<!\d)20\d\d(?!\d)", " ", text))) != c for dd, c in want_day.items()):
        return False
    return all(len(re.findall(_MONTHS[mo - 1][:3] + r"[a-z]*", text, re.I)) == c for mo, c in want_mon.items())


def proven_order(lines: Sequence[str], cols: Sequence[date], texts: Sequence[str], n: int) -> Optional[str]:
    """Proof (ii): a line of the jumbled table (net profit after tax, net worth or total income) with one figure per column gives, column by
    column, the figures of the filing's own consolidated statement on a page whose head was read, at the same dates as the borrowed
    columns, each figure found once, compared digit for digit with its decimals in the same place (_fig), and at least three of the line's
    figures different from each other (a line of one repeated figure proves no order). The proving line, else None. Pure."""
    for ln in lines:
        pm = _PROOF.search(ln)
        if not pm:
            continue
        figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
        if len(figs) != len(cols):
            continue
        keys = [_fig(t) for t in figs]
        if len(set(keys)) < 3:
            continue
        for k, page in enumerate(texts, 1):
            if k == n or REG52.search(page[:700]) or not _CONS.search(page[:700]) and "consolidated" not in page[:400].lower():
                continue
            head = "\n".join(page.splitlines()[:15])
            sdates = _head_dates(head)
            if len(sdates) < len(cols):
                continue
            for sl in page.splitlines():
                toks = [_fig(t) for t in _NUM.findall(sl)][-len(sdates):]
                if len(toks) == len(sdates) and all(toks.count(x) == 1 for x in keys):
                    return ln if [sdates[toks.index(x)] for x in keys] == list(cols) else None
    return None


def read(pages: Sequence[Any], filed: Optional[date], labels: Sequence[Label], at_date: Sequence[str], unit: Dict[str, str],
         skip: Optional[Skip] = None, loose: Optional[Dict[str, "re.Pattern[str]"]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The 52(4) table's values: (values, checks). `labels` as the shared reader's; `at_date`: the kpis that are ratios at a date (the rest
    of the labels are flow ratios, read only when they fill every column); `unit`: a kpi's unit when not "%"; `loose`: a kpi's words in any
    spelling a scan leaves ("Capital to risk-we ighted asset s ratio"): a table whose line has them but not the label says the line was
    not read, never that the ratio is not in it. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    who = filer(texts)
    got: Dict[Tuple[str, date, str], Dict[str, Any]] = {}
    seen: set = set()
    clash: set = set()
    tables = 0
    mentioned: set = set()
    std_cols: List[date] = []                 # the standalone table's columns, which a consolidated table with a jumbled head may borrow
    for page in texts:
        if REG52.search(page[:700]) and _STAND.search(page[:960]):
            lines = BR._lines(page, labels)
            first = next((i for i, ln in enumerate(lines) if _hit(ln, labels, at_date, skip)), None)
            std_cols = _head_dates("\n".join(lines[:first])) if first is not None else []
            if std_cols:
                break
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
        head = "\n".join(lines[:first])
        if not cols and std_cols and _CONS.search(top[m.start():m.start() + 260]) and not column_blocks(page):
            # the coordinator, 27 Dec 2026: a consolidated table whose head a scan jumbled takes the standalone table's columns only when
            # (i) its head holds the same dates as often and (ii) a line of it matches the filing's own consolidated statement column by column
            if not head_holds(head, std_cols):
                drop("52(4) table: a jumbled head that does not hold the standalone table's dates")
                continue
            proof = proven_order(lines, std_cols, texts, n)
            if not proof:
                drop("52(4) table: a jumbled head whose column order no line proves")
                continue
            cols = list(std_cols)
            dates = list(dict.fromkeys(cols))
            drop("52(4) table: head taken from the standalone table, its order proven by its own statement")
        if not cols:
            blocks = column_blocks(page)
            took = (_read_blocks(n, page, top, m, who, blocks, filed, labels, at_date, unit, skip, got, seen, drop) if blocks else
                    _read_grid(n, page, top, m, who, filed, labels, at_date, unit, skip, got, seen, drop))
            tables += took
            if took:
                mentioned |= {k for k, pat in (loose or {}).items() if pat.search(page)}
            continue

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
        mentioned |= {k for k, pat in (loose or {}).items() if pat.search(page)}
        even = len({cols.count(d) for d in dates}) == 1
        for ln in lines[first:]:
            h = _hit(ln, labels, at_date, skip)
            if not h:
                continue
            kpi, hit, lo, hi = h
            seen.add(kpi)
            raw_rest = ln[hit.end():]
            if _IN_LABEL.search(raw_rest) and re.search(r"\d\.\d", _IN_LABEL.sub(" ", raw_rest)):
                # figures both inside a bracket of words and after it ("(as per RBI 19.21% 19.16% guidelines) 19.75% ..."): which figure is
                # which column is a guess. A row whose figures are all inside a wrapped formula (Bajaj's debt-equity) is read as before.
                drop(f"{kpi}: figures inside its label")
                continue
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
            drop(f"52(4) table: {k} line not read" if k in mentioned else f"52(4) table: {k} not in it")
    return _sane(got, drop), checks


_SECTOR = re.compile(_spaced("sector") + r"\s*" + _spaced("specific"), re.I)
_BLOCK_HEAD = re.compile(r"^for\s+the\s+(quarter|half[\s-]*year|year|nine\s+months)(?:\s+ended)?\s*$", re.I)
# one cell of a column block, one line each: a figure, also one a scan damaged ("4.580.52", "21 .57%": counted as a cell, never read as a
# figure, since a value must give exactly one figure), or a cell of words ("Nil", "Not Applicable", a scan's "Not Aooticabte")
_VALUE = re.compile(r"^\(?-?\d[\d.,\s]*%?\s*\)?$|^(?:nil|n\.?a\.?|-|not\s+[a-z]{6,14})$", re.I)


def block_date(line: str) -> Optional[date]:
    """A column block's date line ("30 :June 2026", "30 June2026", "30June2025": a scan's colon and missing spaces mended, no digit changed),
    or None when the line is not one date alone. Pure."""
    t = re.sub(r"(\d)\s*:\s*(?=[A-Za-z])", r"\1 ", line.strip())
    t = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", " ", t)
    ds = BR.dates_in(t)
    alone = re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?,?\s+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}", t.strip())
    return ds[0][1] if len(ds) == 1 and alone else None


def column_blocks(page: str) -> List[Tuple[str, date, List[str]]]:
    """A table whose PDF text gives every label first and then each column on its own ("For the quarter ended / 30 June 2026 / 3.20 / Nil /
    ..."): [(kind, date, values)], each value one line, in the labels' order. Empty when the page is not of that shape. Pure."""
    raw = [re.sub(r"\s+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[Tuple[str, date, List[str]]] = []
    i = 0
    while i < len(raw):
        head = raw[i]
        j = i + 1
        if j < len(raw) and re.fullmatch(r"ended", raw[j], re.I):            # "For the quarter" / "ended" on two lines
            head, j = f"{head} ended", j + 1
        km = _BLOCK_HEAD.match(head)
        d = block_date(raw[j]) if km and j < len(raw) else None
        if not km or d is None:
            i += 1
            continue
        vals: List[str] = []
        k = j + 1
        while k < len(raw) and _VALUE.match(raw[k]):
            vals.append(raw[k])
            k += 1
        if vals:
            out.append((re.sub(r"[\s-]+", " ", km.group(1).lower()), d, vals))
        i = k
    return out


def _read_blocks(n: int, page: str, top: str, m: Any, who: Optional[str], blocks: List[Tuple[str, date, List[str]]], filed: Optional[date],
                 labels: Sequence[Label], at_date: Sequence[str], unit: Dict[str, str], skip: Optional[Skip],
                 got: Dict[Tuple[str, date, str], Dict[str, Any]], seen: set, drop: Callable[[str], None]) -> int:
    """The 52(4) table in column blocks (Bajaj Finance's filing of 30 Jul 2026, p.7). The labels come first and lose lines in the PDF (an EPS
    "Basic" line is gone while its figure is not), so a value is never paired by counting from the top. Two anchors only:
    - the table's last labels, when they are this reader's ratios printed with "%" ("(A) Gross NPA ... ratio" to "(D) Liquidity Coverage
      Ratio"), pair with the same number of last values of each block, every one of them printed with "%";
    - the table's first label, when it is this reader's and not a "%" ratio ("1. Debt-Equity ratio"), pairs with each block's first value,
      a plain number.
    Every block must hold the same number of values; blocks of one date must agree. Returns 1 when the table was read, else 0."""
    title = top[m.start():m.start() + 260]
    st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
    if st == co:
        drop("52(4) table: basis not printed")
        return 0
    named = set(companies(top[:m.start() + 260]))
    if named and (who is None or named != {who}):
        drop("52(4) table: another company's")
        return 0
    basis = "standalone" if st else "consolidated"
    full = max(len(v) for _, _, v in blocks)
    if len({len(v) for _, _, v in blocks}) != 1:
        # Bajaj Finance's filing of 3 Feb 2026: each quarter's block prints only the period's flows (5 values), the nine months' block every
        # line (14). Only the full blocks are read, and only when at least two hold every line; a short block is never paired by position.
        short = [(k, d, v) for k, d, v in blocks if len(v) < full]
        blocks = [(k, d, v) for k, d, v in blocks if len(v) == full]
        if len(blocks) < 2 or any(k == "quarter" for k, _, _ in blocks) or not all(k == "quarter" for k, _, _ in short):
            drop("52(4) table: column blocks of unequal length")
            return 0
    if any(not BR._quarter_end(d) for _, d, _ in blocks) or (filed and any(d > filed for _, d, _ in blocks)):
        drop("52(4) table: a column block's date not a quarter's end before the filing")
        return 0
    body = page[:page.find(blocks[0][2][0])] if blocks[0][2] else page
    # each label line as printed (never joined: a label without figures is the rule here), a scan's space inside a word read through
    # ("Capita l to risk"), and a Stage 3 label taken as the ratio only when its line says "ratio" (its figures must still carry "%")
    lines = [re.sub(r"(?<=[a-z]) (?=[a-z]\b)", "", re.sub(r"\s+", " ", ln).strip()) for ln in body.splitlines()]
    lines = [ln for ln in lines if ln and not re.match(r"^note\s*[:.·]?\s*$", ln, re.I)]
    cut = next((i for i, ln in enumerate(lines) if re.match(r"^for\s+the\s+(?:quarter|half|year|nine)", ln, re.I)), len(lines))
    lines = lines[:cut]                       # the labels end where the first column block begins

    def block_skip(kpi: str, line: str, hit: Any) -> bool:
        return "ratio" not in line.lower() if kpi in ("gnpa", "nnpa") else bool(skip and skip(kpi, line, hit))
    if len(blocks) < 2:
        drop("52(4) table: fewer than two column blocks")
        return 0
    # the tail: EVERY line after the table's "Sector specific equivalent ratio" line must be one of this reader's labels (an OCR'd "(BJ" or
    # "Capita l" read through), or nothing is paired from the end: a label the reader cannot see would shift every value (3 Feb 2026, p.7)
    sec = next((i for i, ln in enumerate(lines) if _SECTOR.search(ln)), None)
    tail: List[Tuple[str, str]] = []
    if sec is not None:
        hits = [(_hit(ln, labels, at_date, block_skip), ln) for ln in lines[sec + 1:]]
        if hits and all(h for h, _ in hits):
            tail = [(h[0], ln) for h, ln in hits]
        elif hits:
            drop("52(4) table: a line under the sector ratios not read")
    pairs: List[Tuple[str, str, int]] = []                   # (kpi, label line, index in a block)
    size = len(blocks[0][2])
    if tail and all(all(x.endswith("%") for x in v[size - len(tail):]) for _, _, v in blocks):
        pairs += [(k, ln, size - len(tail) + i) for i, (k, ln) in enumerate(tail)]
    elif tail:
        drop("52(4) table: the last values of a column block are not the ratios' (%)")
    # the head: the first numbered line after "Particulars", when it is this reader's and each block's first value is a plain number
    part = next((i for i, ln in enumerate(lines) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    first = next((ln for ln in lines[part + 1:] if re.match(r"^\d{1,2}[.)]\s", ln)), None) if part is not None else None
    h0 = _hit(first, labels, at_date, block_skip) if first else None
    if h0 and h0[0] not in {k for k, _ in tail} and all(not v[0].endswith("%") for _, _, v in blocks):
        pairs.append((h0[0], first, 0))
    for k, ln, idx in pairs:
        seen.add(k)
        if k not in at_date:
            continue
        lo, hi = next((lo, hi) for kk, _, lo, hi in labels if kk == k)
        by: Dict[date, set] = {}
        for _, d, v in blocks:
            f = BR.tokens_pct(v[idx])
            by.setdefault(d, set()).add(f[0][0] if len(f) == 1 else "?")
        for end, vs in by.items():
            if len(vs) > 1 or "?" in vs:
                drop(f"{k}: column blocks of one date disagree" if len(vs) > 1 else f"{k}: not one figure")
                continue
            v = next(iter(vs))
            if v is None:
                continue
            if not (lo <= v <= hi):
                drop(f"{k}: outside the plausible range")
                continue
            quote = f"{BR._ROMAN.sub('', ln)[:200]} | {end:%d %b %Y}: {blocks[[d for _, d, _ in blocks].index(end)][2][idx]}"
            got.setdefault((k, end, basis), {"kpi": k, "period": BR._label_of(end), "period_end": end, "value": v, "unit": unit.get(k, "%"),
                                             "page": n, "quote": quote, "basis": basis})
    return 1


# the basis printed on the table's head: "Particulars Standalone", also as a scan leaves the first word ("Pa hien la rs Consolidated")
_HEAD_BASIS = re.compile(r"^(?:particu\s?lars|[A-Za-z][A-Za-z ]{2,20})\s+(standalone|consolidated)\s*$", re.I)


_TABLE_ROW = re.compile(r"(?im)^[^\n]*\bratio\b[^\n]*?\d[\d,]*\.\d+\s*%?[^\n]*?\d[\d,]*\.\d+")


_WORTH = re.compile(r"net\s*wor\w{1,3}", re.I)                                       # "Networth", a scan's "NetworU"
_PROFIT_OR_DEBT = re.compile(r"(?:net\s*)?profit\s*after\s*tax|outstanding\s+debt", re.I)


def _page_basis(page: str) -> Optional[str]:
    head = page[:500]
    st = bool(re.search(r"\b" + _spaced("standalone") + r"\b", head, re.I))
    co = bool(re.search(r"\b" + _spaced("consolidated") + r"\b", head, re.I))
    return None if st == co else ("standalone" if st else "consolidated")


def _columns_matched(cells: Sequence[Tuple[date, str]], page: str) -> set:
    """The table's columns (by index) that one line of a statement page gives: every column that page prints is a column of the table at
    the same date with the same figure (_fig), in the same order, and at least three of those figures differ. Empty when no line does."""
    sdates = _head_dates("\n".join(page.splitlines()[:15]))
    if len(sdates) < 2:
        return set()
    best: set = set()
    for sl in page.splitlines():
        # only to compare (never to read a figure), a scan's space before a decimal point is closed: "25,894 .64" is 25,894.64
        toks = [_fig(t) for t in _NUM.findall(re.sub(r"(?<=\d) +(?=\.\d)", "", sl))][-len(sdates):]
        if len(toks) != len(sdates):
            continue
        got, i = [], 0
        for d, k in zip(sdates, toks):
            while i < len(cells) and cells[i] != (d, k):
                i += 1
            if i == len(cells):
                break
            got.append(i)
            i += 1
        if len(got) == len(sdates) and len({cells[j][1] for j in got}) >= 3 and len(got) > len(best):
            best = set(got)
    return best


def proven_basis(text: str, texts: Sequence[str], n: int) -> Optional[str]:
    """The basis of a 52(4) table that prints none, proven by its own figures (the coordinator, 27 Dec 2026): its net worth line and its
    net profit after tax or outstanding debt line each match the filing's statements on ONE basis (pages whose heading names that basis
    alone): every column a statement page prints is the table's at the same date with the same figure, in order (_columns_matched), and
    between them the two lines cover every column of the table. Neither line may match a page of the other basis; where both bases print
    the same figures, nothing is proven. The basis, else None. Pure: tested."""
    cols = _head_dates("\n".join(text.splitlines()[:15]))
    if len(cols) < 2:
        return None
    lines = {"worth": [], "other": []}
    for ln in text.splitlines():
        for kind, pat in (("worth", _WORTH), ("other", _PROFIT_OR_DEBT)):
            pm = pat.search(ln)
            if pm:
                figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
                if len(figs) == len(cols):
                    lines[kind].append(list(zip(cols, [_fig(t) for t in figs])))
    pages = [(b, t) for k, t in enumerate(texts, 1) if k != n and not REG52.search(t[:700]) for b in [_page_basis(t)] if b]
    for basis in ("standalone", "consolidated"):
        other = "consolidated" if basis == "standalone" else "standalone"
        found = {}
        for kind in ("worth", "other"):
            for cells in lines[kind]:
                if any(_columns_matched(cells, t) for b, t in pages if b == other):
                    return None                                   # the other basis prints it too: nothing is proven
                cover = set().union(*[_columns_matched(cells, t) for b, t in pages if b == basis] or [set()])
                if cover:
                    found[kind] = found.get(kind, set()) | cover
        if "worth" in found and "other" in found and found["worth"] | found["other"] == set(range(len(cols))):
            return basis
    return None


def page_columns(text: str) -> List[date]:
    """A 52(4) table page's column dates: its head line with the most dates, or, where the head prints each date on a line of its own (the
    grid, Shriram Finance's filing of 23 Oct 2026), those lines between "Particulars" and the first numbered row. Pure."""
    cols = _head_dates("\n".join(text.splitlines()[:15]))
    if len(cols) >= 2:
        return cols
    raw = [ln for ln in (re.sub(r"\s+", " ", x).strip() for x in text.splitlines()) if ln]
    part = next((i for i, ln in enumerate(raw) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    if part is None:
        return []
    first = next((i for i in range(part + 1, len(raw)) if re.match(r"^[0-9Il]{1,2}\s+[A-Za-z]", raw[i])), len(raw))
    return [d for d in (block_date(ln) for ln in raw[part:first]) if d]


def net_worth(text: str) -> List[Tuple[date, float, str]]:
    """The net worth line of a 52(4) table page, one figure per column: (date, crore, the line) for each date, its columns of one date
    agreeing; empty when the line, its figures or its columns are not all there. For the capital ratio's release rule only (the
    coordinator, 27 Dec 2026): never shown. Pure: tested."""
    cols = page_columns(text)
    if len(cols) < 2:
        return []
    for ln in text.splitlines():
        pm = _WORTH.search(ln)
        if not pm or re.search(r"=", ln):                     # a formula's note ("Net worth = Total equity - ...") is no row
            continue
        figs = [t for t in _NUM.findall(re.sub(r"\([^)]*\)", " ", ln[pm.end():])) if len(_key(t)) >= 4]
        if len(figs) != len(cols):
            continue
        by: Dict[date, float] = {}
        for d, t in zip(cols, figs):
            if t.count(".") > 1:                                  # a scan's "32.078.39": not read as a figure here
                return []
            v = float(t.replace(",", ""))
            if d in by and by[d] != v:
                return []
            by[d] = v
        return [(d, v, ln.strip()) for d, v in by.items()]
    return []


def table_pages(pages: Sequence[Any]) -> List[Dict[str, Any]]:
    """Each 52(4) table page of a filing (a page naming the regulation near its top, with a ratio row of figures: a letter or an auditor's
    report naming the regulation is no table): its page (from 1), its rows with figures, its head's column dates and the basis printed in
    its page's heading or title or on its head ("Particulars Standalone", also as a scan leaves it); where it prints none or both, the
    basis its own figures prove (proven_basis; "proven" true), else "none". Pure."""
    out = []
    for n, page in enumerate(pages, 1):
        text = str(page or "")
        m = REG52.search(text[:700])
        if not m or not _TABLE_ROW.search(text):
            continue
        title = text[:m.start() + 260]                        # the page's own heading counts too ("STATEMENT OF STANDALONE ... RESULTS")
        st = bool(re.search(r"\b" + _spaced("standalone") + r"\b", title, re.I))
        co = bool(re.search(r"\b" + _spaced("consolidated") + r"\b", title, re.I))
        if st == co:
            hb = {mo.group(1).lower() for mo in (_HEAD_BASIS.match(re.sub(r"\s+", " ", ln).strip()) for ln in text.splitlines()[:60]) if mo}
            st, co = "standalone" in hb, "consolidated" in hb
        rows = sum(1 for ln in text.splitlines() if len(re.findall(r"\d[\d,]*\.\d+", ln)) >= 2)
        basis, proven = ("standalone" if st else "consolidated"), False
        if st == co:
            basis = proven_basis(text, [str(p or "") for p in pages], n) or "none"
            proven = basis != "none"
        out.append({"page": n, "rows": rows, "dates": _head_dates("\n".join(text.splitlines()[:15])), "basis": basis, "proven": proven})
    return out


def unnamed_52_4(pages: Sequence[Any]) -> List[int]:
    """The pages (from 1) of a 52(4) table whose basis is printed neither in its page's heading or title nor on its head ("Particulars
    Standalone") and not proven by its own figures: no figure of theirs is read, by this reader or the shared one, since its basis would be
    a guess (Cholamandalam's filing of 30 Apr 2026, p.15). Pure."""
    return [t["page"] for t in table_pages(pages) if t["basis"] == "none"]


def proven_52_4(pages: Sequence[Any]) -> Dict[int, str]:
    """The pages (from 1) of a 52(4) table that prints no basis and whose own figures prove one, with that basis. Pure."""
    return {t["page"]: t["basis"] for t in table_pages(pages) if t["proven"]}


_PCT_CELL = re.compile(r"^-?\d[\d,]*\.\d+\s*%$")


def _read_grid(n: int, page: str, top: str, m: Any, who: Optional[str], filed: Optional[date], labels: Sequence[Label],
               at_date: Sequence[str], unit: Dict[str, str], skip: Optional[Skip], got: Dict[Tuple[str, date, str], Dict[str, Any]],
               seen: set, drop: Callable[[str], None]) -> int:
    """The sector ratios as a grid (Shriram Finance's filing of 23 Oct 2026, p.15): each head date on a line of its own, then under "Sector
    specific equivalent ratios" one "%" value a line, column by column, and only then the ratios' labels. Read only when every value is a
    "%" cell, their number is the columns times the labels exactly, every label after them is this reader's, and the order is proven: the
    head repeats a date (a half year's end is its second quarter's) and, read column by column, every label's values agree at each
    repeated date. Returns 1 when read, else 0. Pure."""
    raw = [re.sub(r"\s+", " ", ln).strip() for ln in page.splitlines()]
    raw = [ln for ln in raw if ln]
    sec = next((i for i, ln in enumerate(raw) if _SECTOR.search(ln)), None)
    if sec is None:
        return 0
    part = next((i for i, ln in enumerate(raw[:sec]) if re.match(r"^particu\s?lars\b", ln, re.I)), None)
    first_row = next((i for i, ln in enumerate(raw[:sec]) if part is not None and i > part and re.match(r"^[0-9Il]{1,2}\s+[A-Za-z]", ln)), None)
    if part is None or first_row is None:
        return 0
    cols = [d for d in (block_date(ln) for ln in raw[part:first_row]) if d]
    vals: List[str] = []
    i = sec + 1
    while i < len(raw) and _PCT_CELL.match(raw[i]):
        vals.append(raw[i].replace(" ", ""))
        i += 1

    def grid_skip(kpi: str, line: str, hit: Any) -> bool:
        return "ratio" not in line.lower() if kpi in ("gnpa", "nnpa") else bool(skip and skip(kpi, line, hit))
    names: List[Tuple[str, str]] = []
    while i < len(raw) and not re.match(r"^notes?\b", raw[i], re.I):
        h = _hit(re.sub(r"(?:\s*[`'’]+)?\s*\d{0,2}\s*$", "", raw[i]), labels, at_date, grid_skip)
        if not h:
            break
        names.append((h[0], raw[i]))
        i += 1
    if len(cols) < 2 or not vals or not names:
        return 0
    title = top[m.start():m.start() + 260]
    st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
    hb = next((mo.group(1).lower() for mo in (_HEAD_BASIS.match(ln) for ln in raw[part:first_row]) if mo), None)
    if st == co and hb:
        st, co = hb == "standalone", hb == "consolidated"
    if st == co:
        drop("52(4) table: basis not printed")
        return 0
    named = set(companies(top[:m.start() + 260]))
    if named and (who is None or named != {who}):
        drop("52(4) table: another company's")
        return 0
    if len(vals) != len(cols) * len(names) or i < len(raw) and not re.match(r"^notes?\b", raw[i], re.I):
        drop("52(4) table: the sector ratios' grid does not fit its labels")
        return 0
    if any(not BR._quarter_end(d) for d in cols) or (filed and any(d > filed for d in cols)):
        drop("52(4) table: a column not a quarter's end before the filing")
        return 0
    k = len(names)
    grid = [[vals[c * k + r] for c in range(len(cols))] for r in range(k)]          # column by column: row r, column c
    repeated = [d for d in dict.fromkeys(cols) if cols.count(d) > 1]
    agree = all(len({row[c] for c, d in enumerate(cols) if d == rd}) == 1 for row in grid for rd in repeated)
    if not repeated or not agree:
        drop("52(4) table: the sector ratios' grid order not proven")
        return 0
    basis = "standalone" if st else "consolidated"
    for (kpi, ln), row in zip(names, grid):
        seen.add(kpi)
        if kpi not in at_date:
            continue
        lo, hi = next((lo, hi) for kk, _, lo, hi in labels if kk == kpi)
        for c, end in enumerate(cols):
            f = BR.tokens_pct(row[c])
            if len(f) != 1 or f[0][0] is None:
                drop(f"{kpi}: not one figure")
                continue
            v = f[0][0]
            if not (lo <= v <= hi):
                drop(f"{kpi}: outside the plausible range")
                continue
            quote = f"{BR._ROMAN.sub('', ln)[:200]} | {end:%d %b %Y}: {row[c]}"
            got.setdefault((kpi, end, basis), {"kpi": kpi, "period": BR._label_of(end), "period_end": end, "value": v,
                                               "unit": unit.get(kpi, "%"), "page": n, "quote": quote, "basis": basis})
    return 1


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
