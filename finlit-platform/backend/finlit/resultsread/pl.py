"""Task #923 (RESULTS-READER, step 2): the profit and loss of a quarterly results filing, read by rules (no model) from its page text.

Why: FinLit's statements were a stored copy of FinEdge, whose access ends on 26 Dec 2026; from 27 Dec every figure would freeze at its last
stored period. A company's own results filing (SEBI LODR Regulation 33, Schedule III / Ind AS layout) prints the figures; this module reads
them, the way task #887's bank reader reads the analytical ratios (kpireg/bank_results.py, whose date and figure helpers it shares).

What is read, per table (a standalone or a consolidated statement of results, on one page or running onto the next):
- the columns from the table's head: SEBI's shape (the quarter, the previous quarter, the same quarter a year ago, then the half year or nine
  months of this and last year, then the last full year; a fourth-quarter filing has the year and the year before), else the table is not read;
- the unit from the head ("₹ in crore", "Rs. in lakhs", "in million", ...); a table without a stated unit is not read;
- each row: its label (wrapped labels joined, a row whose figures the PDF put on lines of their own joined), exactly one figure per column
  ("-" and "NIL" are a column without a figure), else the row is not used;
- the rows FinLit stores: revenue from operations, other income, total income, each expense line, total expenses, exceptional items, the share
  of associates and joint ventures, profit before tax, the tax lines, profit for the period, discontinued operations, the owners' and the
  non-controlling interests' shares, paid-up equity capital and its face value, basic and diluted EPS.

How a figure is kept: only when the filing's own totals bear it out, column by column, within rounding (each tie tested,
tests/test_results_reader_923.py):
  income      revenue + other income = total income
  expenses    the expense lines (every line printed between "Expenses" and "Total expenses", named or not) = total expenses
  before_exc  total income - total expenses = profit before exceptional items and tax
  pbt         that profit (or total income - total expenses) + exceptional items + share of associates = profit before tax
  tax         current + deferred + earlier years' tax = total tax expense (when the filing prints both)
  pat         profit before tax - tax (+ discontinued operations, + share of associates when printed after tax) = profit for the period
  owners      owners' share + non-controlling interests = profit for the period
  eps         profit (the owners' share) / (paid-up capital / face value) = basic EPS, within 3% (a weighted count differs from the
              year-end count by the shares issued or bought back in the period); it bears out the EPS and the capital, never the profit
A figure is kept when at least one tie it is part of holds. A figure that is only in ties that fail is dropped with the reason and counted. A
column where a tie fails although every one of its figures holds in another tie is inconsistent: all its figures are dropped. Never guessed.
Rounding: a sum of n printed figures may be off by up to (n + 1) units of the last printed decimal.

The output row uses FinEdge's field names, in rupees (EPS in rupees per share), so it goes through the same normalisation and guards
(normalize/statements.py, duplicates.py, sanity.py) as every stored period. Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..kpireg import bank_results as BR

READER = "results-pl-1"

# ------------------------------------------------------------------------------------------------ units
_UNITS: Tuple[Tuple["re.Pattern[str]", float, str], ...] = (
    (re.compile(r"\bcrores?\b|(?:₹|rs\.?|inr)\s*(?:in\s*)?cr\b\.?|\bin\s+cr\b\.?", re.I), 1e7, "crore"),
    (re.compile(r"\blakhs?\b|\blacs?\b|\blac\b", re.I), 1e5, "lakh"),
    (re.compile(r"\bmillions?\b|\bmn\b", re.I), 1e6, "million"),
    (re.compile(r"\bbillions?\b|\bbn\b", re.I), 1e9, "billion"),
    (re.compile(r"\bthousands?\b|'000|’000", re.I), 1e3, "thousand"),
    # rupees only when the head says so in words: a bare "(₹)" is the EPS line's unit, never the table's
    (re.compile(r"(?:amounts?|figures)\s+(?:are\s+)?in\s+(?:₹|rs\.?|inr|rupees)\s*(?:\)|$|\n)", re.I), 1.0, "rupee"),
)


def unit_of(head: str) -> Optional[Tuple[float, str]]:
    """The unit the table's amounts are printed in, from its head: (rupees per printed unit, name), or None when the head names none. The first
    unit named wins (a note further down the page may name another). Pure."""
    best: Optional[Tuple[int, float, str]] = None
    for pat, mult, name in _UNITS:
        m = pat.search(head or "")
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), mult, name)
    return (best[1], best[2]) if best else None


# ------------------------------------------------------------------------------------------------ rows
_PIECE = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?|[-–—]|nil|NIL|Nil")


def _is_fig(piece: str) -> bool:
    if not _PIECE.fullmatch(piece) or piece.startswith("(") != piece.endswith(")"):
        return False                                           # "4)" closes a label's "(refer note 4)"
    if re.fullmatch(r"\(?\d{1,2}\)?", piece) is not None:      # "1", "(2)": a serial or note number unless decimals follow (decided by caller)
        return True
    if "," in piece and not re.fullmatch(r"\(?-?\d{1,3}(?:,\d{2,3})*(?:\.\d+)?\)?", piece):
        return False
    return True


def split_row(line: str) -> Tuple[str, List[str]]:
    """A line split into its label and its trailing figures (the pieces after the last word). "(c) Changes in inventories (45.20) 30.15" ->
    ("(c) Changes in inventories", ["(45.20)", "30.15"]). A number inside the label ("(3+4)", "note 4") is part of the label. Pure."""
    parts = (line or "").split()
    k = len(parts)
    while k > 0 and _is_fig(parts[k - 1]):
        k -= 1
    return " ".join(parts[:k]), parts[k:]


def value_of(piece: str) -> Tuple[Optional[float], int]:
    """A printed figure as (value, decimals): "(45.20)" -> (-45.2, 2), "5,10,230.00" -> (510230.0, 2), "-" or "NIL" -> (None, 0). Pure."""
    t = piece.strip()
    if re.fullmatch(r"[-–—]|nil", t, re.I):
        return None, 0
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None, 0
    dec = len(t.split(".")[1]) if "." in t else 0
    return (-abs(v) if neg else v), dec


_BRACKET = re.compile(r"\(([^()]*)\)")
_PREFIX = re.compile(r"^\s*(?:\d{1,2}\s+)?(?:\(?[ivxlc]{1,5}\)|\(?[a-h]\)|[a-h]\.|\d{1,2}[.)])?\s*", re.I)


def clean_label(label: str) -> str:
    """The label without its serial ("1", "(a)", "ii)", "3.") and without bracketed references ("(1-2)", "(refer note 4)"). Pure."""
    s = _PREFIX.sub("", label or "", count=1)
    # each bracket's inside is matched by a linear pattern, then judged in code (no pattern that backtracks over the inside: CodeQL, #887)
    s = _BRACKET.sub(lambda m: " " if (any(ch.isdigit() for ch in m.group(1)) or m.group(1).strip().lower().startswith(("refer", "note")))
                     else m.group(0), s)
    return re.sub(r"\s+", " ", s).strip(" :-–").lower()


# (key, FinEdge field or None, label pattern, role): role "line" is an expense line, "taxpart" a tax line, others their own
_LAB = re.compile
FIELDS: Tuple[Tuple[str, Optional[str], "re.Pattern[str]"], ...] = (
    ("revenue", "revenueFromOperations", _LAB(r"^(?:net\s+)?(?:revenue|income|sales)\s*(?:/\s*income\s*)?from\s+operations\b(?!.*\btotal\b)|^net\s+sales\b|^revenue\s+from\s+contracts?\s+with\s+customers")),
    ("other_income", "otherIncome", _LAB(r"^other\s+income\b")),
    ("total_income", "income", _LAB(r"^total\s+(?:income|revenue)\b(?!.*comprehensive)")),
    ("materials", "costOfMaterialsConsumed", _LAB(r"^cost\s+of\s+(?:raw\s+)?materials?\s+consumed")),
    ("purchases", "purchasesOfStockInTrade", _LAB(r"^purchases?\s+(?:of\s+)?(?:stock|traded\s+goods)")),
    ("inventories", "changesInInventories", _LAB(r"^(?:\(?increase\)?\s*/\s*decrease|changes?)\s+in\s+inventor")),
    ("employee", "employeeBenefitExpense", _LAB(r"^employees?\s+(?:benefits?\s+)?(?:expenses?|costs?)")),
    ("finance", "financeCosts", _LAB(r"^financ(?:e|ial)\s+(?:costs?|expenses?|charges)\s*(?:\(net\))?$")),
    ("depreciation", "depreciationAndAmortisation", _LAB(r"^depreciation")),
    ("other_expenses", "otherExpenses", _LAB(r"^other\s+expenses?\b")),
    ("total_expenses", "expenses", _LAB(r"^total\s+expenses?\b|^total\s+expenditure\b")),
    ("pre_exc", None, _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:from\s+ordinary\s+activities\s+)?before\s+(?:exceptional|share)")),
    ("exceptional", "exceptionalItemsBeforeTax", _LAB(r"^exceptional\s+items?\b(?!.*\btax\b.*\bafter\b)")),
    ("associates", "profitOrLossOfAssociates", _LAB(r"^share\s+(?:in\s+|of\s+)(?:net\s+)?(?:profit|loss|\(loss\)|\(profit\)|results?)")),
    ("pbt", "profitBeforeTax", _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:from\s+ordinary\s+activities\s+)?before\s+tax\b")),
    ("tax_total", "taxExpense", _LAB(r"^(?:total\s+)?tax\s+expenses?\b|^total\s+tax\b|^provision\s+for\s+tax")),
    ("tax_current", None, _LAB(r"^current\s+tax")),
    ("tax_deferred", None, _LAB(r"^deferred\s+tax")),
    ("tax_earlier", None, _LAB(r"^(?:tax\s+(?:adjustments?\s+)?(?:for|of|relating\s+to)\s+(?:earlier|prior)|(?:short|excess)\s+provision|earlier\s+years?)")),
    ("pat_cont", None, _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:for\s+the\s+(?:period|quarter|year)\s+)?from\s+continuing")),
    ("discontinued", "profitLossFromDiscontinuedOperationsAfterTax", _LAB(r"^(?:net\s+)?(?:profit|loss|\(loss\))\s*(?:/\s*\(?loss\)?\s*)?(?:after\s+tax\s+)?from\s+discontinued")),
    ("pat", "profitLossForPeriod", _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:after\s+tax|for\s+the\s+(?:period|quarter|year))\b")),
    ("owners", "profitOrLossAttributableToOwners", _LAB(r"^(?:equity\s+)?(?:share)?holders\s+of\s+the\s+(?:company|parent)|^owners?\s+(?:of\s+the\s+)?(?:company|parent|holding)|^shareholders\s+of\s+the\s+company")),
    ("nci", "nonControllingInterests", _LAB(r"^non[-\s]?controlling\s+interests?|^minority\s+interests?")),
    ("capital", None, _LAB(r"^paid[-\s]*up\s+(?:equity\s+)?(?:share\s+)?capital|^equity\s+share\s+capital")),
    ("eps_basic", "eps", _LAB(r"^basic\b(?!.*diluted)|^basic\s*(?:and|&|/)\s*diluted")),
    ("eps_diluted", "dilutedEps", _LAB(r"^diluted\b")),
)
FIELD_OF = {k: f for k, f, _ in FIELDS}
EXPENSE_LINES = ("materials", "purchases", "inventories", "employee", "finance", "depreciation", "other_expenses")
TAX_PARTS = ("tax_current", "tax_deferred", "tax_earlier")
_NOT_PAT = re.compile(r"comprehensive|before|attributable|continuing|discontinued|share\s+of|margin|%|per\s+share", re.I)
_FACE = (re.compile(r"face\s+value[^0-9\n]{0,25}?(\d+(?:\.\d+)?)", re.I),
         re.compile(r"(?:₹|rs\.?|re\.?|inr)\s*(\d+(?:\.\d+)?)\s*(?:/-\s*)?(?:each|per\s+share)", re.I))
_EPS_HEAD = re.compile(r"earnings?\s+per\s+(?:equity\s+)?share|\beps\b", re.I)


def classify(label: str) -> Optional[str]:
    """The key of a cleaned label, or None for a row FinLit does not store (other comprehensive income, other equity, ...). Pure."""
    low = clean_label(label)
    rest = re.sub(r"^.*?attributable\s+to\s*:?\s*", "", low)
    if rest != low and re.match(r"(?:the\s+)?(?:owners?|equity|shareholders|non[-\s]?controlling|minority)", rest):
        low = re.sub(r"^the\s+", "", rest)            # "Attributable to: Owners of the Company"
    if not low:
        return None
    for key, _f, pat in FIELDS:
        if pat.search(low):
            if key == "pat" and _NOT_PAT.search(low):
                continue
            if key in ("eps_basic", "eps_diluted") and re.search(r"weighted|number", low):
                continue
            return key
    return None


def face_value(text: str) -> Optional[float]:
    for pat in _FACE:
        m = pat.search(text or "")
        if m:
            v = float(m.group(1))
            if 0 < v <= 1000:
                return v
    return None


# ------------------------------------------------------------------------------------------------ one table
_MD = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b|"
                 r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
_YEAR = re.compile(r"(?<![\d./-])(20\d{2})(?![\d./-])")
_FIRST_ROW = re.compile(r"(?im)^\s*(?:\d{1,2}\s+)?(?:\(?[a-z]\)\s*)?(?:income|revenue|total\s+income|net\s+sales|interest\s+earned)\b")


def split_dates(head: str) -> List[Tuple[int, date]]:
    """Column dates a PDF split in two: the month and day of each column on one line ("September 30, June 30, ... March 31,") and the years on
    the lines after ("2026 [Reviewed] 2026 ..."), or each column's month and day and year on lines of their own. The i-th month and day is paired
    with the i-th year printed after the first of them, only when the counts are equal. Each date's position is its year's. Pure."""
    mds = [(m.start(), m) for m in _MD.finditer(head or "")]
    if len(mds) < 3:
        return []
    years = [(m.start(), int(m.group(1))) for m in _YEAR.finditer(head) if m.start() > mds[0][0]]
    if len(years) != len(mds):
        return []
    out: List[Tuple[int, date]] = []
    for (_, m), (pos, y) in zip(mds, years):
        mon, day = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        d = BR._valid(int(day), BR._MON[mon[:3].lower()], y)
        if not d:
            return []
        out.append((pos, d))
    return out


def _head_and_columns(text: str) -> Optional[Tuple[int, List[date]]]:
    """(offset where the rows start, columns) when the text's head makes SEBI's column shape. The rows start after the line that holds the last
    column date. Dates as printed whole (30.09.2026, September 30, 2026, Sep'26, Q2FY27) first, then dates a PDF split in two. Pure."""
    head = text[:4000]
    first = _FIRST_ROW.search(head)
    for found in (BR.header_dates(head), split_dates(head[:first.start()] if first else head)):
        if len(found) < 3:
            continue
        for i in range(len(found) - 2):
            cols = BR.columns([d for _, d in found[i:]])
            if cols:
                positions = [p for p, _ in found[i:i + len(cols)]]
                end = text.find("\n", positions[-1])
                return (end + 1 if end >= 0 else len(text)), cols
    return None


def rows_of(body: str, ncols: int) -> List[Tuple[str, List[str]]]:
    """The table's rows: (label, figures) with exactly the columns' number of figures, or fewer for a heading. A label with no figures is joined
    to the next line when that line is not a row of its own, and to the figure-only lines after it (at most four), so a wrapped PDF row is one
    row again. A leading serial or note number that makes one figure too many is dropped. Pure."""
    out: List[Tuple[str, List[str]]] = []
    label = ""
    figs: List[str] = []

    def flush() -> None:
        nonlocal label, figs
        if label or figs:
            out.append((label, figs))
        label, figs = "", []

    for raw in (body or "").splitlines():
        ln = re.sub(r"[ \t]+", " ", raw).strip()
        if not ln:
            continue
        lab, fs = split_row(ln)
        if len(fs) == ncols + 1 and re.fullmatch(r"\d{1,2}", fs[0]) and any("." in f for f in fs[1:]):
            fs = fs[1:]            # "Basic 30 76.40 ...": a note column
        if lab and not fs:
            if label and not figs and classify(lab) is None and classify(label) is not None and len(label) < 160:
                label = f"{label} {lab}"            # "(c) Changes in inventories of finished goods," + "work-in-progress and stock-in-trade"
                continue
            if label and not figs and classify(label) is None and classify(lab) is None and len(label) < 160:
                label = f"{label} {lab}"
                continue
            flush()
            label = lab
            continue
        if not lab and fs:
            if label and len(figs) + len(fs) <= ncols:
                figs += fs
                if len(figs) == ncols:
                    flush()
                continue
            flush()
            out.append(("", fs))
            continue
        flush()
        out.append((lab, fs))
    flush()
    return out


_TITLE = re.compile(r"statement\s+of\s+(?:the\s+)?(?:(?:un)?audited\s+|reviewed\s+|financial\s+)*(standalone|consolidated)", re.I)


def _basis(head: str, whole: str = "") -> str:
    """Standalone or consolidated: from the statement's title anywhere on the page (a PDF's text often puts the title last), else from the
    head's words; a statement that never says "consolidated" is standalone. Pure."""
    m = _TITLE.search(whole or "") or _TITLE.search(head or "")
    if m:
        return m.group(1).lower()
    low = (head or "").lower()
    c, s = low.find("consolidated"), low.find("standalone")
    if c >= 0 and (s < 0 or c < s):
        return "consolidated"
    return "standalone"


def _period_kind(cols: List[date]) -> List[str]:
    """Each column's kind: Q (quarter), H1, 9M or FY. From SEBI's shape: the first three are quarters; a pair repeating the quarter's dates is
    the year to date (H1 for September, 9M for December, FY for March), and a last 31 March after it the full year. Pure."""
    kinds = ["Q", "Q", "Q"]
    rest = cols[3:]
    ytd = {9: "H1", 12: "9M", 3: "FY"}.get(cols[0].month, "YTD")
    if len(rest) >= 2 and rest[0] == cols[0]:
        kinds += [ytd, ytd]
        rest = rest[2:]
    kinds += ["FY"] * len(rest)
    return kinds


def _tol(decs: Sequence[int], n: int) -> float:
    d = max([x for x in decs if x is not None] or [0])
    return (n + 1) * (10 ** -d) + 1e-9


def read_table(text: str, default_unit: Optional[Tuple[float, str]] = None, own_page: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """One statement of results (its page text, the next page appended when the table runs over): the columns, the basis, the unit, every
    figure kept (by FinEdge field, in rupees) per column, and every figure dropped with its reason. None when the text has no results table
    (no SEBI column shape, or no profit before tax row). Pure."""
    hc = _head_and_columns(text or "")
    if not hc:
        return None
    start, cols = hc
    head = text[:start]
    unit = unit_of(text[:start + 600]) or unit_of(text) or default_unit
    ncols = len(cols)
    rows = rows_of(text[start:], ncols)
    got: Dict[str, List[Tuple[Optional[float], int]]] = {}
    extra_lines: List[Tuple[str, List[Tuple[Optional[float], int]]]] = []
    labels: Dict[str, str] = {}
    face = face_value(text)
    in_exp, attr, eps_mode = False, None, False
    prev: Optional[str] = None
    owners_taken = False
    skipped: List[str] = []
    unread: set = set()
    for lab, fs in rows:
        key = classify(lab) if lab else None
        low = clean_label(lab)
        if low.startswith("expenses") or low in ("expenditure", "expenses:", "total expenditure") and key is None:
            in_exp = True
        if "attributable" in low:
            attr = "tci" if "comprehensive" in low else ("profit" if not owners_taken else "tci")
        elif "comprehensive" in low and key is None:
            attr = "tci" if owners_taken or attr == "profit" else attr
        if _EPS_HEAD.search(lab or ""):
            eps_mode = True
        if key is None and len(fs) == ncols and in_exp:
            extra_lines.append((lab, [value_of(f) for f in fs]))   # an expense line the list does not name ("Power and fuel"), or whose label the PDF lost
            continue
        if key is None and len(fs) == ncols and not low:
            # a row whose label the PDF lost: named by its place only where the format fixes it, and kept only if its tie holds
            if prev == "total_expenses" and "pre_exc" not in got:
                key = "pre_exc"
            elif prev == "associates" and "pat" in got and "pat_pre" not in got:
                key = "pat"
        if key is None:
            if lab or fs:
                prev = None if fs else prev
            continue
        if key == "pat" and prev == "associates" and "pat" in got and "pat_pre" not in got:
            got["pat_pre"] = got.pop("pat")                        # profit after tax, then the share of associates, then the total
            labels["pat_pre"] = labels.pop("pat", "")
        if key == "total_expenses":
            in_exp = False
        if key in EXPENSE_LINES and not in_exp and key not in got:
            in_exp = in_exp or key == "materials"
        if key in ("owners", "nci"):
            if attr != "profit" and not re.search(r"profit", low):
                continue
            if key == "owners":
                owners_taken = True
        if key in ("eps_basic", "eps_diluted") and not eps_mode and not _EPS_HEAD.search(lab):
            continue
        if key == "capital":
            face = face or face_value(lab)
        if len(fs) != ncols:
            if fs and key not in got:
                skipped.append(f"{key}: {len(fs)} figures for {ncols} columns")
                unread.add(key)
            continue
        if key in got:
            continue            # the first row of a key wins (a second "Basic" belongs to a discontinued-operations block)
        got[key] = [value_of(f) for f in fs]
        labels[key] = lab or "(label not in the PDF text; named by its place)"
        prev = key
        if key in EXPENSE_LINES and not in_exp:
            in_exp = True
    if "pbt" not in got and "pat" not in got:
        return None
    return _tie(cols, _basis(head, own_page if own_page is not None else text), unit, face, got, extra_lines, labels, skipped, unread)


def _v(got: Dict[str, List[Tuple[Optional[float], int]]], key: str, i: int) -> Tuple[Optional[float], int]:
    return got[key][i] if key in got else (None, 0)


def _tie(cols: List[date], basis: str, unit: Optional[Tuple[float, str]], face: Optional[float], got: Dict[str, Any],
         extra: List[Tuple[str, List[Tuple[Optional[float], int]]]], labels: Dict[str, str], skipped: List[str],
         unread: Optional[set] = None) -> Dict[str, Any]:
    kinds = _period_kind(cols)
    out: Dict[str, Any] = {"reader": READER, "basis": basis, "unit": unit[1] if unit else None, "faceValue": face,
                           "columns": [], "dropped": [], "counts": {"kept": 0, "dropped": 0}, "notRead": list(skipped)}
    if unit is None:
        out["dropped"].append({"column": None, "field": None, "reason": "the table states no unit"})
        out["counts"]["dropped"] += sum(1 for k in got for _ in cols)
        return out
    mult = unit[0]
    for i, end in enumerate(cols):
        ties: List[Tuple[str, List[str], bool]] = []

        def val(k: str) -> Optional[float]:
            return _v(got, k, i)[0]

        def dec(k: str) -> int:
            return _v(got, k, i)[1]

        def check(name: str, parts: List[Tuple[str, float]], total: str) -> None:
            """sum(sign * part) = total, all present (a part printed "-" counts as 0). A tie with a row FinLit saw but could not read (its
            figures did not make one per column) is not run: it would fail for FinLit's reason, not the filing's."""
            if unread and (total in unread or any(k in unread for k, _ in parts)):
                return
            if total not in got or val(total) is None and total != "pbt":
                return
            present = [(k, s) for k, s in parts if k in got or k.startswith("x:")]
            if not present:
                return
            s = 0.0
            decs = [dec(total)]
            for k, sign in present:
                if k.startswith("x:"):
                    v, d = extra[int(k[2:])][1][i]
                else:
                    v, d = _v(got, k, i)
                s += sign * (v or 0.0)
                decs.append(d)
            ok = abs(s - (val(total) or 0.0)) <= _tol(decs, len(present))
            ties.append((name, [k for k, _ in present] + [total], ok))

        check("income", [("revenue", 1), ("other_income", 1)], "total_income")
        exp_parts = [(k, 1) for k in EXPENSE_LINES if k in got] + [(f"x:{j}", 1) for j in range(len(extra))]
        if exp_parts:
            check("expenses", exp_parts, "total_expenses")
        if "total_expenses" in got:
            check("before_exc", [("total_income", 1), ("total_expenses", -1)], "pre_exc")
        elif exp_parts:
            check("before_exc", [("total_income", 1)] + [(k, -1) for k, _ in exp_parts], "pre_exc")
        base = [("pre_exc", 1)] if "pre_exc" in got else ([("total_income", 1), ("total_expenses", -1)] if "total_expenses" in got else [])
        assoc_in_pbt = False
        if base:
            n0 = len(ties)
            check("pbt", base + [("exceptional", 1), ("associates", 1)], "pbt")
            if len(ties) > n0 and ties[-1][2] and "associates" in got:
                assoc_in_pbt = True
            elif len(ties) > n0 and not ties[-1][2] and "associates" in got:
                ties.pop()
                check("pbt", base + [("exceptional", 1)], "pbt")
            elif len(ties) == n0 + 1 and "associates" in got:
                assoc_in_pbt = True
        if any(k in got for k in TAX_PARTS) and "tax_total" in got:
            check("tax", [(k, 1) for k in TAX_PARTS], "tax_total")
        tax_key = "tax_total" if "tax_total" in got else None
        if tax_key is None and any(k in got for k in TAX_PARTS):
            tax_parts = [(k, -1) for k in TAX_PARTS]
        else:
            tax_parts = [(tax_key, -1)] if tax_key else []
        if "pat_pre" in got:
            check("pat", [("pbt", 1)] + tax_parts + [("discontinued", 1)], "pat_pre")
            check("pat_assoc", [("pat_pre", 1), ("associates", 1)], "pat")
        elif "pbt" in got and "pat" in got:
            n0 = len(ties)
            pat_parts = [("pbt", 1)] + tax_parts + [("discontinued", 1)]
            check("pat", pat_parts, "pat")
            if len(ties) > n0 and not ties[-1][2] and "associates" in got and not assoc_in_pbt:
                ties.pop()
                check("pat", pat_parts + [("associates", 1)], "pat")
        if "owners" in got and "nci" in got:
            check("owners", [("owners", 1), ("nci", 1)], "pat")
        # EPS: profit / (capital / face value)
        prof_key = "owners" if val("owners") is not None else "pat"
        eps_ok = None
        if face and val("capital") and val("eps_basic") is not None and val(prof_key) is not None:
            shares = val("capital") * mult / face
            implied = val(prof_key) * mult / shares if shares else None
            e = val("eps_basic")
            if implied is not None:
                eps_ok = abs(e - implied) <= max(0.03 * abs(implied), 10 ** -dec("eps_basic") * 1.01 + 0.005)
                ties.append(("eps", ["eps_basic", "capital"], bool(eps_ok)))     # a weak tie (3%): it bears out the EPS, never the profit
                if val("eps_diluted") is not None:
                    d_ok = bool(eps_ok) and (val("eps_diluted") <= e + 1e-9 if e >= 0 else val("eps_diluted") >= e - 1e-9 or True)
                    ties.append(("eps_diluted", ["eps_diluted", "eps_basic"], d_ok))
        passed = {k for _, ks, ok in ties if ok for k in ks}
        failed = [(n, ks) for n, ks, ok in ties if not ok]
        inconsistent = [n for n, ks in failed if all(k in passed for k in ks)]
        col: Dict[str, Any] = {"periodEnd": end.isoformat(), "kind": kinds[i], "ties": {n: ok for n, _, ok in ties}, "row": {}}
        for key in list(got.keys()):
            v = val(key)
            fe = FIELD_OF.get(key)
            if inconsistent:
                reason = f"the {', '.join(inconsistent)} tie fails although its figures hold elsewhere: the column is inconsistent"
            elif key in passed:
                reason = None
            else:
                fails = [n for n, ks in failed if key in ks]
                reason = (f"does not tie ({', '.join(fails)})" if fails else "no total of the filing bears it out")
            if reason is None:
                if fe is None or v is None and key not in ("exceptional", "associates", "discontinued", "other_income", "nci"):
                    continue
                if key in ("eps_basic", "eps_diluted"):
                    col["row"][fe] = v
                else:
                    col["row"][fe] = round((v or 0.0) * mult, 2)
                out["counts"]["kept"] += 1
            else:
                if v is None:
                    continue
                out["dropped"].append({"column": end.isoformat(), "kind": kinds[i], "field": fe or key, "label": labels.get(key, ""),
                                       "value": v, "reason": reason})
                out["counts"]["dropped"] += 1
        if not inconsistent and "tax_total" not in got and "taxExpense" not in col["row"] and all(k in passed for k in TAX_PARTS if k in got) and any(k in got for k in TAX_PARTS):
            col["row"]["taxExpense"] = round(sum((val(k) or 0.0) for k in TAX_PARTS) * mult, 2)
        if "owners" not in got and "profitLossForPeriod" in col["row"] and basis == "standalone":
            col["row"]["profitOrLossAttributableToOwners"] = col["row"]["profitLossForPeriod"]
        if face and "capital" in passed and val("capital") and not inconsistent:
            col["row"]["paidUpEquityShareCapital"] = round(val("capital") * mult, 2)
            col["row"]["faceValue"] = face
            col["row"]["shares"] = round(val("capital") * mult / face)
        out["columns"].append(col)
    return out


# ------------------------------------------------------------------------------------------------ a whole filing
def page_text(p: Any) -> str:
    if isinstance(p, dict):
        return str(p.get("text") or p.get("body") or "")
    return str(p or "")


def read(pages: Sequence[Any]) -> List[Dict[str, Any]]:
    """Every statement of results in a filing's pages (standalone and consolidated), each with its page number. A table that runs over is read
    with the next page appended (the next page's own head, when it has one, starts a table of its own). The first table of each basis wins.
    Pure."""
    texts = [page_text(p) for p in pages]
    units = {u for u in (unit_of(t) for t in texts) if u}
    default_unit = next(iter(units)) if len(units) == 1 else None    # a page without a unit takes the filing's, only when every page agrees
    out: List[Dict[str, Any]] = []
    seen = set()
    for i, t in enumerate(texts):
        if not _head_and_columns(t):
            continue
        joined = t
        if i + 1 < len(texts) and not _head_and_columns(texts[i + 1]):
            joined = t + "\n" + texts[i + 1]
        tab = read_table(joined, default_unit, own_page=t)
        if not tab or tab["basis"] in seen:
            continue
        seen.add(tab["basis"])
        tab["page"] = i + 1
        out.append(tab)
    return out


def quarter_rows(tables: Iterable[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """FinEdge-shaped quarterly rows per basis from the read tables: the quarter columns only, each with its period_end (YYYYMMDD, as FinEdge
    stores it). Pure."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for tab in tables:
        for col in tab.get("columns", []):
            if col["kind"] != "Q" or not col["row"]:
                continue
            row = dict(col["row"])
            row["period_end"] = int(col["periodEnd"].replace("-", ""))
            out.setdefault(tab["basis"], []).append(row)
    return out
