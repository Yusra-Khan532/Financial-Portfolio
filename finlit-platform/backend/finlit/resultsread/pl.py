"""Task #923 (RESULTS-READER, step 2): the profit and loss of a quarterly results filing, read by rules (no model) from its page text.

Why: FinLit's statements were a stored copy of FinEdge, whose access ends on 26 Dec 2026; from 27 Dec every figure would freeze at its last
stored period. A company's own results filing (SEBI LODR Regulation 33, Schedule III / Ind AS layout) prints the figures; this module reads
them, the way task #887's bank reader reads the analytical ratios (kpireg/bank_results.py, whose date and figure helpers it shares).

What is read, per table (a standalone or a consolidated statement of results, on one page or running onto the next):
- the columns from the table's head: SEBI's shape (the quarter, the previous quarter, the same quarter a year ago, then the half year or nine
  months of this and last year, then the last full year; a fourth-quarter filing has the year and the year before), else the table is not read;
  an SME-platform filing, made half-yearly, has its own shape (the half year, the previous half year, the same half year a year ago, then
  the year; with the March half the year and the year before; the head says "half year"): its columns are H1, H2 and FY, never Q;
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

READER = "results-pl-4"        # 2: SME half-year tables (half_columns), stored as pl_halfyear (migration 342); 3: NIL_KEPT widened;
# 4: a status line under a block's dates passed over (stitch_blocks, Sun Pharma's layout)
# The version before READER. A move that changes only tables the earlier version did not recognise names it here, and the job reads again only
# the filings that version got no profit and loss rows from, or that failed (store.PENDING); the others keep their rows and stay read. A move
# that changes what a recognised table gives sets READER_PRIOR = None, so every kept filing is read again.
READER_PRIOR: Optional[str] = "results-pl-3"
# a line the filing prints as nil ("-", "NIL") whose column ties is kept as 0.0, a printed nil; a line it does not print stays absent, a gap
# (the coordinator's rule, 24 Dec 2026; FinEdge's rows hold 0 there too). The expense lines A13's derived KPIs read joined with version 3.
NIL_KEPT = ("exceptional", "associates", "discontinued", "other_income", "nci", "finance", "depreciation", "purchases", "inventories")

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
    # a count's unit is not the amounts' unit: "No. of two wheelers sold (In Lakhs)", "Sales volume (million tonnes)"
    head = "\n".join(ln for ln in (head or "").splitlines()
                     if not re.search(r"\b(?:no\.?\s+of|number\s+of|sold|volumes?|quantity|tonnes?|units\b|vehicles)", ln, re.I))
    for pat, mult, name in _UNITS:
        m = pat.search(head)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), mult, name)
    return (best[1], best[2]) if best else None


# ------------------------------------------------------------------------------------------------ rows
_PIECE = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?|[-–—]|nil|NIL|Nil")


_OCR_NEG = re.compile(r"\(\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\)")


def _is_fig(piece: str) -> bool:
    if _PIECE.fullmatch(piece) and piece.startswith("(") != piece.endswith(")"):
        # a bracket the scan lost ("(1,390", "(107"): a negative figure when it has two digits or more; "4)" closes a label's "(refer note 4)"
        return bool(_OCR_NEG.fullmatch(piece)) and sum(ch.isdigit() for ch in piece) >= 2
    if not _PIECE.fullmatch(piece):
        return False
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
    # "(Refer note 10) (43.89) ..." split at "note": the "10)" closes the label's bracket, it is not a figure the scan lost an opening bracket of
    if k < len(parts) and re.fullmatch(r"\d{1,3}\)", parts[k]) and re.search(r"\((?:refer\s+)?notes?\s*(?:no\.?)?$", " ".join(parts[:k]), re.I):
        k += 1
    return " ".join(parts[:k]), parts[k:]


def value_of(piece: str) -> Tuple[Optional[float], int]:
    """A printed figure as (value, decimals): "(45.20)" -> (-45.2, 2), "5,10,230.00" -> (510230.0, 2), "-" or "NIL" -> (None, 0). Pure."""
    t = piece.strip()
    if re.fullmatch(r"[-–—]|nil", t, re.I):
        return None, 0
    neg = t.startswith("(") or t.endswith(")")        # "(1,390" from a scan that lost the closing bracket is still negative
    t = t.strip("()").replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None, 0
    dec = len(t.split(".")[1]) if "." in t else 0
    return (-abs(v) if neg else v), dec


_BRACKET = re.compile(r"\(([^()]*)\)")
_PREFIX = re.compile(r"^\s*(?:\d{1,2}\s+)?(?:\(?[ivxlc]{1,5}\)|[ivxlc]{1,5}\s?\.(?=\s)|\(?[a-h]\)|\[[a-h]\]|[a-h]\.|\d{1,2}[.)])?\s*", re.I)


_ROMAN = re.compile(r"^\s*(?:XX|XIX|XVIII|XVII|XVI|XV|XIV|XIII|XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\s+(?=[A-Za-z(])")


def clean_label(label: str) -> str:
    """The label without its serial ("1", "(a)", "ii)", "3.") and without bracketed references ("(1-2)", "(refer note 4)"). Pure."""
    s = (label or "").replace("{", "(").replace("}", ")")       # a scan's brace for a bracket: "Net Profit/ {Loss)"
    s = re.sub(r"^(?:\s*[-–—]\s+)+", "", s)
    s = _ROMAN.sub("", s, count=1)                                 # "IV EXPENSES", "III Total income (I+II)": a bare upper-case Roman serial          # "- - 12. Paid-up equity ...": blank cells of a column printed before the label
    s = _PREFIX.sub("", s, count=1)
    # each bracket's inside is matched by a linear pattern, then judged in code (no pattern that backtracks over the inside: CodeQL, #887)
    s = _BRACKET.sub(lambda m: " " if (any(ch.isdigit() for ch in m.group(1)) or m.group(1).strip().lower().startswith(("refer", "note")))
                     else m.group(0), s)
    return re.sub(r"\s+", " ", s).strip(" :-–").lower()


# (key, FinEdge field or None, label pattern, role): role "line" is an expense line, "taxpart" a tax line, others their own
_LAB = re.compile
FIELDS: Tuple[Tuple[str, Optional[str], "re.Pattern[str]"], ...] = (
    ("revenue", "revenueFromOperations", _LAB(r"^(?:net\s+)?(?:revenue|income|sales)\s*(?:/\s*income\s*)?from\s+operations\b(?!.*\btotal\b)|^net\s+sales\b|^revenue\s+from\s+contracts?\s+with\s+customers")),
    ("other_income", "otherIncome", _LAB(r"^other\s+income\b")),
    ("revenue", "revenueFromOperations", _LAB(r"^total\s+(?:net\s+)?revenue\s+from\s+operations")),
    ("total_income", "income", _LAB(r"^total\s+(?:income|revenue)\b(?!.*comprehensive)")),
    ("materials", "costOfMaterialsConsumed", _LAB(r"^cost\s+of\s+(?:raw\s+)?materials?\s+(?:and\s+components\s+)?consumed")),
    ("purchases", "purchasesOfStockInTrade", _LAB(r"^purchases?\s+(?:of\s+)?(?:stock|traded\s+goods)")),
    ("inventories", "changesInInventories", _LAB(r"^(?:\(?increase\)?\s*/\s*decrease|changes?)\s+in\s+inventor")),
    ("employee", "employeeBenefitExpense", _LAB(r"^employees?\s+(?:benefits?\s+)?(?:expenses?|costs?)")),
    ("finance", "financeCosts", _LAB(r"^financ(?:e|ial)\s+(?:costs?|expenses?|charges)\s*(?:\(net\))?$")),
    ("depreciation", "depreciationAndAmortisation", _LAB(r"^depreciation")),
    ("other_expenses", "otherExpenses", _LAB(r"^other\s+expenses?\b")),
    ("total_expenses", "expenses", _LAB(r"^total\s+expenses?\b|^total\s+expenditure\b")),
    ("pre_exc", None, _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:from\s+ordinary\s+activities\s+)?before\s+(?:exceptional|share)")),
    ("exceptional", "exceptionalItemsBeforeTax", _LAB(r"^(?:total\s+)?exceptional\s+(?:items?|income|expenses?|gains?|loss(?:es)?|\(?(?:income|gain|loss)\)?\s*/)\b(?!.*\btax\b.*\bafter\b)")),
    ("associates", "profitOrLossOfAssociates", _LAB(r"^share\s+(?:in\s+|of\s+)(?:net\s+)?(?:profit|loss|\(loss\)|\(profit\)|results?)")),
    ("pbt", "profitBeforeTax", _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:from\s+ordinary\s+activities\s+)?before\s+tax\b")),
    ("tax_total", "taxExpense", _LAB(r"^(?:total\s+)?tax\s+expenses?\b|^total\s+tax\b|^provision\s+for\s+tax")),
    ("tax_earlier", None, _LAB(r"^(?:current\s+|income\s+)?tax\b[^\n]{0,60}?\b(?:earlier|prior|previous)\s+(?:years?|periods?)")),
    ("tax_current", None, _LAB(r"^current\s+tax")),
    ("tax_deferred", None, _LAB(r"^deferred\s+tax")),
    ("tax_earlier", None, _LAB(r"^(?:tax\s+(?:adjustments?\s+)?(?:for|of|relating\s+to)\s+(?:earlier|prior)|(?:short|excess)\s+provision|earlier\s+years?)")),
    ("pat_cont", None, _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:for\s+the\s+(?:period|quarter|year)\s+)?from\s+continuing")),
    ("discontinued", "profitLossFromDiscontinuedOperationsAfterTax", _LAB(r"^(?:net\s+)?(?:profit|loss|\(loss\))\s*(?:/\s*\(?loss\)?\s*)?(?:after\s+tax\s+)?from\s+discontinued")),
    ("pat", "profitLossForPeriod", _LAB(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:after\s+tax|for\s+the\s+(?:period|quarter|year))\b"
                                        r"|^group\s+(?:consolidated\s+)?net\s+profit\b|^consolidated\s+net\s+profit\b")),
    ("owners", "profitOrLossAttributableToOwners", _LAB(r"^(?:equity\s+)?(?:share)?holders\s+of\s+the\s+(?:company|parent)|^owners?\s+(?:of\s+the\s+)?(?:company|parent|holding)|^shareholders\s+of\s+the\s+company")),
    ("nci", "nonControllingInterests", _LAB(r"^non\s*[-–]?\s*controlling\s+interests?|^minority\s+interests?")),
    ("capital", None, _LAB(r"^paid[-\s]*up\s+(?:equity\s+)?(?:share\s+)?capital|^equity\s+share\s+capital")),
    ("eps_basic", "eps", _LAB(r"^basic\b(?!.*diluted)|^basic\s*(?:and|&|/)\s*diluted")),
    ("eps_diluted", "dilutedEps", _LAB(r"^diluted\b")),
)
FIELD_OF = {k: f for k, f, _ in FIELDS}
EXPENSE_LINES = ("materials", "purchases", "inventories", "employee", "finance", "depreciation", "other_expenses")
TAX_PARTS = ("tax_current", "tax_deferred", "tax_earlier")
_NOT_PAT = re.compile(r"comprehensive|before|attributable|continuing|discontinued|share\s+of|margin|%|per\s+share", re.I)
_FACE = (re.compile(r"face\s+value[^0-9\n]{0,25}?(\d+(?:\.\d+)?)\s*(?:/-|each|per\b|\))", re.I),
         re.compile(r"face\s+value[^\n]{0,80}?(?<![\d,.])(\d{1,3}(?:\.\d+)?)\s*/-", re.I),      # a scan put the figures between: "... 222 222 1/- per share"
         re.compile(r"(?<![\d,.])(\d{1,4}(?:\.\d+)?)\s*/\s*[-·]\s*each", re.I),     # "(of ₹ 10/- each)" printed cleanly elsewhere: before a scan's "f 101-"
         re.compile(r"face\s+value[^0-9\n]{0,25}?(\d+(?:\.\d+)?)", re.I),
         re.compile(r"(?:₹|rs\.?|re\.?|inr)\s*(\d+(?:\.\d+)?)\s*(?:/-\s*)?(?:each|per\s+share)", re.I))
_EPS_HEAD = re.compile(r"earnings?\s+per\s+(?:equity\s+)?share|\beps\b", re.I)


def classify(label: str) -> Optional[str]:
    """The key of a cleaned label, or None for a row FinLit does not store (other comprehensive income, other equity, ...). A label a scan put a
    space inside a word of ("Cost of Materia ls Consumed", "Non Controll ing Interest") is tried with each one space removed, and named only
    when every reading that names it agrees. Pure."""
    key = _classify(label)
    if key is not None or not label:
        return key
    words = label.split()
    if len(words) > 12:
        return None
    found = set()
    for i in range(1, len(words)):
        if words[i][:1].islower() or len(words[i - 1]) <= 2 or len(words[i]) <= 2:
            k = _classify(" ".join(words[:i - 1] + [words[i - 1] + words[i]] + words[i + 1:]))
            if k is not None:
                found.add(k)
    if not found:
        # letters a scan confused ("Defen-ed" for Deferred, "fo," for for, "ExcepUonal" for Exceptional): each swap tried alone, the same rule
        for bad, good in _OCR_SWAPS:
            alt = re.sub(bad, good, label)
            if alt != label:
                k = _classify(alt)
                if k is not None:
                    found.add(k)
    return found.pop() if len(found) == 1 else None


_OCR_SWAPS = ((r"(?<=[a-z])n-(?=[a-z])", "rr"), (r"\bfo,", "for"), (r"(?<=[a-z])U(?=[a-z])", "ti"), (r"(?<=[a-z])rn(?=[a-z])", "m"),
              (r"(?<=[a-z])1(?=[a-z])", "l"), (r"(?<=[a-z])0(?=[a-z])", "o"), (r"(?<=[A-Za-z])~(?=[a-z])", "e"))


def _classify(label: str) -> Optional[str]:
    low = clean_label(label)
    rest = re.sub(r"^.*?attributable\s+to\s*:?\s*", "", low)
    if rest != low and re.match(r"(?:the\s+)?(?:owners?|equity|shareholders|non\s*[-–]?\s*controlling|minority)", rest):
        low = re.sub(r"^the\s+", "", rest)            # "Attributable to: Owners of the Company"
    if not low:
        return None
    for key, _f, pat in FIELDS:
        if pat.search(low):
            if key == "pat" and re.search(r"\bbefore\s+(?:the\s+)?share\s+(?:of|in)\b", low) and not re.search(r"comprehensive|before\s+tax", low):
                return "pat_pre"       # "Net profit after tax before share of profit/(loss) from associates": the associates' share follows
            if key == "pat" and re.search(r"\band\s+(?:the\s+)?share\s+(?:of|in)\b[^\n]{0,40}\b(?:associates?|joint\s+ventures?)", low) \
                    and not re.search(r"comprehensive|before|attributable|margin|%|per\s+share", low):
                return "pat"           # "Profit After Tax and Share of Profit/(Loss) of Associates and Joint Ventures": the profit after that share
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


_MONTHS_LINE = re.compile(r"(?im)^[^\S\n]*(?:particulars[^\S\n]+)?((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[^\S\n]+){2,}"
                          r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?)[^\S\n]*$")
_DAY_YEAR = re.compile(r"(?<![\d.])(\d{1,2})[^\S\n]*,[^\S\n]*(20\d{2})(?!\d)")


def month_line_dates(head: str) -> List[Tuple[int, date]]:
    """Column dates printed as a line of months ("September June September September September March") over a line of days and years
    ("30, 2026 30,2026 30, 2025 ..."), as Wipro prints them: paired in order, only when the next line has as many. Pure."""
    for m in _MONTHS_LINE.finditer(head or ""):
        months = re.findall(r"[a-z]+", m.group(1).lower())
        nl = head.find("\n", m.end())
        if nl < 0:
            continue
        end = head.find("\n", nl + 1)
        line = head[nl + 1: end if end >= 0 else len(head)]
        dys = list(_DAY_YEAR.finditer(line))
        if len(dys) != len(months) or len(months) < 3:
            continue
        out = []
        for mon, dy in zip(months, dys):
            d = BR._valid(int(dy.group(1)), BR._MON.get(mon[:3], 0), int(dy.group(2)))
            if not d:
                break
            out.append((nl + 1 + dy.start(), d))
        else:
            return out
    return []


def _norm(text: str) -> str:
    """Scan quirks fixed before reading: a doubled dash in a date ("30--09-2026"). Pure."""
    return re.sub(r"(?<=\d)-{2,}(?=\d)", "-", text or "")


_OCR_MON = {"seo": "sep", "sec": "sep", "scp": "sep", "jim": "jun", "jnn": "jun", "mai": "mar", "dcc": "dec"}
_BLOCK_DATE = re.compile(r"(?<![\d])([0-3]\d?)[^\sA-Za-z']{0,5}(?:st|nd|rd|th|lh|1h|h)?\s*([A-Za-z]{3})[a-z]*\s*'\s*(\d{2})(?!\d)", re.I)
_FULL_DATE = re.compile(r"(?<![\d.])([0-3]?\d)\s?\.\s?([01]?\d)\s?\.\s?(20\d{2})(?!\d)")
_FIGTOK = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?|[-–—.]|nil")


def _block_dates(line: str) -> List[date]:
    """The column dates of one line printed short ("30th Sep'26", OCR'd "30111 Seo'26", "301h Jun'26"): the month's last day, since a results
    column ends a month. [] unless the line is dates and nothing else but headings. Pure."""
    out: List[date] = []
    full = list(_FULL_DATE.finditer(line))
    if full:
        for m in full:
            d = BR._valid(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if not d:
                return []
            out.append(d)
        return [] if re.search(r"\d", _FULL_DATE.sub("", line)) else out
    for m in _BLOCK_DATE.finditer(line):
        mon = m.group(2).lower()
        mon = _OCR_MON.get(mon, mon)
        if mon not in BR._MON:
            return []
        y, mo = 2000 + int(m.group(3)), BR._MON[mon]
        nxt = date(y + (mo == 12), mo % 12 + 1, 1)
        out.append(date.fromordinal(nxt.toordinal() - 1))
    rest = _BLOCK_DATE.sub("", line)
    if out and re.search(r"\d", rest):
        return []
    return out


def _cell(x: str) -> bool:
    return _is_fig(x) or x in (".", "-", "–", "—")


def _fig_run(line: str, n: int) -> Optional[Tuple[str, List[str]]]:
    """A line with exactly one run of n figures (at its end, or with the label's wrapped words after it): (label, figures). Pure."""
    parts = line.split()
    runs = [i for i in range(len(parts) - n + 1) if all(_cell(x) for x in parts[i:i + n])
            and (i == 0 or not _cell(parts[i - 1])) and (i + n == len(parts) or not _cell(parts[i + n]))]
    if len(runs) != 1 or runs[0] == 0:
        return None
    i = runs[0]
    return " ".join(parts[:i] + parts[i + n:]), parts[i:i + n]


# a line of status words only, as a block of columns prints under its dates ("Unaudited Unaudited", a scan's "Un audited"): passed over, never
# read as figures; any other word on the line ends the block as before
_STATUS_LINE = re.compile(r"\s*(?:(?:(?:un\s?)?audited|reviewed)\s*)+", re.I)


def stitch_blocks(text: str, want: Optional[Sequence[date]] = None) -> Optional[Tuple[str, List[date]]]:
    """A statement whose PDF text gives the labels with the first columns and then each further block of columns apart ("30th Seo'25
    30th Sep'26" then one line of figures a row), as Reliance's text layer does: the blocks put back beside the rows, but only a block whose line
    count equals the number of rows carrying figures in the first block exactly; any other block is left out (its columns unread). The result
    is plain text the reader reads as any other (every figure still has to tie). With `want` (the columns of the statement this page continues),
    a block left out gives blank cells ("-") in its columns, never figures, so the rows keep the statement's column count. Returns (text, its
    columns), or None when the text is not of that shape. Pure."""
    text = re.sub(r"(?<=\d)\}", ")", re.sub(r"\{(?=\d)", "(", text))       # OCR'd brackets: "{8,421)", "(5,554}"
    text = re.sub(r"(\(?\d{1,3},\d{1,2}) (\d{1,2}\)?)(?=\s)", lambda m: m.group(1) + m.group(2)
                  if len(re.sub(r"\D", "", m.group(1).split(",")[-1] + m.group(2))) == 3 else m.group(0), text)
    # spaces a scan put inside a figure ("61 ,41 9.2", "1,401 .7", "58,813. 0", "50,1 99.4"): joined, no digit changed
    for _ in range(2):
        text = re.sub(r"(?<=\d) (?=[,.]\d)|(?<=\d[,.]) (?=\d)", "", text)
        text = re.sub(r"(?<=,\d) (?=\d{2}(?:\.\d+)?\)?(?:\s|$))|(?<=,\d\d) (?=\d(?:\.\d+)?\)?(?:\s|$))", "", text)
    lines = text.splitlines()
    head = next((k for k, ln in enumerate(lines[:30]) if len(_block_dates(ln)) >= 1), None)
    if head is None:
        return None
    main = _block_dates(lines[head])
    n = len(main)
    blocks: List[Tuple[int, List[date], List[List[str]]]] = []
    k = head + 1
    while k < len(lines):
        ds = _block_dates(lines[k]) if k > head + 3 else []
        if ds:
            figs: List[List[str]] = []
            j = k + 1
            while j < len(lines) and j <= k + 2 and _STATUS_LINE.fullmatch(lines[j]):
                j += 1
            while j < len(lines):
                toks = lines[j].split()
                if len(toks) == len(ds) and all(_FIGTOK.fullmatch(x) and x.startswith("(") == x.endswith(")") for x in toks):
                    # a cell with one bracket ("(79 3)" split by a scan) ends the block: it is never read as two figures
                    figs.append(toks)
                    j += 1
                else:
                    break
            if figs:
                blocks.append((k, ds, figs))
                k = j
                continue
        k += 1
    if not blocks:
        return None
    end = blocks[0][0]
    body = lines[head + 1:end]
    rows = [(i, _fig_run(ln, n)) for i, ln in enumerate(body)]
    gap, cut = 0, len(body)
    for i, r in rows:                     # the statement ends at the first run of 4 lines without figures (the page's footer, an address)
        gap = 0 if r else gap + 1
        if gap >= 4 and any(rr for _, rr in rows[:i]):
            cut = i - 3
            break
    rows = [(i, r if i < cut else None) for i, r in rows]
    fig_rows = [i for i, r in rows if r]
    use = [(ds, figs) for _, ds, figs in blocks if len(figs) == len(fig_rows)]
    if not use and not want:
        return None
    have = main + [d for ds, _ in use for d in ds]
    dates = list(want) if want else have
    slots: List[int] = []                 # where each printed column goes among `dates` (two columns can share a date: the quarter and the half)
    j = 0
    for d in have:
        while j < len(dates) and dates[j] != d:
            j += 1
        if j == len(dates):
            return None                   # the printed columns are not those of the statement continued, in its order
        slots.append(j)
        j += 1
    if slots[:n] != list(range(n)):
        return None
    out = lines[:head] + [" ".join(d.strftime("%d.%m.%Y") for d in dates)]
    pos = {i: r for i, r in rows if r}
    for i, ln in enumerate(body):
        if i in pos:
            lab, figs = pos[i]
            r = fig_rows.index(i)
            printed = list(figs) + [x for _, fb in use for x in fb[r]]
            cells = ["-"] * len(dates)
            for slot, x in zip(slots, printed):
                cells[slot] = x
            out.append(" ".join([lab] + cells))
        else:
            out.append(ln)
    return "\n".join(out), dates


_HALF_WORDS = re.compile(r"half[\s-]*year|six\s+months", re.I)


def _half_back(d: date) -> Optional[date]:
    """The end of the half year before one ending d (30 September or 31 March), else None. Pure."""
    if (d.month, d.day) == (9, 30):
        return date(d.year, 3, 31)
    if (d.month, d.day) == (3, 31):
        return date(d.year - 1, 9, 30)
    return None


_MON_TOKEN = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:[^\S\n]*(\d{1,2})[^\S\n]*,[^\S\n]*((?:19|20)\d{2}))?",
                        re.I)
_DAY_YEAR = re.compile(r"(?<![\d.,])(\d{1,2})[^\S\n]*,[^\S\n]*((?:19|20)\d{2})(?!\d)")


def mixed_month_dates(head: str) -> List[Tuple[int, date]]:
    """Column dates on a line of months where some carry their day and year ("March 31,2026") and the others take theirs, in order, from the
    next line ("September ... September" over "30,2026 30,2025"): a scanned SME head. Every month must get a day and year, else none. Pure."""
    lines = head.split("\n")
    pos = 0
    for k, ln in enumerate(lines):
        toks = list(_MON_TOKEN.finditer(ln))
        if len(toks) >= 3 and k + 1 < len(lines):
            spare = [(m.start(), m) for m in _DAY_YEAR.finditer(lines[k + 1])]
            need = sum(1 for m in toks if not m.group(2))
            if need and len(spare) == need:
                out: List[Tuple[int, date]] = []
                it = iter(spare)
                for m in toks:
                    mon = BR._MON[m.group(1).lower()[:3]]
                    if m.group(2):
                        day, yr, at = int(m.group(2)), int(m.group(3)), pos + m.start()
                    else:
                        off, d = next(it)
                        day, yr, at = int(d.group(1)), int(d.group(2)), pos + len(ln) + 1 + off
                    try:
                        out.append((at, date(yr, mon, day)))
                    except ValueError:
                        return []
                return out
        pos += len(ln) + 1
    return []


def _rules_out(text: str) -> str:
    """A scanned table's column rules taken out without touching a digit: a lone "|", "[" or "]" between words or figures, and one glued to the
    end of a figure ("(3,636.74)|", "(1.55)]"). Pure."""
    text = re.sub(r"(?<=[\d)])[|\]](?=\s|$)", "", text, flags=re.M)
    text = re.sub(r"(?<!\S)[|\[\]](?!\S)", " ", text)
    text = re.sub(r"(?<!\S)[|\[](?=[A-Za-z(])", "", text)                    # a rule glued to the start of a label ("[Expenses", "|Profit")
    # a serial OCR'd to stray letters ("W", "v", "Vi", "VIl", "Xl", "il") before a label, at a line's start or after a row's figures
    text = re.sub(r"(?m)(^|(?<=[\d)\-]) )[IVXLivxlW1]{1,4}\s+(?=[A-Z(])", r"\1", text)
    for bad, good in _OCR_WORDS:
        text = re.sub(rf"(?i)\b{bad}\b", good, text)
    text = re.sub(r"\s+(tax\s?expenses?:)", r"\n\1", text, flags=re.I)        # a heading the scan put after a row's figures
    return text


# letters a scan misread in the words of a results table, whole words only, never a digit (each found in a real SME filing, Rajesh Power
# 544291, Sep 2026; the figures they name are still kept only when the filing's totals tie them)
_OCR_WORDS = (("ltems", "items"), ("\\(ioss\\)", "(loss)"), ("ioss", "loss"), ("deterred", "deferred"), ("eartier", "earlier"),
              ("cansumed", "consumed"), ("peid", "paid"), ("taxexpense", "tax expense"), ("exceptionalitems", "exceptional items"))


def half_columns(found: Sequence[date]) -> Optional[List[date]]:
    """An SME results filing's columns (half-yearly, SEBI LODR Reg 33 for the SME platform): the half year, the previous half year, the same
    half year a year ago, then the year's 31 March (with the March half, the year and the year before). None when the dates do not make that
    shape. Pure."""
    for i in range(len(found) - 2):
        d0, d1, d2 = found[i], found[i + 1], found[i + 2]
        if not (_half_back(d0) and d1 == _half_back(d0) and d2 == date(d0.year - 1, d0.month, d0.day)):
            continue
        cols = [d0, d1, d2]
        years = [d0, d2] if d0.month == 3 else [date(d0.year, 3, 31)]
        for d, want in zip(found[i + 3:], years):
            if d != want:
                break
            cols.append(d)
        return cols
    return None


def _head_and_columns(text: str) -> Optional[Tuple[int, List[date]]]:
    """(offset where the rows start, columns) when the text's head makes SEBI's column shape. The rows start after the line that holds the last
    column date. Dates as printed whole (30.09.2026, September 30, 2026, Sep'26, Q2FY27) first, then dates a PDF split in two. Pure."""
    head = text[:4000]
    first = _FIRST_ROW.search(head)
    for found in (BR.header_dates(head), split_dates(head[:first.start()] if first else head), month_line_dates(head)):
        if len(found) < 3:
            continue
        for i in range(len(found) - 2):
            cols = BR.columns([d for _, d in found[i:]])
            if cols:
                positions = [p for p, _ in found[i:i + len(cols)]]
                end = text.find("\n", positions[-1])
                return (end + 1 if end >= 0 else len(text)), cols
    h = head[:first.start()] if first else head
    for found in (BR.header_dates(head), split_dates(h), mixed_month_dates(h)):    # an SME filing: half years, then the year
        for i in range(len(found) - 2):
            cols = half_columns([d for _, d in found[i:]])
            if cols:
                positions = [p for p, _ in found[i:i + len(cols)]]
                end = text.find("\n", max(positions))       # a mixed head takes some days from the line below the months
                if not _HALF_WORDS.search(text[:end if end >= 0 else len(text)]):    # the head itself says half year
                    return None
                return (end + 1 if end >= 0 else len(text)), cols
    return None


_DASH = re.compile(r"[-–—]")


def segments(line: str, ncols: int) -> List[Tuple[str, List[str]]]:
    """The rows on one line. Usually one: (label, trailing figures). A scanned page sometimes puts two rows on one line ("Employee benefits
    expense - 826 740 ... Power and fuel - 2,409 ...") or words after a row's figures ("... (2,429 (2,656 (3,525) in-trade"): then every run of
    exactly one figure per column is a row, labelled by the words before it (a lone leader dash before a full run of figures is dropped), and
    words after the last run are added to its label. A line with no such run keeps the plain split. Pure."""
    parts = (line or "").split()
    runs: List[Tuple[bool, List[str]]] = []
    for pc in parts:
        f = _is_fig(pc)
        if runs and runs[-1][0] == f:
            runs[-1][1].append(pc)
        else:
            runs.append((f, [pc]))
    if not runs or (runs[-1][0] and len([r for r in runs if r[0]]) == 1):
        return [split_row(line)]
    out: List[Tuple[str, List[str]]] = []
    words: List[str] = []
    for is_fig, pcs in runs:
        if not is_fig:
            words += pcs
            continue
        fs = pcs
        if len(fs) == ncols + 1 and _DASH.fullmatch(fs[0]) and all(not _DASH.fullmatch(x) for x in fs[1:]):
            fs = fs[1:]
        if len(fs) == ncols:
            out.append((" ".join(words), fs))
            words = []
        else:
            words += pcs                       # a number inside the label ("note 4"), or a run that is not one figure per column
    if not out:
        return [split_row(line)]
    if words:
        lab, fs = out[-1]
        out[-1] = (f"{lab} {' '.join(words)}".strip(), fs)
    return out


def _mend_decimals(ln: str) -> str:
    """A scan that split a figure's decimals off, mended without changing a digit, only on a line whose other figures carry two decimals:
    "406. 70" -> "406.70"; and a lone ".18" in the label with the line's last figure printed without decimals ("Other Income .18 38.57 ... 79")
    -> that figure "79.18". Pure."""
    parts = ln.split()
    two = sum(1 for x in parts if re.fullmatch(r"\(?-?[\d,]+\.\d{2}\)?", x))
    if two < 2:
        return ln
    ln = re.sub(r"(?<!\S)(\(?\d[\d,]*\.) (\d{2}\)?)(?!\S)", r"\1\2", ln)
    # a space inside a figure before its separator ("32 ,923.98", "6,532 .10"): joined
    ln = re.sub(r"(?<!\S)(\(?\d[\d,]*) (?=[,.]\d)", r"\1", ln)
    # separators a scan misread, digits unchanged: "2.414.26" -> "2,414.26"; "2,017,60" (no decimal point, two digits after the last comma)
    # -> "2,017.60"; only here, where the line's figures carry two decimals
    ln = re.sub(r"(?<!\S)(\(?\d{1,3})\.(\d{3})\.(\d{2}\)?)(?!\S)", r"\1,\2.\3", ln)
    ln = re.sub(r"(?<!\S)(\(?\d{1,3}(?:,\d{2,3})*),(\d{2}\)?)(?!\S)", lambda m: m.group(1) + "." + m.group(2), ln)
    parts = ln.split()
    frac = [i for i, x in enumerate(parts) if re.fullmatch(r"\.\d{2}", x)]
    if len(frac) == 1 and parts and re.fullmatch(r"\(?\d[\d,]*\)?", parts[-1]) and frac[0] < len(parts) - 1 \
            and all(_is_fig(x) for x in parts[frac[0] + 1:]):
        last = parts[-1]
        mended = last[:-1] + parts[frac[0]] + ")" if last.endswith(")") else last + parts[frac[0]]
        parts = parts[:frac[0]] + parts[frac[0] + 1:-1] + [mended]
        ln = " ".join(parts)
    return ln


_CELL_MARK = re.compile(r"(?:(?<=\s)|^)[\[(][a-h][\])](?=\s)")


def _grouped_cells(body: str, ncols: int) -> str:
    """Rows printed as one grouped cell, as Hero prints them: the labels of a group, one to a line ("[a] Cost of raw materials consumed" ...
    "[g] Other expenses", or "Current tax", "Deferred tax charge/(credit)"), followed by the group's figures column after column, one or a
    few to a line. Put back as one line per label, only when the group's figures number exactly (labels x columns) and at least one line
    holds figures alone; the first column's figures of every label come first. A first label that makes the count fail is tried as the
    group's heading ("7 Tax expense"). A line starting lowercase continues the label above it. Every figure still has to tie. Pure."""
    lines = (body or "").splitlines()
    out: List[str] = []
    i = 0
    while i < len(lines):
        items: List[str] = []
        figs: List[str] = []
        j = i
        while j < len(lines):
            lab, fs = split_row(lines[j].strip())
            if not lab:
                break
            if items and (lab[:1].islower() or lab[:1] in "-–") and not _CELL_MARK.match(lab) and not fs:
                items[-1] = f"{items[-1]} {lab}"
            else:
                items.append(lab)
            j += 1
            if fs:
                figs.extend(fs)
                break
        alone = 0
        while j < len(lines):
            lab, fs = split_row(lines[j].strip())
            if lab or not fs:
                break
            figs.extend(fs)
            alone += 1
            j += 1
        fit = None
        if alone and len(items) >= 2:
            for head in (0, 1):
                k = len(items) - head
                if k >= 2 and len(figs) == k * ncols:
                    fit = head
                    break
        if fit is None:
            out.append(lines[i])
            i += 1
            continue
        if fit:
            out.append(items[0])
        group = items[fit:]
        k = len(group)
        for n, sub in enumerate(group):
            out.append(" ".join([sub] + [figs[c * k + n] for c in range(ncols)]))
        i = j
    return "\n".join(out)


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

    for raw in _grouped_cells(body, ncols).splitlines():
        ln = re.sub(r"[ \t]+", " ", raw).strip()
        ln = re.sub(r"(?:(?<=\s)|^)\*(?=\(?\d)", "", ln)       # "*10.67": a figure marked not annualised
        if not ln:
            continue
        ln = _mend_decimals(ln)
        segs = segments(ln, ncols)
        if len(segs) > 1:
            flush()
            out.extend(segs)
            continue
        lab, fs = segs[0]
        if lab and fs and label and not figs and classify(label) is not None and classify(lab) is None and len(label) < 160 \
                and (lab[0].islower() or lab[0] in "-–•") and not _PREFIX.match(lab).group(0).strip():
            # continuation text only ("joint ventures and tax (1 - 2) 6,361.27", "- Associate and joint venture (1) 2 ..."), never a row of its own
            lab, label = f"{label} {lab}", ""           # "3. Profit before exceptional items, share of ..." + "joint ventures and tax (1 - 2) 6,361.27 ..."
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
    if len(cols) >= 3 and cols[1] == _half_back(cols[0]):           # an SME filing (half_columns): H1 to 30 September, H2 to 31 March
        return ["H1" if c.month == 9 else "H2" for c in cols[:3]] + ["FY"] * len(cols[3:])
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


def read_table(text: str, default_unit: Optional[Tuple[float, str]] = None, own_page: Optional[str] = None,
               infer: Optional[set] = None) -> Optional[Dict[str, Any]]:
    """One statement of results (its page text, the next page appended when the table runs over): the columns, the basis, the unit, every
    figure kept (by FinEdge field, in rupees) per column, and every figure dropped with its reason. None when the text has no results table
    (no SEBI column shape, or no profit before tax row). Pure."""
    text = _norm(text)
    own_page = _norm(own_page) if own_page is not None else None
    hc = _head_and_columns(text)
    if not hc:
        return None
    start, cols = hc
    head = text[:start]
    unit = unit_of(text[:start + 600]) or unit_of(text) or default_unit
    ncols = len(cols)
    body = text[start:]
    if cols and len(cols) >= 3 and cols[1] == _half_back(cols[0]):
        body = _rules_out(body)                  # a scanned SME page prints the column rules; the quarterly reading is left exactly as it was
    rows = rows_of(body, ncols)
    got: Dict[str, List[Tuple[Optional[float], int]]] = {}
    extra_lines: List[Tuple[str, List[Tuple[Optional[float], int]]]] = []
    labels: Dict[str, str] = {}
    face = face_value(text)
    in_exp, attr, eps_mode = False, None, False
    prev: Optional[str] = None
    owners_taken = False
    skipped: List[str] = []
    unread: set = set()
    partial: List[Tuple[str, str, List[str]]] = []         # rows printed with blank cells: (key or "x", label, figures)
    income_block, rev_cands = True, []
    exc_parts: List[Tuple[str, List[Tuple[Optional[float], int]]]] = []
    assoc_after_pat = False      # a share of associates row (read or not) printed after the profit after tax
    seq: List[str] = []                 # the keys of the labelled rows with figures, in order: what fixes a position (read())
    inferred: List[Tuple[str, str]] = []  # rows named by their place: (the key before, the key given)
    unnamed: List[Tuple[str, List[str]]] = []
    seq_done = False
    for lab, fs in rows:
        key = classify(lab) if lab else None
        if key and fs and seq and seq[-1].startswith("eps") and not key.startswith("eps"):
            seq_done = True                 # rows after the EPS lines (notes, segments) fix no position of the statement
        if key and fs and not seq_done:
            seq.append(key)
        if key == "associates" and "pat" in got and "pat_pre" not in got:
            assoc_after_pat = True
        low = clean_label(lab)
        if key in ("total_expenses", "pre_exc", "exceptional", "associates", "pbt", "tax_total", "tax_current", "pat_pre", "pat"):
            in_exp = False                                          # the expense block ends at its total, or at the first row after it
        if (low.startswith("expenses") or low in ("expenditure", "expenses:", "total expenditure")) and key is None and "total_expenses" not in got:
            in_exp = True                     # the expenses heading; never after their total ("Expenses towards New Labour Code" is exceptional)
        if "attributable" in low:
            attr = "tci" if "comprehensive" in low else ("profit" if not owners_taken else "tci")
        elif "comprehensive" in low and key is None:
            attr = "tci" if owners_taken or attr == "profit" else attr
        if _EPS_HEAD.search(lab or ""):
            eps_mode = True
        if income_block and (key in (None, "revenue")) and len(fs) == ncols and low:
            rev_cands.append((lab, [value_of(f) for f in fs]))      # revenue, its parts, or its total: the income tie picks
        if key in ("total_income", "total_expenses") or key in EXPENSE_LINES or low.startswith("expenses") or low.startswith("expenditure"):
            income_block = False
        if key is None and fs and len(fs) != ncols and low and "pre_exc" in got and "pbt" not in got and not in_exp:
            unread.add("exceptional")      # "Expenses towards New Labour Code - 119.00": an exceptional line with blank cells; placed by the pbt tie
            skipped.append(f"exceptional: line '{lab[:40]}': {len(fs)} figures for {ncols} columns")
            if "exceptional" not in got:
                partial.append(("exceptional", lab, fs))
            continue
        if key is None and len(fs) == ncols and low and "pre_exc" in got and "pbt" not in got and not in_exp:
            exc_parts.append((lab, [value_of(f) for f in fs]))      # "8. Exceptional item" / "Impact of Labour Codes": its lines
            continue
        if key is None and in_exp and "total_expenses" not in got and fs and len(fs) != ncols and low and not re.fullmatch(r"[\d\s()+\-]*", low):
            unread.add("x:any")                                     # an expense line with blank cells: the expenses tie cannot be checked
            partial.append(("x", lab, fs))
            skipped.append(f"expense line '{lab[:40]}': {len(fs)} figures for {ncols} columns")
            continue
        if key is None and len(fs) == ncols and in_exp and "total_expenses" not in got:
            extra_lines.append((lab, [value_of(f) for f in fs]))   # an expense line the list does not name ("Power and fuel"), or whose label the PDF lost
            continue
        if key is None and len(fs) == ncols and not low:
            # a row whose label the PDF lost: named by its place only where the format fixes it, and kept only if its tie holds
            if prev == "total_expenses" and "pre_exc" not in got:
                key = "pre_exc"
            elif prev == "associates" and "pat" in got and "pat_pre" not in got:
                key = "pat"
            if key is not None:
                if infer is not None and (prev or "", key) not in infer:
                    # the filing prints no labelled row at this position anywhere else: its identity is not fixed, so it is not named
                    unnamed.append((key, fs))
                    key = None
                else:
                    inferred.append((prev or "", key))
        if key is None:
            if lab or fs:
                prev = None if fs else prev
            continue
        if key == "pat" and (prev == "associates" or assoc_after_pat) and "pat" in got and "pat_pre" not in got and len(fs) == ncols:
            got["pat_pre"] = got.pop("pat")                        # profit after tax, then the share of associates, then the total
            labels["pat_pre"] = labels.pop("pat", "")
        if key == "total_expenses":
            in_exp = False
        if key in EXPENSE_LINES and not in_exp and key not in got and "total_expenses" not in got:
            in_exp = in_exp or key == "materials"      # never after the expenses' total (a page's stray labels printed at its end)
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
                partial.append((key, lab, fs))
            continue
        if key in unread and key not in got:
            unread.discard(key)        # a heading with stray figures, then its full total ("6 Exceptional items: a) ...", "Total exceptional items")
            partial = [p for p in partial if p[0] != key]
        if key in got:
            continue            # the first row of a key wins (a second "Basic" belongs to a discontinued-operations block)
        got[key] = [value_of(f) for f in fs]
        labels[key] = lab or "(label not in the PDF text; named by its place)"
        prev = key
        if key in EXPENSE_LINES and not in_exp and "total_expenses" not in got:
            in_exp = True
    order = list(got.keys())
    if "pat" in got and "pat_pre" not in got and (assoc_after_pat or "associates" in got and order.index("associates") > order.index("pat")):
        # the share of associates printed after the profit after tax, and no total after it read: that profit is before the share, never
        # the period's profit (it is kept only as the pat tie's member)
        got["pat_pre"] = got.pop("pat")
        labels["pat_pre"] = labels.pop("pat", "")
    _pick_revenue(got, labels, rev_cands, ncols)
    if exc_parts and "exceptional" not in got:
        # the exceptional items printed as a heading and its lines: their sum is the exceptional items (checked by the pbt tie)
        got["exceptional"] = [(sum((v[i][0] or 0.0) for _, v in exc_parts), max(v[i][1] for _, v in exc_parts)) for i in range(ncols)]
        labels["exceptional"] = "; ".join(lab for lab, _ in exc_parts)
    _place_partial(cols, got, extra_lines, labels, unread, skipped, partial)
    if "pbt" not in got and "pat" not in got:
        return None
    if not any(k in got for k in ("total_income", "total_expenses")) and sum(k in got for k in EXPENSE_LINES) < 3:
        return None      # a summary of a few items ("the specified items of the standalone results") or a segment table: not the statement
    res = _tie(cols, _basis(head, own_page if own_page is not None else text), unit, face, got, extra_lines, labels, skipped, unread)
    res["counts"]["labelInferred"] = len(inferred)
    res["counts"]["labelInferredBy"] = {"layout": 0, "ties": 0}
    res["_inferred"], res["_seq"] = inferred, seq
    for key, fs in unnamed:
        for c, f in zip(cols, fs):
            v = value_of(f)[0]
            if v is None:
                continue
            res["dropped"].append({"column": c.isoformat(), "field": FIELD_OF.get(key) or key, "label": "", "value": v,
                                   "reason": "a row whose label the PDF lost, at a position no labelled row of this filing fixes"})
            res["counts"]["dropped"] += 1
    return res


def place(figs: Sequence[Tuple[Optional[float], int]], residual: Sequence[Optional[float]], tol: float) -> Optional[List[Tuple[Optional[float], int]]]:
    """A row printed with blank cells, placed by the filing's own totals: `residual` is, per column, what the row must be for its tie to hold
    (the total less every other part). Every way of putting the row's figures, in order, into that many columns is tried (blank columns count
    as 0); a placement is kept only when it alone leaves every column within rounding (`tol`): if none does, or two do, None (the row stays
    unread). Pure."""
    from itertools import combinations
    if any(r is None for r in residual):
        return None
    vals = [v for v, _ in figs]                    # a "-" is a column printed without a figure: 0 in its tie
    n, k = len(residual), len(vals)
    if k == 0 or k > n:
        return None
    fits = []
    for idx in combinations(range(n), k):
        row = [0.0] * n
        for i, v in zip(idx, vals):
            row[i] = v or 0.0
        errs = [abs(residual[i] - row[i]) for i in range(n)]
        if max(errs) <= tol:
            fits.append((sum(errs), idx, row))
    if not fits:
        return None
    fits.sort(key=lambda f: f[0])
    best = fits[0][2]
    if any(max(abs(a - b) for a, b in zip(best, f[2])) > tol for f in fits[1:]):
        return None                                 # two placements giving figures beyond rounding of each other: never chosen between
    fits = [fits[0][1]]
    d = max([dd for _, dd in figs] or [0])
    out: List[Tuple[Optional[float], int]] = [(None, d)] * n
    for i, f in zip(fits[0], figs):
        out[i] = f
    return out


def _place_partial(cols: List[date], got: Dict[str, Any], extra: List[Tuple[str, List[Tuple[Optional[float], int]]]], labels: Dict[str, str],
                   unread: set, skipped: List[str], partial: List[Tuple[str, str, List[str]]]) -> None:
    """Rows with blank cells placed by their tie (place()): one expense line among the others and the total expenses, or the exceptional items
    between profit before exceptional items and profit before tax. A placed row is read as printed (blank = no figure) and its ties run."""
    n = len(cols)

    def col(k: str, i: int) -> Optional[float]:
        v = got[k][i][0] if k in got else None
        return v

    def decs(keys: Sequence[str]) -> int:
        return max([d for k in keys if k in got for _, d in got[k]] or [0])

    xs = [p for p in partial if p[0] == "x"]
    if len(xs) == 1 and "total_expenses" in got:
        _, lab, fs = xs[0]
        lines = [k for k in EXPENSE_LINES if k in got]
        resid = []
        for i in range(n):
            t = col("total_expenses", i)
            resid.append(None if t is None else t - sum((col(k, i) or 0.0) for k in lines) - sum((e[1][i][0] or 0.0) for e in extra))
        d = decs(["total_expenses"] + lines)
        placed = place([value_of(f) for f in fs], resid, 2 * 10 ** -d + 1e-9)   # tighter than a tie: a blank must not hide a figure
        if placed:
            extra.append((lab, [(v if v is not None else 0.0, dd) for v, dd in placed]))
            unread.discard("x:any")
            skipped[:] = [x for x in skipped if not x.startswith("expense line")]
    for key, lab, fs in partial:
        if key == "nci" and "pat" in got and "owners" in got:
            resid = [None if col("pat", i) is None or col("owners", i) is None else col("pat", i) - col("owners", i) for i in range(n)]
            placed = place([value_of(f) for f in fs], resid, 2 * 10 ** -decs(["pat", "owners"]) + 1e-9)
            if placed:
                got["nci"] = placed
                labels["nci"] = lab
                unread.discard("nci")
                skipped[:] = [x for x in skipped if not x.startswith("nci:")]
        if key == "exceptional" and "pbt" in got and "pre_exc" in got:
            resid = [None if col("pbt", i) is None or col("pre_exc", i) is None else col("pbt", i) - col("pre_exc", i) - (col("associates", i) or 0.0)
                     for i in range(n)]
            tol = 2 * 10 ** -decs(["pbt", "pre_exc"]) + 1e-9
            placed = place([value_of(f) for f in fs], resid, tol)
            if not placed and re.search(r"expense|provision|impairment|loss|write|cost", lab, re.I) and not re.search(r"income|gain|profit", lab, re.I):
                # an exceptional expense printed as a positive figure under a "(5-6)" total: the same placement with the figures as costs
                placed = place([(-v if v is not None else None, d) for v, d in (value_of(f) for f in fs)], resid, tol)
            if placed and sum(1 for p in partial if p[0] == "exceptional") == 1:
                got["exceptional"] = placed
                labels["exceptional"] = lab
                unread.discard("exceptional")
                skipped[:] = [x for x in skipped if not x.startswith("exceptional:")]


def _pick_revenue(got: Dict[str, Any], labels: Dict[str, str], cands: List[Tuple[str, List[Tuple[Optional[float], int]]]], ncols: int) -> None:
    """Revenue from operations when the filing prints its parts and its total ("Revenue from contract with customers", "Other operating
    revenue", "Total revenue from operations"; or "Revenue from operations", "Income from investments ...", "Income from operations"): the row
    of the income block that, with other income, makes total income in every column, the last such row first (a total comes after its parts).
    When none does, the revenue row as read stays, and the income tie drops it."""
    if "total_income" not in got or not cands:
        return

    def ties_income(vals: List[Tuple[Optional[float], int]], slack: int) -> bool:
        for i in range(ncols):
            t, r = got["total_income"][i][0], vals[i][0]
            o = got["other_income"][i][0] if "other_income" in got else 0.0
            d = max(got["total_income"][i][1], vals[i][1])
            if t is None or r is None or abs((r or 0.0) + (o or 0.0) - t) > slack * 10 ** -d + 1e-9:
                return False
        return True

    for lab, vals in reversed(cands):
        if ties_income(vals, 3):
            got["revenue"] = vals
            labels["revenue"] = lab
            return
    if 2 <= len(cands) <= 4:
        # the parts printed with no total of their own ("Sale of products/ services", "Other operating revenue"): their sum, kept only when it
        # makes total income with other income in every column
        summed = [(sum((v[i][0] or 0.0) for _, v in cands),
                   max(v[i][1] for _, v in cands)) for i in range(ncols)]
        if ties_income(summed, len(cands) + 2):
            got["revenue"] = summed
            labels["revenue"] = "sum of: " + "; ".join(lab for lab, _ in cands)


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
            if unread and (total in unread or any(k in unread for k, _ in parts)
                           or ("x:any" in unread and any(k.startswith("x:") or k in EXPENSE_LINES for k, _ in parts))):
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
        tax_sign = 1.0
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
            if len(ties) > n0 and not ties[-1][2] and tax_parts:
                # a filing that prints the tax as a negative figure to be added ("8. Tax expense  a. Current tax (1,804.11)", "9. Profit after
                # tax (7 + 8)"): the same tie with the tax added; the tax is then stored as the cost it is (positive), as FinEdge stores it
                ties.pop()
                check("pat", [("pbt", 1)] + [(k, 1) for k, _ in tax_parts] + [("discontinued", 1)], "pat")
                if ties[-1][2]:
                    tax_sign = -1.0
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
        order = list(got.keys())
        pbt_tied = any(n == "pbt" and ok for n, _, ok in ties)
        assoc_unsure = ("associates" in got and "pbt" in got and order.index("associates") < order.index("pbt") and not pbt_tied
                        and (val("associates") or 0.0) != 0.0)
        failed = [(n, ks) for n, ks, ok in ties if not ok]
        inconsistent = [n for n, ks in failed if all(k in passed for k in ks)]
        col: Dict[str, Any] = {"periodEnd": end.isoformat(), "kind": kinds[i], "ties": {n: ok for n, _, ok in ties}, "row": {},
                               "_members": [(n, list(ks), ok) for n, ks, ok in ties]}
        for key in list(got.keys()):
            v = val(key)
            fe = FIELD_OF.get(key)
            if inconsistent:
                reason = f"the {', '.join(inconsistent)} tie fails although its figures hold elsewhere: the column is inconsistent"
            elif key == "pbt" and assoc_unsure and key in passed:
                reason = ("includes the share of associates printed above it, which no tie bears out; FinEdge's profit before tax is before "
                          "that share")
            elif key in passed:
                reason = None
            else:
                fails = [n for n, ks in failed if key in ks]
                reason = (f"does not tie ({', '.join(fails)})" if fails else "no total of the filing bears it out")
            if reason is None:
                if fe is None or v is None and key not in NIL_KEPT:
                    continue
                if key in ("eps_basic", "eps_diluted"):
                    col["row"][fe] = v
                else:
                    sign = tax_sign if key == "tax_total" or key in TAX_PARTS else 1.0
                    amt = (v or 0.0)
                    if key == "pbt" and assoc_in_pbt and "associates" in passed:
                        # FinEdge's profitBeforeTax is before the share of associates (the site's check: pat = pbt - tax + associates);
                        # a filing whose "Profit before tax" includes that share is stored the same way, so both read alike
                        amt -= (val("associates") or 0.0)
                    col["row"][fe] = round(amt * mult * sign, 2)
                out["counts"]["kept"] += 1
            else:
                if v is None:
                    continue
                out["dropped"].append({"column": end.isoformat(), "kind": kinds[i], "field": fe or key, "label": labels.get(key, ""),
                                       "value": v, "reason": reason})
                out["counts"]["dropped"] += 1
        if not inconsistent and "tax_total" not in got and "taxExpense" not in col["row"] and all(k in passed for k in TAX_PARTS if k in got) and any(k in got for k in TAX_PARTS):
            col["row"]["taxExpense"] = round(sum((val(k) or 0.0) for k in TAX_PARTS) * mult * tax_sign, 2)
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


def read(pages: Sequence[Any], known: Optional[Sequence[Sequence[str]]] = None) -> List[Dict[str, Any]]:
    """Every statement of results in a filing's pages (standalone and consolidated), each with its page number. A table that runs over is read
    with the next page appended (the next page's own head, when it has one, starts a table of its own). The first table of each basis wins.
    Pure."""
    texts = [_norm(page_text(p)) for p in pages]
    prev_cols: Optional[List[date]] = None
    for i, t in enumerate(texts):
        # tried first: a date finder over the whole head would pair dates of separate blocks; the stitch's exact line counts are the stronger sign
        st = stitch_blocks(t, want=prev_cols if prev_cols and not _FIRST_ROW.search(t) else None)
        if not st or not _head_and_columns(st[0]):
            prev_cols = None
            continue
        if _FIRST_ROW.search(st[0]):
            texts[i], prev_cols = st[0], st[1]
        elif prev_cols:
            # the statement's next page (EPS, ratios), put back the same way: read as its continuation, so its head line goes
            lines = st[0].splitlines()
            texts[i] = "\n".join(ln for ln in lines if not _block_dates(ln) and not re.fullmatch(r"(?:\d{2}\.\d{2}\.\d{4}\s*)+", ln.strip()))
            prev_cols = None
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
        tab["_text"] = (joined, t)
        out.append(tab)
    # a row named by its place stays named only when another table of the same filing prints that label at that position (after the same
    # labelled row); otherwise the table is read again without naming it, and its figures are dropped with the reason
    for k, tab in enumerate(out):
        if tab.get("_inferred"):
            others = [x.get("_seq") or [] for j, x in enumerate(out) if j != k] + [list(sq) for sq in (known or [])]
            fixed = set()
            for a, b in tab["_inferred"]:
                if any((a, b) in zip(sq, sq[1:]) for sq in others):
                    fixed.add((a, b))
                    tab["counts"]["labelInferredBy"]["layout"] += 1
                elif _fixed_by_ties(tab, b, {y for _, y in tab["_inferred"]} - {b}):
                    fixed.add((a, b))
                    tab["counts"]["labelInferredBy"]["ties"] += 1
            if len(fixed) < len(tab["_inferred"]):
                again = read_table(tab["_text"][0], default_unit, own_page=tab["_text"][1], infer=fixed)
                if again:
                    again["page"] = tab["page"]
                    again["counts"]["labelInferredBy"] = dict(tab["counts"]["labelInferredBy"])
                    out[k] = again
    for tab in out:
        tab["labelled"] = list(tab.get("_seq") or [])      # the labelled rows' keys in order: `known` for the company's next filing
        for priv in ("_inferred", "_seq", "_text"):
            tab.pop(priv, None)
        for col in tab.get("columns") or []:
            col.pop("_members", None)
    return out


def _fixed_by_ties(tab: Dict[str, Any], key: str, other_unlabelled: set) -> bool:
    """A row named by its place whose identity the arithmetic fixes: in every column it has a figure, it is in two or more ties that hold, and no
    tie it is in has another row named by its place (two such rows in one tie could be swapped and still tie). Pure."""
    seen = False
    for col in tab.get("columns") or []:
        mine = [(n, ks, ok) for n, ks, ok in col.get("_members") or [] if key in ks]
        if not mine:
            continue
        seen = True
        if sum(1 for _, _, ok in mine if ok) < 2 or any(other_unlabelled & set(ks) for _, ks, _ in mine):
            return False
    return seen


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
