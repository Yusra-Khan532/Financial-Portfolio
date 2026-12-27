"""Task #820 (FinLit AI plan A10): the insider-trading and substantial-acquisition forms, read from the PDF a company files with the exchange.

Two forms, both laid down by SEBI, both read by rules alone (no outside model):

* **Form C** (SEBI Prohibition of Insider Trading Regulations 2015, Regulation 7(2) read with 6(2)): a trade by a promoter, a director, a key
  managerial person, a designated person or an immediate relative. One row per trade: securities held before, the number traded, its value, the
  securities held after, the dates and the mode.
* **Regulation 29(1)/29(2) of the SAST Regulations 2011**: an acquirer (with the persons acting in concert) crossing 5% or changing a holding of 5%
  or more by 2% or more. The holding before, the change and the holding after, each as a number of shares and a percentage of the share capital.

Every row is checked by the form's own arithmetic before it is kept, never guessed:

* Form C: the securities held before, plus or minus the number traded, must equal the securities held after, exactly.
* SAST: the shares before, plus or minus the change, must equal the shares after, exactly, on row (a) (shares carrying voting rights) or on row
  (e) (the total); when the change's number is unreadable, the percentages must agree instead (after - before = the change's percentage, within
  0.01 point) and the change is taken as after - before.

A form whose numbers do not add up (a scanned page read badly, a hand-filled form) gives no row: the reason is kept with the filing, so the team
sees how much is refused. What a filer writes beyond the facts (PAN, address, telephone) is never kept.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Sequence, Tuple

# ------------------------------------------------------------------ numbers and dates
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}
_DATE = re.compile(r"(?<![\d/.\-])(\d{1,2})(?:st|nd|rd|th)?[\s]*([./\-]|\s)[\s]*(\d{1,2}|[A-Za-z]{3,9})[,]?[\s]*\2?[\s]*(\d{4}|\d{2})(?![\d/.\-])")
_WORD_DATE = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")
_ORD_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\s+(?:of\s+)?([A-Za-z]{3,9}),?\s+(\d{4})\b")


def _year(y: str) -> int:
    n = int(y)
    return n + 2000 if n < 100 else n


def _mk(d: int, m: int, y: int) -> Optional[date]:
    try:
        out = date(y, m, d)
    except ValueError:
        return None
    return out if 2000 <= out.year <= 2100 else None


def _month(word: str) -> Optional[int]:
    return _MONTHS.get(word[:3].lower()) if word.isalpha() else None


def dates_in(text: str) -> List[Tuple[int, date]]:
    """Every date written in `text`, with where it starts: 09/06/2021, 19.03.2018, 26.12.19, 14-Aug-18, 13th January, 2023, March 07, 2024."""
    out: List[Tuple[int, date]] = []
    for m in _DATE.finditer(text):
        d, mid, y = m.group(1), m.group(3), m.group(4)
        if mid.isdigit():
            if m.group(2).isspace():            # "13 01 2023" is not a date anyone writes; a run of numbers in a table is not one either
                continue
            got = _mk(int(d), int(mid), _year(y))
        else:
            mo = _month(mid)
            got = _mk(int(d), mo, _year(y)) if mo else None
        if got:
            out.append((m.start(), got))
    for m in _WORD_DATE.finditer(text):
        mo = _month(m.group(1))
        got = _mk(int(m.group(2)), mo, int(m.group(3))) if mo else None
        if got and all(abs(p - m.start()) > 2 for p, _ in out):
            out.append((m.start(), got))
    for m in _ORD_DATE.finditer(text):
        mo = _month(m.group(2))
        got = _mk(int(m.group(1)), mo, int(m.group(3))) if mo else None
        if got and all(abs(p - m.start()) > 2 for p, _ in out):
            out.append((m.start(), got))
    out.sort()
    return out


# A count as forms write it: 1,51,54,326 (Indian), 1,515,432 (Western) or 1515432; a value may carry paise (1965250.00).
_NUM = re.compile(r"(?<![\w.,/\-])\(?(\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\)?(%?)(?![\w/]|[.,]\d|-\d)")


@dataclass
class Tok:
    pos: int
    value: float
    is_int: bool        # a whole number written without a decimal point or a percent sign
    pct: bool


def numbers_in(text: str) -> List[Tok]:
    out = []
    for m in _NUM.finditer(text):
        whole = m.group(1).replace(",", "")
        frac = m.group(2) or ""
        out.append(Tok(m.start(), float(whole + frac), not frac and not m.group(3), bool(m.group(3))))
    return out


def _drop_column_numbers(toks: List[Tok]) -> List[Tok]:
    """The column numbers printed under a form's headings (1 2 3 ... 14) would add up (1 + 2 = 3): a run of four or more consecutive small whole
    numbers is taken out before the rows are looked for."""
    drop = set()
    i = 0
    while i < len(toks):
        j = i
        while (j + 1 < len(toks) and toks[j].is_int and toks[j + 1].is_int and toks[j].value < 40
               and toks[j + 1].value == toks[j].value + 1):
            j += 1
        if j - i + 1 >= 4:
            drop.update(range(i, j + 1))
            i = j + 1
        else:
            i += 1
    return [t for k, t in enumerate(toks) if k not in drop]


# ------------------------------------------------------------------ what a row is
@dataclass
class Trade:
    form: str                         # pit_form_c | sast_29_1 | sast_29_2
    direction: str                    # acquired | disposed
    shares: int
    before_shares: int
    after_shares: int
    checked: str                      # shares | percent: which of the form's own sums agreed
    person: Optional[str] = None
    category: Optional[str] = None    # promoter | promoter_group | director | kmp | designated_person | employee | immediate_relative | other
    promoter: Optional[bool] = None
    how: Optional[str] = None         # purchase | sale | gift | esop | allotment | pledge | pledge_release | invocation | conversion | transfer | other
    mode: Optional[str] = None        # on market | off market | inter-se transfer | preferential allotment | ... as the form says, shortened
    value_rs: Optional[float] = None
    before_pct: Optional[float] = None
    after_pct: Optional[float] = None
    change_pct: Optional[float] = None
    trade_from: Optional[date] = None
    trade_to: Optional[date] = None
    intimated: Optional[date] = None
    company: Optional[str] = None     # the company as the form names it
    row: int = 0                      # the row's place in its file (0, 1, ...)


@dataclass
class Reading:
    form: Optional[str]               # the form found, or None
    trades: List[Trade] = field(default_factory=list)
    refused: Optional[str] = None     # why a form that was found gave no row


# ------------------------------------------------------------------ which form
FORM_C = re.compile(r"form\s*c\b|regulation\s*7\s*\(\s*2\s*\)|reg\.?\s*7\s*\(\s*2\s*\)|continual\s+disclosure", re.I)
SAST_HEAD = re.compile(r"regulation\s*29\s*\(\s*([12])\s*\)|reg\.?\s*29\s*\(\s*([12])\s*\)", re.I)
SAST_FORM = re.compile(r"name\s+of\s+the\s+target\s+company", re.I)


def which(text: str) -> Optional[str]:
    """pit_form_c, sast_29_1, sast_29_2 or None, from the words of the filing. A SAST disclosure is known by its form's first line (the target
    company); a Form C by its title or regulation."""
    if SAST_FORM.search(text):
        m = SAST_HEAD.search(text)
        return f"sast_29_{(m.group(1) or m.group(2))}" if m else "sast_29_2"
    if FORM_C.search(text) and re.search(r"prohibition\s+of\s+insider\s+trading|\bpit\b", text, re.I):
        return "pit_form_c"
    return None


# ------------------------------------------------------------------ words around a row
_HOW = (
    (re.compile(r"\binvo(?:ke|ked|cation)\b", re.I), "invocation"),
    (re.compile(r"\brevo(?:ke|ked|cation)\b|\brelease\b", re.I), "pledge_release"),
    (re.compile(r"\bpledge\b|\bencumbrance\b", re.I), "pledge"),
    (re.compile(r"\bgift\b", re.I), "gift"),
    (re.compile(r"\besops?\b|\besos\b|employee stock|stock option", re.I), "esop"),
    (re.compile(r"conversion\s+of\s+warrants|warrants?\s+into\s+equity", re.I), "conversion"),
    (re.compile(r"\ballot(?:ment|ted)\b|preferential|rights\s+issue|bonus", re.I), "allotment"),
    (re.compile(r"\b(?:buy|bought|purchased?)\b", re.I), "purchase"),
    (re.compile(r"\b(?:sell|sold|sale)\b", re.I), "sale"),
    (re.compile(r"\binter[\s-]*se\b|\btransfer\b|\btransmission\b", re.I), "transfer"),
    (re.compile(r"\bacqui(?:red|sition)\b", re.I), "purchase"),
    (re.compile(r"\bdispos(?:ed|al)\b", re.I), "sale"),
)
_MODE = (
    (re.compile(r"off[\s-]*market", re.I), "off market"),
    (re.compile(r"inter[\s-]*se", re.I), "inter-se transfer"),
    (re.compile(r"open\s+market|on[\s-]*market|market\s+(?:purchase|sale)|stock\s+exchange", re.I), "on market"),
    (re.compile(r"preferential", re.I), "preferential allotment"),
    (re.compile(r"rights\s+issue", re.I), "rights issue"),
    (re.compile(r"public\s+issue", re.I), "public issue"),
    (re.compile(r"\besops?\b|\besos\b", re.I), "ESOP"),
    (re.compile(r"\bgift\b", re.I), "gift"),
    (re.compile(r"conversion\s+of\s+warrants|warrants?\s+into\s+equity", re.I), "conversion of warrants"),
    (re.compile(r"encumbrance|pledge", re.I), "encumbrance"),
    (re.compile(r"transmission", re.I), "transmission"),
)
HOWS = tuple(dict.fromkeys([k for _, k in _HOW] + ["other"]))       # the kinds a row's "how" takes (the route's filter checks against them)
MODES = tuple(dict.fromkeys(k for _, k in _MODE))                   # the modes a row's "mode" takes
_CATEGORY = (
    (re.compile(r"promoter\s*group|member\s+of\s+(?:the\s+)?promoter", re.I), "promoter_group"),
    (re.compile(r"immediate\s+relative|relative\s+of", re.I), "immediate_relative"),
    (re.compile(r"\bpromoters?\b", re.I), "promoter"),
    (re.compile(r"\bkmp\b|key\s+managerial|company\s+secretary|chief\s+financial|\bcfo\b|\bceo\b", re.I), "kmp"),
    (re.compile(r"\bdirectors?\b|managing\s+director|chairman", re.I), "director"),
    (re.compile(r"designated\s+person", re.I), "designated_person"),
    (re.compile(r"\bemployees?\b", re.I), "employee"),
)


def _first(table, text: str) -> Optional[str]:
    best = None
    for rx, name in table:
        m = rx.search(text)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), name)
    return best[1] if best else None


def _kind(table, text: str) -> Optional[str]:
    """The first kind of the table (in its order: the specific before the general) that the text names."""
    for rx, name in table:
        if rx.search(text):
            return name
    return None


def _category(text: str) -> Optional[str]:
    for rx, name in _CATEGORY:          # in order: a promoter group member is not just a promoter; an immediate relative of a promoter is a relative
        if rx.search(text):
            return name
    return None


def _clean_name(raw: str) -> Optional[str]:
    s = " ".join(raw.replace("\n", " ").split()).strip(" ,.:;-")
    s = re.split(r"\s*(?:,|\bPAN\b|\bDIN\b|\bCIN\b)", s)[0].strip(" ,.:;-")
    if not s or len(s) < 4 or len(s) > 80 or re.search(r"\d|@", s):
        return None
    if len(s.split()) > 8:
        return None
    return s


def _name_before(text: str, pos: int) -> Optional[str]:
    """The trading person's name as the form writes it ("Name: Mukesh Kumar Mishra PAN: ..."), looked for before the row; never the PAN or address."""
    head = text[:pos]
    found = None
    for m in re.finditer(r"name\s*[:\-]\s*([\s\S]{3,80}?)\s*(?:,\s*)?(?:pan\b|pan\s*no|\n\s*pan|din\b|address)", head, re.I):
        found = m.group(1)
    if found is None:
        for m in re.finditer(r"([A-Z][A-Za-z.]+(?:\s+[A-Z][A-Za-z.]+){1,4})\s*,\s*PAN", head):
            found = m.group(1)
    return _clean_name(found) if found else None


def _signed_name(text: str) -> Optional[str]:
    m = re.search(r"name\s*(?:&|and)\s*signature\s*[:\-]\s*([^\n]{3,80})", text, re.I)
    return _clean_name(m.group(1)) if m else None


# ------------------------------------------------------------------ Form C
_HEADER_END = re.compile(r"etc\.?\s*\)|lot\s+size\)|notional\s+value|\bfrom\s+to\b", re.I)
# Where a Form C's table starts: the cover letter before it is prose, whose figures (rupees in crores, dates) must not be read as a row.
_FORM_C_START = re.compile(r"details\s+of\s+change\s+in\s+holding|form\s*c\b", re.I)
# Regulation numbers and list marks, blanked before the numbers are read: "Regulation 7 (2) read with 6(2)", "2(1)(i)".
_REFS = re.compile(r"regulations?\s*\d+[\s()\d,a-z]*?(?=\s*[\-–\]]|\s+read|\s+of|\s*$)|\d+\s*\(\s*\d+\s*\)(?:\s*\(\s*[ivx]+\s*\))?|\(\s*[ivx]+\s*\)", re.I | re.M)
# Where a row's own words end: the next headings or the form's notes.
_TAIL_END = re.compile(r"date\s+of|mode\s+of|etc\.?\s*[,)]|\bnote\s*:|details\s+of|name\s*[:,&]", re.I)
MIN_HOLDING = 100            # a row whose holding before and after are both under 100 shares is not read: stray digits add up too easily


def _blank(text: str, rx: re.Pattern) -> str:
    return rx.sub(lambda m: " " * len(m.group(0)), text)


def _pctlike(t: Tok) -> bool:
    return t.pct or (not t.is_int and t.value <= 100)


def _rows_after(toks: List[Tok], lo: int) -> bool:
    """Whether three whole numbers after `lo` add up as a row would (a cheap look before the full reading)."""
    ints = [t.value for t in toks if t.pos >= lo and t.is_int]
    return any(x + y == z or x - y == z for x, y, z in zip(ints, ints[1:], ints[2:]) if max(x, z) >= MIN_HOLDING) or \
        any(x + y == z or x - y == z for x, y, z in zip(ints, ints[1:], ints[3:]) if max(x, z) >= MIN_HOLDING)


def read_form_c(pages: Sequence[str]) -> Reading:
    """Every trade of a Form C file (one person, or many forms one after another as Dabur files them), from the pages' plain text.

    A row is three counts in the order the form prints them: held before, traded, held after (a percentage may sit between them, and the value of
    the trade between the traded number and the after). It is kept only when before + traded = after or before - traded = after, exactly, and
    the holding is at least MIN_HOLDING shares. Only the text after the form's title is read (never the cover letter's prose)."""
    out: List[Trade] = []
    company = None
    started = False
    for page in pages:
        text = page or ""
        mc = re.search(r"name\s+of\s+the\s+company\s*[:\-][ \t]*([^\n]{3,120})", text, re.I)
        if mc and company is None and not re.search(r"\bisin\b", mc.group(1), re.I):
            company = " ".join(mc.group(1).split()).strip(" ,.")
        ms = _FORM_C_START.search(text)
        if ms is None and not started:
            continue
        started = True
        clean = _blank(text, _REFS)
        every = _drop_column_numbers(numbers_in(clean))
        # The form's rows follow its title; some files print the title at the end of the page's text (Dabur's later pages), so a page whose
        # rows are not after the title is read from its top, but never a page that also carries the cover letter's prose (a salutation).
        lo = ms.start() if ms is not None else 0
        if ms is not None and not _rows_after(every, lo) and not re.search(r"dear\s+(?:sir|madam)|yours\s+(?:faithfully|truly|sincerely)", text, re.I):
            lo = 0
        toks = [t for t in every if t.pos >= lo]
        used_to = -1
        for a, before in enumerate(toks):
            if not before.is_int or a <= used_to:
                continue
            # the traded count: the next whole number after the percentage (a nil holding's percentage is sometimes printed "0")
            b = next((k for k in range(a + 1, len(toks)) if not _pctlike(toks[k]) and not (toks[k].is_int and toks[k].value == 0)), None)
            if b is None or not toks[b].is_int or toks[b].value <= 0:
                continue
            traded = toks[b]
            cands = [k for k in range(b + 1, min(len(toks), b + 6)) if not _pctlike(toks[k])][:2]
            for c in cands:
                after = toks[c]
                if not after.is_int:
                    continue
                if before.value + traded.value == after.value:
                    direction = "acquired"
                elif before.value - traded.value == after.value:
                    direction = "disposed"
                else:
                    continue
                if max(before.value, after.value) < MIN_HOLDING:
                    continue
                mid = [toks[k] for k in range(b + 1, c)]
                value = mid[0].value if mid and mid[0].value >= 1 else None
                pcts = [t.value for t in toks[a + 1:min(len(toks), c + 3)] if _pctlike(t)]
                head = text[max(lo, before.pos - 160):before.pos]
                cut = [m.end() for m in _HEADER_END.finditer(head)]
                head = head[cut[-1]:] if cut else head
                tail = text[before.pos:min(len(text), after.pos + 260)]
                stop = _TAIL_END.search(tail, after.pos - before.pos)
                tail = tail[:stop.start()] if stop else tail          # never the column headings that follow ("... ESOPs etc.")
                # the row's dates: after its holding, before the next row's first count or the next headings
                nxt = next((t.pos for t in toks[c + 1:] if t.is_int and t.value >= MIN_HOLDING), len(text))
                end = _TAIL_END.search(text, after.pos)
                dts = [d for _, d in dates_in(text[after.pos:min(nxt, end.start() if end else len(text), after.pos + 260)])]
                trade = Trade(
                    form="pit_form_c", direction=direction, shares=int(traded.value), before_shares=int(before.value),
                    after_shares=int(after.value), checked="shares", value_rs=value,
                    person=_name_before(text, before.pos) or _signed_name(text),
                    category=_category(head), how=_kind(_HOW, tail), mode=_first(_MODE, tail),
                    before_pct=pcts[0] if len(pcts) >= 1 else None, after_pct=pcts[-1] if len(pcts) >= 2 else None,
                    trade_from=dts[0] if len(dts) >= 1 else None, trade_to=dts[1] if len(dts) >= 2 else None,
                    intimated=dts[2] if len(dts) >= 3 else None, company=company, row=len(out))
                trade.promoter = trade.category in ("promoter", "promoter_group") if trade.category else None
                if trade.how in ("purchase", "sale"):       # the words must not contradict the sum
                    trade.how = "purchase" if direction == "acquired" else "sale"
                out.append(trade)
                used_to = c
                break
    if out:
        return Reading("pit_form_c", out)
    return Reading("pit_form_c", [], "no row of the form adds up (held before +/- traded = held after)")


# ------------------------------------------------------------------ SAST Regulation 29
_COLS = re.compile(r"\s{2,}")
_VALUE = re.compile(r"^\(?-?[\d,]+(?:\.\d+)?%?\)?$|^nil$|^-$|^n\.?a\.?$", re.I)


def _cell(s: str) -> Tuple[Optional[float], bool]:
    """(value, is_count) of one column's text: '16,25,84,665' -> (162584665, True); '(2.31%)' -> (-2.31, False); 'NIL' or '-' -> (0, True)."""
    t = s.strip()
    if re.match(r"^(nil|-|n\.?a\.?)$", t, re.I):
        return 0.0, True
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-")
    core = t.strip("()-").rstrip("%")
    if not re.fullmatch(r"\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?", core):
        return None, False
    v = float(core.replace(",", ""))
    is_count = "." not in core and not t.rstrip(")").endswith("%")
    return (-v if neg else v), is_count


def _values(line: str) -> List[str]:
    """The columns at the right of a layout line that are numbers (or NIL / -), left to right."""
    parts = [p for p in _COLS.split(line.strip()) if p]
    vals: List[str] = []
    for p in reversed(parts[1:] if len(parts) > 1 else []):
        if _VALUE.match(p.strip()):
            vals.append(p.strip())
        else:
            break
    if not vals and len(parts) >= 1:     # a line that is only numbers ("   16,82,49,038    64.72%    64.72%")
        if all(_VALUE.match(p.strip()) for p in parts):
            vals = list(reversed(parts))
    return list(reversed(vals))


def _row(lines: List[str], start: int) -> Optional[Tuple[Optional[float], Optional[float]]]:
    """(count, percent) of the row whose label is on lines[start]: its own numbers, else those of the line before it (layouts put a wrapped
    label's numbers on the label's first line or its last)."""
    for k in (start, start - 1, start + 1):
        if not (0 <= k < len(lines)):
            continue
        if k != start and re.match(r"^\s*[a-e]\)", lines[k]):
            continue
        vals = _values(lines[k])
        if not vals:
            continue
        cnt, is_count = _cell(vals[0])
        pct = _cell(vals[1])[0] if len(vals) >= 2 else None
        return (cnt if is_count else None), pct
    return None


_SEC_BEFORE = re.compile(r"before\s+the\s+(?:acquisition|disposal|sale)", re.I)
_SEC_CHANGE = re.compile(r"details\s+of\s+(?:the\s+)?(?:acquisition|sale|disposal)(?!.{0,40}as\s+follows)", re.I)
_SEC_AFTER = re.compile(r"after\s+the\s+(?:acquisition|disposal|sale)", re.I)
_SEC_END = re.compile(r"mode\s+of\s+(?:acquisition|sale|disposal)", re.I)
_ROW_A = re.compile(r"^\s*(?:total\s*\(\s*a\s*\)|a\)\s*shares)", re.I)
_TOTAL_A = re.compile(r"total\s*\(\s*a\s*\)", re.I)
_ROW_E = re.compile(r"^\s*e\s*\)\s*total|^\s*total\s*\(\s*a\s*\+", re.I)


def _section(lines: List[str], lo: int, hi: int) -> dict:
    """Row (a) and row (e) of one part of the form: a 'Total (a)' line wins over the a) line (a holding listed person by person)."""
    out: dict = {}
    for k in range(lo, hi):
        if _TOTAL_A.search(lines[k]):
            r = _row(lines, k)
            if r and r[0] is not None:
                out["a"] = r
                break
    if "a" not in out:
        for k in range(lo, hi):
            if _ROW_A.match(lines[k]):
                r = _row(lines, k)
                if r:
                    out["a"] = r
                break
    for k in range(lo, hi):
        if _ROW_E.match(lines[k]):
            r = _row(lines, k)
            if r:
                out["e"] = r
            break
    return out


def _field_lines(lines: List[str], label: re.Pattern, stop: re.Pattern, span: int = 6) -> List[str]:
    """The text right of a label in the form's two-column table, one piece per line, over the label's wrapped lines until the next label.
    Layout text keeps the value column where the page has it: its start on the label's line (or the first line that has one) marks where the
    value column begins on the lines below, so a label wrapped with a double space ("Concert  (PAC) with the acquirer") is not read as a value."""
    for k, ln in enumerate(lines):
        m = label.search(ln)
        if not m:
            continue
        out: List[str] = []
        vx: Optional[int] = None
        rest = ln[m.end():]
        chunks = [c for c in _COLS.split(rest) if c.strip()]
        if chunks and not re.match(r"^\s{2,}", rest):
            chunks = chunks[1:]                         # the label's own continuation on this line
        if chunks:
            vx = ln.index(chunks[0], m.end())
            out.append(" ".join(" ".join(chunks).split()))
        for j in range(k + 1, min(len(lines), k + span)):
            raw = lines[j].rstrip()
            if stop.search(raw):
                break
            if not raw.strip():
                continue
            if vx is not None:
                if len(raw) > vx - 2 and not raw[:max(0, vx - 2)].strip():
                    out.append(" ".join(raw.split()))
                elif len(raw) > vx - 2 and raw[vx - 3:vx - 1].strip() == "":
                    out.append(" ".join(raw[vx - 2:].split()))
                continue
            parts = [p for p in _COLS.split(raw.strip()) if p]
            if len(raw) - len(raw.lstrip()) >= 20:      # a value alone on its line, far right
                vx = len(raw) - len(raw.lstrip())
                out.append(" ".join(raw.split()))
            elif len(parts) >= 2:
                vx = raw.index(parts[1])
                out.append(" ".join(" ".join(parts[1:]).split()))
        return [o for o in out if o]
    return []


def _field(lines: List[str], label: re.Pattern, stop: re.Pattern, span: int = 6) -> Optional[str]:
    got = " ".join(_field_lines(lines, label, stop, span))
    return got or None


_LABELS = re.compile(r"name\s+of\s+the\s+target|name\(?s?\)?\s+of\s+the\s+acquirer|whether\s+the\s+acquirer|name\(?s?\)?\s+of\s+the\s+stock|details\s+of\s+the"
                     r"|mode\s+of|salient\s+features|date\s+of\s+acquisition|equity\s+share|total\s+diluted|before\s+the|after\s+the", re.I)


def read_sast(layout_pages: Sequence[str], plain_pages: Sequence[str] = ()) -> Reading:
    """The first Regulation 29 form of a file, from the pages' layout text (pypdf extraction_mode="layout": the columns stay on their rows)."""
    text = "\n".join(layout_pages)
    form = which(text) or which("\n".join(plain_pages)) or "sast_29_2"
    lines = text.split("\n")
    tc = next((k for k, ln in enumerate(lines) if SAST_FORM.search(ln)), None)
    if tc is None:
        return Reading(form, [], "the Regulation 29 table (Name of the Target Company) was not found")
    lines = lines[tc:]

    def at(rx: re.Pattern, frm: int = 0) -> Optional[int]:
        return next((k for k in range(frm, len(lines)) if rx.search(lines[k])), None)

    b = at(_SEC_BEFORE)
    c = at(_SEC_CHANGE, (b or 0) + 1)
    a = at(_SEC_AFTER, (c or 0) + 1)
    end = at(_SEC_END, (a or 0) + 1) or len(lines)
    if b is None or c is None or a is None:
        return Reading(form, [], "the before / acquisition / after parts of the table were not found")
    before, change, after = _section(lines, b, c), _section(lines, c, a), _section(lines, a, end)

    trade = None
    for key in ("a", "e"):
        if key not in before or key not in after:
            continue
        (b_n, b_p), (a_n, a_p) = before[key], after[key]
        ch_n, ch_p = change.get(key, (None, None))
        if b_n is None or a_n is None or b_n == a_n:
            continue
        diff = a_n - b_n
        if ch_n is not None and ch_n != 0 and abs(ch_n) == abs(diff):
            trade = (key, b_n, a_n, abs(diff), b_p, a_p, ch_p, "shares")
            break
    if trade is None:                     # the change's count unreadable: the percentages must agree
        for key in ("e", "a"):
            if key not in before or key not in after:
                continue
            (b_n, b_p), (a_n, a_p) = before[key], after[key]
            ch_p = change.get(key, (None, None))[1]
            if None in (b_n, a_n, b_p, a_p, ch_p) or b_n == a_n:
                continue
            if abs(abs(a_p - b_p) - abs(ch_p)) <= 0.01 + 1e-9 and (a_p - b_p) * (a_n - b_n) > 0:
                trade = (key, b_n, a_n, abs(a_n - b_n), b_p, a_p, ch_p, "percent")
                break
    if trade is None:
        return Reading(form, [], "the holding before and after do not differ by the change the form states")
    key, b_n, a_n, n, b_p, a_p, ch_p, checked = trade
    company = _field(lines, re.compile(r"name\s+of\s+the\s+target\s+company(?:\s*\(\s*tc\s*\))?", re.I), _LABELS)
    acquirers = [p for p in _field_lines(lines, re.compile(r"name\(?s?\)?\s+of\s+the\s+acquirer", re.I), _LABELS, span=30)
                 if not re.fullmatch(r"(?:acquirers?|acquirer\(s\)|pacs?|persons acting in concert)\s*:?", p, re.I)]
    acquirer = acquirers[0] if acquirers else None
    prom = _field(lines, re.compile(r"whether\s+the\s+acquirer", re.I), _LABELS)
    mode_txt = _field(lines, _SEC_END, _LABELS, span=8) or ""
    date_txt = "\n".join(lines[(at(re.compile(r"date\s+of\s+(?:acquisition|sale|disposal)", re.I)) or len(lines)):][:10])
    dts = [d for _, d in dates_in(date_txt)]
    person = None
    if acquirer:
        first = re.sub(r"^(?:acquirers?|acquirer\(s\))\s*:\s*", "", acquirer, flags=re.I)
        first = re.split(r"\s+(?:PAC|PACs?)\s*:|;|\band\b", first)[0]
        person = _clean_name(first)
    promoter = None
    if prom:
        promoter = True if re.match(r"^\s*yes\b", prom, re.I) else False if re.match(r"^\s*no\b", prom, re.I) else None
    t = Trade(form=form, direction="acquired" if a_n > b_n else "disposed", shares=int(n), before_shares=int(b_n), after_shares=int(a_n),
              checked=checked, person=person, promoter=promoter, category=("promoter" if promoter else None),
              how=_kind(_HOW, mode_txt) or ("purchase" if a_n > b_n else "sale"), mode=_first(_MODE, mode_txt),
              before_pct=b_p, after_pct=a_p, change_pct=abs(ch_p) if ch_p is not None else None,
              trade_from=dts[0] if dts else None, trade_to=dts[-1] if len(dts) > 1 else None,
              company=(company[:120] if company else None))
    if t.how in ("purchase", "sale"):
        t.how = "purchase" if t.direction == "acquired" else "sale"
    if key == "e":
        t.checked = checked + ":total"
    return Reading(form, [t])


# ------------------------------------------------------------------ one file
def read(plain_pages: Sequence[str], layout_pages: Sequence[str]) -> Reading:
    """The form of a file and its rows. `plain_pages`: pypdf's default text; `layout_pages`: its layout text (only needed for SAST)."""
    text = "\n".join(plain_pages)
    form = which(text) or which("\n".join(layout_pages))
    if form is None:
        return Reading(None, [], "neither a Form C nor a Regulation 29 table")
    if form.startswith("sast"):
        return read_sast(layout_pages, plain_pages)
    return read_form_c(plain_pages)
