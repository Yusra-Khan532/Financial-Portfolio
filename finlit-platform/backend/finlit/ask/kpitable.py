"""M6 industry KPI tables (B3, 22 Dec 2026; the coordinator's split with B7 of OWN-AI's no-key gap list; the 20 Dec Multibagg run's M6 Q5 and Q6,
docs/finlit-ai/runs/MULTIBAGG-2026-12-20.md): one KPI or two, for several companies of one industry, from FinLit's KPI registry, by a no-model card.

  "Which private banks have the highest CASA ratio, and how has it changed over the last four quarters?"
  "Compare gross and net NPA of the five largest public sector banks over the last five quarters."
  "CASA ratio of HDFC Bank, ICICI Bank and Axis Bank"

The companies are named (two to six), or an NSE group is named ("private banks", "public sector banks", "cement companies" ...) and they are
chosen by size ("the five largest": market value from the nightly listing quotes) or by the KPI's newest filed figure ("highest", "lowest").
The card prints only FILLED registry cells (finlit/kpireg/service.industry_table: the same rows as the company page and the industry report),
each with its quarter and the document it was copied from (kind, filing date, page); a blank gives its reason, never 0. Only KPIs the registry
marks comparable across companies are tabled (NIM, PCR and credit cost get kpicards.not_ranked_card instead). Every word of the question must be
accounted for: a measure the registry does not hold ("cost per tonne") sends the whole question to the written answer, never half a card.

Describes the companies' filings; never advises. Pure helpers tested in tests/test_kpi_table_m6.py.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import companies as C
from . import kpicards as KC

# NSE groups a member names, as (pattern, level, NSE name, how the card names them). The first that matches wins, so the narrower comes first.
GROUPS: Tuple[Tuple[re.Pattern, str, str, str], ...] = tuple((re.compile(p), lv, nse, label) for p, lv, nse, label in (
    (r"\bprivate(?: sector)? (?:banks?|lenders?)\b", "basic_industry", "Private Sector Bank", "private sector banks"),
    (r"\b(?:public sector|psu|ps|state[- ]owned|state[- ]run|government[- ]owned|government|public) (?:sector )?(?:banks?|lenders?)\b",
     "basic_industry", "Public Sector Bank", "public sector banks"),
    (r"\bbanks\b|\bbanking (?:companies|stocks|sector|industry)\b", "industry", "Banks", "banks"),
    (r"\blife insurers?\b|\blife insurance companies\b", "basic_industry", "Life Insurance", "life insurers"),
    (r"\bgeneral insurers?\b|\bgeneral insurance companies\b|\bnon[- ]life insurers?\b", "basic_industry", "General Insurance", "general insurers"),
    (r"\bhousing finance (?:companies|firms|lenders)\b|\bhfcs\b", "basic_industry", "Housing Finance Company", "housing finance companies"),
    (r"\bnbfcs\b|\bnon[- ]bank(?:ing)? (?:financial companies|lenders)\b", "basic_industry", "Non Banking Financial Company (NBFC)", "NBFCs"),
    (r"\bcement (?:companies|makers|manufacturers|producers|players|stocks|firms|industry|sector)\b", "industry", "Cement & Cement Products",
     "cement companies"),
    (r"\bit (?:companies|services companies|majors|firms|stocks|services firms|sector|industry)\b", "industry", "IT - Software", "IT companies"),
    (r"\bpharma(?:ceutical)? (?:companies|makers|firms|stocks|sector|industry)\b", "industry", "Pharmaceuticals & Biotechnology",
     "pharmaceutical companies"),
    (r"\b(?:carmakers|car makers|automakers|auto makers|auto companies|automobile companies)\b", "industry", "Automobiles", "automakers"),
))
NUMBER = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
QUARTERS = re.compile(r"\b(?:last|past|previous|recent|latest) (two|three|four|five|2|3|4|5) quarters\b")
LATEST = re.compile(r"\b(?:latest|this|current|most recent|last) quarter\b")
CHANGE = re.compile(r"\bhow (?:has|have|did) .*\b(?:chang\w*|mov\w*|trend\w*)\b|\btrend\b|\bover time\b|\bchanged?\b")
SIZE = re.compile(r"\b(?:the )?(?:(top|largest|biggest) (two|three|four|five|six|2|3|4|5|6)|(two|three|four|five|six|2|3|4|5|6) (?:largest|biggest))\b")
HIGH = re.compile(r"\b(?:highest|best|top|strongest|leading|most)\b")
LOW = re.compile(r"\b(?:lowest|weakest|least|worst)\b")
# "Rank private banks by gross NPA" (B3's launch pass, 23 Dec 2026): ordered by the newest filed figure, highest first (the card says so).
RANK = re.compile(r"\b(?:rank|ranked|ranking|order|ordered|sort|sorted)\b")
# Anything that asks more than the figures: the written answer (with the same rows among its reads).
OTHER = re.compile(r"\b(?:why|how come|reasons?|explain|because|causes?|should|buy|sell|hold|invest|worth|good|bad|safe|risky|forecast|predict|"
                   r"expect\w*|outlook|guidance|target|will|going to|next (?:quarter|year)|impact|affect\w*|mean|means|meaning|define|definition|"
                   r"industry average|sector average|median)\b")
# The words a table question may hold besides companies, the group and the KPIs (anything else: no card).
ALLOWED = set("""what which who is are was were the a an of for in on over across among by with from to and or vs versus between compare compared
comparison show give list tell me table their its each all every as at ratio ratios figure figures number numbers level levels value values
latest last past previous recent most current this quarter quarters q1 q2 q3 q4 fy25 fy26 fy27 how has have did changed change changes moved
trend over time highest lowest top largest biggest best strongest weakest least worst leading two three four five six 2 3 4 5 6 banks bank
companies company stocks firms players makers lenders sector industry india indian listed per cent percent % it they them these those 's
rank ranked ranking order ordered sort sorted first share shares revenue revenues get gets got clients client customers do does
make simple""".split())
# M9 task 2 (task #796, Q24 of the owner's 25 Dec member run): measures FinLit's company report holds for every company, asked beside a KPI
# ("the five largest private banks with their latest net profit, ROE and gross NPA"). Read from the scores table (the latest quarter's net
# profit and its change on a year earlier, and ROE), each column naming its source. "Net profit margin" is a margin, never the profit.
MEASURES: Tuple[Tuple[str, re.Pattern], ...] = (
    ("net_profit", re.compile(r"\b(?:net profits?|profits? after tax|pat)\b(?! margins?)")),
    ("roe", re.compile(r"\b(?:roe|return on equity)\b")),
)
MEASURE_HEAD = {"net_profit": "Net profit", "roe": "ROE [FinLit company report, ratios]"}
RESULTS_SRC = "[FinLit company report, results]"
MOST_COMPANIES = 6
DEFAULT_GROUP = 5


def norm(question: str) -> str:
    """kpicards.norm (which reads "gross and net NPA" as both KPIs). Pure: tested."""
    return KC.norm(question)


def group_of(question: str) -> Optional[Tuple[str, str, str, Tuple[int, int]]]:
    """(level, NSE name, label, span) of the first NSE group the question names, or None. Pure: tested."""
    q = norm(question)
    for rx, level, nse, label in GROUPS:
        m = rx.search(q)
        if m:
            return level, nse, label, m.span()
    return None


def quarters_asked(question: str) -> int:
    """How many quarters, newest first: as asked ("last four quarters"), one for "latest quarter", four for "how has it changed", else one.
    Pure: tested."""
    q = norm(question)
    m = QUARTERS.search(q)
    if m:
        return NUMBER[m.group(1)]
    if LATEST.search(q):
        return 1
    return 4 if CHANGE.search(q) else 1


def order_asked(question: str) -> Tuple[str, Optional[int]]:
    """('size', n) for "the five largest", ('high'|'low', n) for the highest or lowest figure, else ('named', None). Pure: tested."""
    q = norm(question)
    m = SIZE.search(q)
    if m:
        return "size", NUMBER[m.group(2) or m.group(3)]
    if LOW.search(q):
        return "low", None
    if HIGH.search(q) or RANK.search(q):
        return "high", None
    return "named", None


def measures_asked(q_norm: str) -> List[str]:
    """The company measures (MEASURES) a normalised question asks for, in MEASURES' order. Pure: tested."""
    return [k for k, rx in MEASURES if rx.search(q_norm)]


def split_dual(kpis: Sequence[str], mids: Sequence[str], rows: Sequence[Dict[str, Any]]) -> Tuple[List[str], List[str]]:
    """A measure that is also a registry KPI (a bank's ROE): the company's own filing when at least two of the companies filed it, else
    FinLit's company report. Returns (kpis, company measures), each in its own order. Pure: tested."""
    ks, ms = list(kpis), [m for m in mids if m not in kpis]
    for k in [k for k in kpis if k in dict(MEASURES)]:
        if sum(1 for r in rows if _newest(r, k) is not None) < 2 and len(ks) > 1:
            ks.remove(k)
            ms.append(k)
    order = [m for m, _ in MEASURES]
    return ks, sorted(ms, key=order.index)


def leftover(question: str, kpi_ids: Sequence[str], names_removed: str, group_span: Optional[Tuple[int, int]] = None,
             measures: Sequence[str] = ()) -> List[str]:
    """The words of the question not accounted for by the companies (already removed), the group, the KPIs asked, the company measures asked
    and the table words: a measure FinLit does not hold shows here. Pure: tested."""
    q = f" {names_removed} "
    for k, rx in MEASURES:
        if k in measures:
            q = rx.sub(" ", q)
    for rx, *_ in GROUPS:
        q = rx.sub(" ", q)
    for k in kpi_ids:
        rx = KC._RX.get(k)
        if rx is not None:
            q = rx.sub(" ", q)
    return [w for w in q.split() if w not in ALLOWED and not re.fullmatch(r"q[1-4]|fy\d{2}|\d{4}", w)]


def asks_table(question: str) -> bool:
    """A cheap first look, before any read: a KPI word, nothing beyond the figures, and either a group or a comparison word. Pure: tested."""
    q = norm(question)
    if not q or len(question) > 200 or KC.ANY.search(q) is None or OTHER.search(q):
        return False
    return group_of(question) is not None or bool(re.search(r"\b(?:compare|comparison|vs|versus|between|and|highest|lowest|largest|top)\b|,", q)
                                                       or RANK.search(q))


# The registry's blank reasons. "not_printed" (A13 renames it "not_found"; both are read alike) means FinLit's reader found nothing in the
# filing: A13 counted 1,768 such blanks on 27 Dec 2026 and none was checked against the page (Bajaj Finance and SBI Cards print these ratios
# by law). So a member is never told a company "did not print" a figure: it is "not found in the filing by FinLit" (the coordinator, #2771).
NOT_FOUND = ("not_printed", "not_found")
_SHORT = {"due": "not due yet", "no_document": "no filing kept yet", "not_read": "filing not read yet", "not_printed": "not found in the filing by FinLit",
          "not_found": "not found in the filing by FinLit", "not_applicable": "not reported by this kind of company"}


def _not_found(cell: Optional[Dict[str, Any]]) -> bool:
    """FinLit's reader found nothing in a filing it keeps: decided by the reason code alone, never by the registry's words."""
    return bool(cell) and str(cell.get("reason") or "") in NOT_FOUND


def _blank(cell: Dict[str, Any]) -> str:
    return _SHORT.get(str(cell.get("reason") or ""), "not in FinLit's filings")


def _unread(cell: Optional[Dict[str, Any]]) -> bool:
    """A blank that is FinLit's: a filing it keeps, not read yet."""
    return bool(cell) and str(cell.get("reason") or "") == "not_read"


def no_change(new: Optional[Dict[str, Any]], old: Optional[Dict[str, Any]]) -> str:
    """Why the change on the quarter before is not worked out, from the blank quarter: "not read yet" when FinLit has not read a filing it
    keeps, "not found in its filing" when its reader found nothing there, "not filed" only when no filing is kept (the coordinator's read of
    #2771). Pure: tested."""
    blanks = [c for c in (new, old) if not _filed(c)]
    if any(_unread(c) for c in blanks):
        return "not worked out (one quarter not read yet)"
    if any(_not_found(c) for c in blanks):
        return "not worked out (one quarter not found in its filing)"
    return "not worked out (one quarter not filed)"


def kept_in(cell: Optional[Dict[str, Any]]) -> Optional[str]:
    """For a blank cell: the filing FinLit keeps and looked in, for the "filed in" column ("Results filing, filed 17 Oct 2026 (not found by
    FinLit)" or "(not read yet)"), or None when it keeps none. Pure: tested."""
    if not cell or _filed(cell) or not (cell.get("document") or {}).get("kind"):
        return None
    where = KC.cite({"document": {k: v for k, v in (cell.get("document") or {}).items() if k != "page"}})
    return where + (" (not read yet)" if _unread(cell) else " (not found by FinLit)" if _not_found(cell) else "")


def _newest(row: Dict[str, Any], kpi: str) -> Optional[float]:
    cells = (row.get("kpis") or {}).get(kpi) or []
    c = cells[0] if cells else None
    return float(c["value"]) if c and c.get("value") is not None and c.get("status") == "filed" else None


# Words that rank or judge one company against another ("compare" and "vs" only put them side by side).
RANKING = re.compile(r"\b(?:highest|lowest|best|worst|top|bottom|rank|ranks|ranked|ranking|rankings|most|least|largest|smallest|biggest|strongest|"
                     r"weakest|leaders?|laggards?|better|worse|higher|lower|more|less|ahead|behind|beats?|outperform\w*|which one|which of|peers?)\b")


# "the top three IT companies", "the five largest", "the leading IT companies": the N largest of a group by market value (M6-11)
TOP = re.compile(r"\b(?:the )?(?:top|largest|biggest|leading)(?: (two|three|four|five|six|[2-6]))?\b|\b(?:the )?(two|three|four|five|six|[2-6]) "
                 r"(?:largest|biggest)\b")


def top_of_group(question: str) -> Optional[int]:
    """How many of a group's largest the question asks for ("top" alone: DEFAULT_GROUP), or None. Pure: tested."""
    m = TOP.search(norm(question))
    if not m:
        return None
    w = m.group(1) or m.group(2)
    return NUMBER[w] if w else DEFAULT_GROUP


def side_by_side_ok(question: str, named: int, group: bool) -> bool:
    """M6-04 (A13 through the coordinator, 23 Dec 2026): a KPI the registry marks not comparable is put side by side for two to six named
    companies, and (M6-11) for the top N of an NSE group by market value, never with a ranking word (kpicards.not_ranked_card says why); a
    whole group with no size is refused. Pure: tested."""
    q = norm(question)
    if group:
        # "top cement companies BY realisation" ranks by the KPI: refused; "the top three IT companies' Europe share" lists them by size
        return top_of_group(question) is not None and not RANKING.search(TOP.sub(" ", q)) and not RANK.search(q) and not re.search(r"\bby\b", q)
    return 2 <= named <= MOST_COMPANIES and not RANKING.search(q) and order_asked(question)[0] == "named"


def measures_of(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """A company's measures from its scores row (np, yoy, roe, qend as read in kpi_table_card), or None when it holds none. Pure: tested."""
    def num(v: Any) -> Optional[float]:          # the scores table's numeric columns come back as Decimal
        if v is None or isinstance(v, (bool, str)):
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    out = {"net_profit": num(row.get("np")), "net_profit_yoy": num(row.get("yoy")), "roe": num(row.get("roe")),
           "period_end": _ymd(row.get("qend"))}
    return out if out["net_profit"] is not None or out["roe"] is not None else None


def _ymd(v: Any) -> Optional[date]:
    try:
        n = int(float(v))
        return date(n // 10000, n // 100 % 100, n % 100)
    except (TypeError, ValueError):
        return None


def quarter_label(d: date) -> str:
    """'Q2 FY27' for the quarter ending 30 Sep 2026 (India's financial year, April to March). Pure: tested."""
    return f"Q{(d.month - 4) % 12 // 3 + 1} FY{(d.year + (d.month >= 4)) % 100:02d}"


def _decimals(*vs: float) -> int:
    return max(len(f"{v:g}".split(".")[1]) if "." in f"{v:g}" else 0 for v in vs)


def _change(new: Dict[str, Any], old: Dict[str, Any]) -> str:
    """How a KPI moved between two filed cells: points for a percentage, else the change in per cent. Pure."""
    a, b = float(new["value"]), float(old["value"])
    if str(new.get("unit") or "") == "%":
        d = round(a - b, _decimals(a, b))
        return f"{d:+.{_decimals(a, b)}f} pts".replace("+0 pts", "0 pts").replace("-0 pts", "0 pts")
    if b == 0:
        return "not worked out (from zero)"
    return f"{(a / b - 1) * 100:+.1f}%"


def _filed(c: Optional[Dict[str, Any]]) -> bool:
    return bool(c) and c.get("status") == "filed" and c.get("value") is not None and bool(c.get("valueText"))


def _rupees_cr(v: float) -> str:
    return f"₹{v:,.0f} Cr" if v >= 0 else f"-₹{-v:,.0f} Cr"


def grid(rows: Sequence[Dict[str, Any]], kpis: Sequence[str], defs: Dict[str, Dict[str, Any]], qs: Sequence[str],
         measures: Optional[Dict[str, Dict[str, Any]]] = None, mids: Sequence[str] = ()) -> List[str]:
    """The table lines (M9 task 2): for the latest quarter one table, a column per KPI with its change on the quarter before, the company
    measures asked, and the filing each KPI cell came from; for several quarters a table per KPI, a column per quarter, the change over the
    quarters shown, and each quarter's filing. Pure: tested."""
    name = lambda k: (defs.get(k) or {}).get("name") or k            # noqa: E731
    cell = lambda c: c["valueText"] if _filed(c) else _blank(c or {})   # noqa: E731
    out: List[str] = []
    if len(qs) == 1:
        head = ["Company"]
        for k in kpis:
            head += [f"{name(k)}, {qs[0]}", f"Change on {_prior_label(rows, k) or 'the quarter before'}"]
        ends = {m.get("period_end") for m in (measures or {}).values() if m and m.get("period_end")}
        latest = max(ends) if ends else None
        for m in mids:
            if m == "net_profit":
                head += [f"Net profit, {quarter_label(latest) if latest else 'latest quarter'} {RESULTS_SRC}", "Change on a year earlier"]
            else:
                head.append(MEASURE_HEAD[m])
        head += [f"{name(kpis[0])} filed in" if len(kpis) == 1 else "Filed in"]
        out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for r in rows:
            cells = [str(r.get("name") or r["symbol"])]
            cites = []
            for k in kpis:
                got = ((r.get("kpis") or {}).get(k) or [])
                new = got[0] if got else None
                old = got[1] if len(got) > 1 else None
                cells += [cell(new), _change(new, old) if _filed(new) and _filed(old) else no_change(new, old)]
                where = KC.cite(new) if _filed(new) else kept_in(new)
                if where:
                    cites.append(where if len(kpis) == 1 else f"{name(k)}: {where}")
            m = (measures or {}).get(r["symbol"]) or {}
            for mid in mids:
                if mid == "net_profit":
                    np_, yoy, end = m.get("net_profit"), m.get("net_profit_yoy"), m.get("period_end")
                    other = f" ({quarter_label(end)})" if np_ is not None and end and latest and end != latest else ""
                    cells.append(_rupees_cr(np_) + other if np_ is not None else "not in FinLit's company report")
                    cells.append((f"up {yoy:.1f}%" if yoy >= 0 else f"down {abs(yoy):.1f}%") if np_ is not None and yoy is not None
                                 else "not worked out (a loss in one of the two quarters, or not held)")
                else:
                    cells.append(f"{m['roe']:.1f}%" if m.get("roe") is not None else "not in FinLit's company report")
            cells.append("; ".join(cites) or "no filing kept")
            out.append("| " + " | ".join(cells) + " |")
        return out
    for k in kpis:
        out += [f"{name(k)}:", "| Company | " + " | ".join(qs) + f" | Change since {qs[-1]} | Filed in |", "|---|" + "---|" * (len(qs) + 2)]
        for r in rows:
            got = ((r.get("kpis") or {}).get(k) or [])[:len(qs)]
            got += [{"quarter": q, "reason": "no_document"} for q in qs[len(got):]]
            filed = [c for c in got if _filed(c)]
            if len(filed) >= 2:
                ch = _change(filed[0], filed[-1]) + (f" (since {filed[-1]['quarter']})" if filed[-1]["quarter"] != qs[-1] else "")
            else:                      # whose blank it is: not read yet, not found by FinLit's reader, or no filing kept
                blanks = [c for c in got if not _filed(c)]
                ch = ("not worked out (quarters not read yet)" if any(_unread(c) for c in blanks) else
                      "not worked out (quarters not found in their filings)" if any(_not_found(c) for c in blanks) else
                      "not worked out (fewer than two quarters filed)")
            cites: List[str] = []
            kind = None
            for c in filed:
                d = KC.cite(c)
                k0 = (c.get("document") or {}).get("kind")
                cites.append((d if k0 != kind else d.split(", filed ", 1)[-1]) + f" ({c['quarter']})")
                kind = k0
            if not cites:              # nothing filed: the newest filing FinLit keeps and looked in, never "no filing kept" when it keeps one
                cites = [x for x in (kept_in(c) for c in got) if x][:1]
            out.append(f"| {r.get('name') or r['symbol']} | " + " | ".join(cell(c) for c in got) + f" | {ch} | " + ("; ".join(cites) or "no filing kept")
                       + " |")
    return out


def _prior_label(rows: Sequence[Dict[str, Any]], k: str) -> Optional[str]:
    for r in rows:
        got = (r.get("kpis") or {}).get(k) or []
        if len(got) > 1 and got[1].get("quarter"):
            return str(got[1]["quarter"])
    return None


def table_card(block: Dict[str, Any], kpis: Sequence[str], n_quarters: int, order: Tuple[str, Optional[int]], label: str,
               caps: Optional[Dict[str, float]] = None, named: Optional[Sequence[str]] = None, side: bool = False,
               measures: Optional[Dict[str, Dict[str, Any]]] = None, mids: Sequence[str] = ()) -> Optional[Dict[str, Any]]:
    """The card from an industry block (service.industry_table) for the KPIs asked, or None when fewer than two companies have a filed newest
    figure for every KPI, or when a company measure asked (`mids`, the latest quarter only) is held for fewer than two of them (no half card).
    `measures`: by symbol, from measures_of. `order`: from order_asked; `caps`: market value by symbol (for "largest"); `named`: the symbols named, in order;
    `side`: a KPI not comparable across companies, side by side for the named companies, each cell with its basis and the filing's words, never
    ranked (M6-04). Pure: tested."""
    rows = list(block.get("companies") or [])
    defs = {k["id"]: k for k in block.get("kpis") or []}
    qs = [q["quarter"] for q in block.get("quarters") or []][:max(1, min(n_quarters, 5))]
    if not rows or not qs or not kpis:
        return None
    first = kpis[0]
    how, n = order
    note = ""
    if named:
        rows = sorted([r for r in rows if r["symbol"] in named], key=lambda r: list(named).index(r["symbol"]))
    if how == "size":
        rows = sorted([r for r in rows if (caps or {}).get(r["symbol"])], key=lambda r: -float((caps or {})[r["symbol"]]))[:n or DEFAULT_GROUP]
        note = f"the {len(rows)} largest by market value (FinLit's nightly listing quotes)"
    elif how in ("high", "low"):
        with_value = [r for r in rows if _newest(r, first) is not None]
        rows = sorted(with_value, key=lambda r: _newest(r, first) or 0.0, reverse=(how == "high"))[:n or (len(rows) if named else DEFAULT_GROUP)]
        name0 = (defs.get(first) or {}).get("name") or first
        note = f"{'highest' if how == 'high' else 'lowest'} first by {name0}, {qs[0]}"
    elif not named:
        rows = sorted([r for r in rows if (caps or {}).get(r["symbol"])], key=lambda r: -float((caps or {})[r["symbol"]]))[:DEFAULT_GROUP]
        note = f"the {len(rows)} largest by market value (FinLit's nightly listing quotes)"
    rows = rows[:MOST_COMPANIES]
    mids = list(mids) if len(qs) == 1 and not side else []
    for m in mids:
        if sum(1 for r in rows if ((measures or {}).get(r["symbol"]) or {}).get(m) is not None) < 2:
            return None
    # Row 24 of the owner's 35 (the coordinator, 27 Dec 2026): companies chosen by size, with the company measures asked held, keep their table
    # when a KPI is filed by fewer than two of them (the live registry holds one gross NPA among the five largest private banks): each blank
    # cell gives its reason. Companies chosen by the KPI itself, or with no company measure beside it, still need two filed figures.
    by_size = how == "size" or (how == "named" and not named)
    for k in kpis:
        if sum(1 for r in rows if _newest(r, k) is not None) < 2 and not (by_size and mids):
            return None
    names = " and ".join((defs.get(k) or {}).get("name") or k for k in kpis)
    span = qs[0] if len(qs) == 1 else f"{qs[0]} back to {qs[-1]}"
    if mids and not side:                  # row 24 (the coordinator, 27 Dec 2026): the answer first, a light table, the sources under it
        lines = light_table(rows, kpis, defs, qs, measures or {}, mids, label, how == "size" or (how == "named" and not named))
        pages = [{"to": f"/stocks/{r['symbol']}", "label": f"{r['symbol']} company report"} for r in rows[:3]]
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
        return {"kind": "kpi_table", "text": "\n".join(lines), "pages": pages, "sources": ["search_documents"], "shared": False,
                "subject": {"kind": "sector", "id": slug[:80]}}
    if not side:
        every = [(defs.get(k) or {}).get("name") or k for k in kpis] + [{"net_profit": "net profit", "roe": "ROE"}[m] for m in mids]
        names = ", ".join(every[:-1]) + f" and {every[-1]}" if len(every) > 1 else every[0]
        lines = [f"{names} of {label}" + (f", {note}" if note else "") + f" ({span}): each company's own figures, copied from its filings "
                 f"(FinLit KPI registry)" + (", and from its FinLit company report" if mids else "") + ":"] + grid(rows, kpis, defs, qs, measures, mids)
    elif side:
        lines = [f"{names} of {label}, each on its own basis, not ranked" + (f", {note}" if note else "") + f" ({span}): each company's own "
                 f"figure as it prints it, copied from its "
                 f"filings (FinLit KPI registry):"]
    else:
        lines = [f"{names} of {label}" + (f", {note}" if note else "") + f" ({span}): each company's own figures, copied from its filings "
                 f"(FinLit KPI registry):"]
    for r in rows if side else []:
        for k in kpis:
            klabel = (defs.get(k) or {}).get("name") or k
            parts = []
            for c in ((r.get("kpis") or {}).get(k) or [])[:len(qs)]:
                if c.get("status") == "filed" and c.get("value") is not None and c.get("valueText") and side:
                    basis = f" ({c['basis']})" if c.get("basis") else ""
                    words = f", “{str(c['quote']).strip()}”" if str(c.get("quote") or "").strip() else ""
                    parts.append(f"{c['quarter']} {c['valueText']}{basis}{words} [{KC.cite(c)}]")
                elif c.get("status") == "filed" and c.get("value") is not None and c.get("valueText"):
                    parts.append(f"{c['quarter']} {c['valueText']} [{KC.cite(c)}]")
                else:
                    parts.append(f"{c.get('quarter')}: {_blank(c)} [FinLit KPI registry]")
            lines.append(f"- {r.get('name') or r['symbol']}, {klabel}: " + "; ".join(parts))
    for k in kpis:
        d = (defs.get(k) or {}).get("definition")
        if d:
            lines.append(f"- What {(defs.get(k) or {}).get('name') or k} measures: {d} [FinLit KPI registry]")
        if side and (defs.get(k) or {}).get("comparableAcrossCompanies") is False:
            kname = (defs.get(k) or {}).get("name") or k
            lines.append(f"- Not ranked: each company prints {kname} on its own basis. {(defs.get(k) or {}).get('howRead') or ''}".rstrip()
                         + f" [FinLit KPI registry: {kname}]")
    pages = [{"to": f"/stocks/{r['symbol']}", "label": f"{r['symbol']} company report"} for r in rows[:3]]
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    return {"kind": "kpi_table", "text": "\n".join(lines), "pages": pages, "sources": ["search_documents"], "shared": False,
            "subject": {"kind": "sector", "id": slug[:80]}}


def in_order_named(question: str, syms: Sequence[str], names: List[Tuple[str, str, bool]]) -> List[str]:
    """The companies in the order the question names them (companies.find gives them in its index's order). Pure: tested."""
    q = f" {KC.norm(question)} "

    def at(sym: str) -> int:
        keys = {k for k, s, _ in names if s == sym} | {a for a, s in C.ALIASES.items() if s == sym} | {sym.lower()}
        hits = [q.find(f" {KC.norm(k)} ") for k in keys if KC.norm(k) and q.find(f" {KC.norm(k)} ") >= 0]
        return min(hits) if hits else len(q)
    return sorted(syms, key=at)


def _without(question: str, syms: Sequence[str], names: List[Tuple[str, str, bool]]) -> str:
    q = norm(question)
    for s in syms:
        q = norm(KC._without_names(q, s, names))
    return q


async def kpi_table_card(conn: Any, question: str, names: List[Tuple[str, str, bool]], symbols: set,
                         today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The table card for a question naming two to six companies of one registry industry, or an NSE group; None otherwise (one company: the
    company KPI card; a KPI not comparable, a measure the registry does not hold, or fewer than two companies with a filed figure)."""
    if not asks_table(question):
        return None
    from ..kpireg import registry as R
    from ..kpireg import service as KS
    named = in_order_named(question, C.find(question, names, symbols, limit=MOST_COMPANIES + 1), names)
    grp = group_of(question) if len(named) < 2 else None
    if len(named) > MOST_COMPANIES or (len(named) < 2 and grp is None):
        return None
    if grp is not None:
        level, nse, label, _ = grp
        ind = next((i for i in R.INDUSTRIES if (level, nse) in i.levels), None)
        if ind is None:
            return None
        scope = ind.levels[0] if level == "industry" else (level, nse)
        syms: Optional[List[str]] = None
    else:
        cls = await conn.fetch("SELECT symbol, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", list(named))
        inds = {R.for_classification(c["industry"], c["basic_industry"]) for c in cls}
        if len(cls) != len(named) or len(inds) != 1 or None in inds:
            return None                         # every company classified, all in one registry industry
        ind = inds.pop()
        scope, syms, label = ind.levels[0], list(named), "these companies"
    rest = _without(question, named, names)
    kpis = KC.kpis_asked(rest, ind.kpi_ids, rest)
    three = KC.kpis_asked(rest, ind.kpi_ids, rest, most=3)
    if three and all(not k.comparable for k in ind.kpis if k.id in three):
        kpis = three                            # M6-11: up to three KPIs side by side, each on its own basis
    side = any(not k.comparable for k in ind.kpis if k.id in kpis)
    if not kpis or (side and not side_by_side_ok(question, len(named), grp is not None)):
        return None
    mids = measures_asked(rest) if not side and quarters_asked(question) == 1 else []
    if leftover(question, kpis, rest, measures=mids):
        return None                             # a word the table does not answer (a measure FinLit does not hold): the written answer
    block = await KS.industry_table(conn, ind, scope[0], scope[1], today, symbols=syms)
    if mids:
        kpis, mids = split_dual(kpis, mids, block.get("companies") or [])
    order = ("size", top_of_group(question)) if side and grp is not None else order_asked(question)
    caps: Dict[str, float] = {}
    if grp is not None:
        got = [r["symbol"] for r in block.get("companies") or []]
        caps = {r["symbol"]: float(r["market_cap"]) for r in await conn.fetch(
            "SELECT symbol, market_cap FROM listing_quotes WHERE symbol = ANY($1::text[]) AND market_cap IS NOT NULL", got)}
    measures: Dict[str, Dict[str, Any]] = {}
    if mids:                                    # M9 task 2: the company report's latest quarter and ROE (the scores table, as the results page)
        got = [r["symbol"] for r in block.get("companies") or []]
        for r in await conn.fetch(
                "SELECT DISTINCT ON (symbol) symbol, roe, (metrics->>'q_net_profit')::float8 AS np, (metrics->>'q_profit_yoy')::float8 AS yoy, "
                "(metrics->>'q_period_end')::float8 AS qend FROM scores WHERE model = 'v1' AND symbol = ANY($1::text[]) "
                "ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC", got):
            m = measures_of(dict(r))
            if m:
                measures[r["symbol"]] = m
    return table_card(block, kpis, quarters_asked(question), order, label, caps, named if grp is None else None, side=side, measures=measures,
                      mids=mids)


# ------------------------------------------------------------------------------------------------ the N largest of any kind (row 24, general)
# The coordinator (27 Dec 2026, row 24 of the owner's 35): "the N largest companies of a kind on these measures" is an ordinary question, for
# any industry. With no KPI asked, or an industry the registry does not cover: the group's members (FinLit's NSE classification), the N largest
# by market value (the nightly listing quotes, with their date), and the company measures asked from each one's FinLit company report.
COMPANY_WORDS = r"(?:companies|company|makers|manufacturers|producers|firms|stocks|shares|players)"
_GROUP_PHRASE = re.compile(r"\b((?:[a-z&]+ ){0,2}[a-z&]+) " + COMPANY_WORDS + r"\b")
_NAME_STOP = {"&", "and", "of", "other", "products", "product", "the", "-", "/", "allied", "services"}


def _stem(w: str) -> str:
    w = w.lower().strip(".,/-")
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def _name_stems(name: str) -> set:
    return {_stem(w) for w in re.split(r"[\s/,-]+", name) if w and w.lower() not in _NAME_STOP}


def any_group(question: str) -> Optional[Tuple[str, str, str, Tuple[int, int]]]:
    """(level, NSE name, label, span): a group kpitable already knows, else an NSE basic industry or industry the question names before a word
    for companies ("paint companies" -> Paints), only when exactly one name matches (never a guess between Iron & Steel and Iron & Steel
    Products). Pure: tested."""
    known = group_of(question)
    if known is not None:
        return known
    from .. import taxonomy
    q = norm(question)
    idx = taxonomy.levels_index()
    for m in _GROUP_PHRASE.finditer(q):
        words = [w for w in m.group(1).split() if w not in ALLOWED or w in ("it",)]
        if not words:
            continue
        want = {_stem(w) for w in words}
        for level, key, rows in (("basic_industry", "basic_industry", idx["basic_industries"]), ("industry", "industry", idx["industries"])):
            hits = {r[key] for r in rows if want and want <= _name_stems(r[key])}
            if len(hits) == 1:
                name = hits.pop()
                return level, name, f"{' '.join(words)} {m.group(0).rsplit(' ', 1)[-1]}", m.span()
            if len(hits) > 1:
                return None
    return None


def asks_largest(question: str) -> bool:
    """The N largest of a group on company measures, with no KPI word and nothing else asked. Pure: tested."""
    q = norm(question)
    bare = q
    for _, rx in MEASURES:                   # ROE is a bank KPI word too: a company measure asked is not a KPI asked
        bare = rx.sub(" ", bare)
    if not q or len(question) > 200 or OTHER.search(q) or KC.ANY.search(bare) or not (SIZE.search(q) or top_of_group(question)):
        return False
    grp = any_group(question)
    mids = measures_asked(q)
    if grp is None or not mids:
        return False
    rest = q[:grp[3][0]] + " " + q[grp[3][1]:]
    for k, rx in MEASURES:
        rest = rx.sub(" ", rest)
    return not [w for w in rest.split() if w not in ALLOWED and w not in ("by", "with", "their", "on")]


def _cap_text(v: float) -> str:
    from ..report_format import fmt_unit
    return fmt_unit(float(v), "Cr")


async def largest_card(conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """The table for asks_largest, or None (no group, fewer than two companies with a market value, or a measure asked held for fewer than two)."""
    if conn is None or not asks_largest(question):
        return None
    level, nse, label, _ = any_group(question)          # type: ignore[misc]
    q = norm(question)
    mids = measures_asked(q)
    n = (order_asked(question)[1] if order_asked(question)[0] == "size" else None) or top_of_group(question) or DEFAULT_GROUP
    n = max(2, min(int(n), MOST_COMPANIES))
    col = "basic_industry" if level == "basic_industry" else "industry"
    members = await conn.fetch(f"SELECT c.symbol, coalesce(co.name, c.symbol) AS name FROM company_classification c "      # nosec B608 - column from a fixed pair
                               f"LEFT JOIN companies co ON co.symbol = c.symbol WHERE c.{col} = $1", nse)
    name_of = {r["symbol"]: r["name"] for r in members}
    if len(name_of) < 2:
        return None
    caps = {r["symbol"]: (float(r["market_cap"]), r.get("updated_at")) for r in await conn.fetch(
        "SELECT symbol, market_cap, updated_at FROM listing_quotes WHERE symbol = ANY($1::text[]) AND market_cap IS NOT NULL", list(name_of))}
    top = sorted(caps, key=lambda s: -caps[s][0])[:n]
    if len(top) < 2:
        return None
    measures: Dict[str, Dict[str, Any]] = {}
    for r in await conn.fetch(
            "SELECT DISTINCT ON (symbol) symbol, roe, (metrics->>'q_net_profit')::float8 AS np, (metrics->>'q_profit_yoy')::float8 AS yoy, "
            "(metrics->>'q_period_end')::float8 AS qend FROM scores WHERE model = 'v1' AND symbol = ANY($1::text[]) "
            "ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC", top):
        m = measures_of(dict(r))
        if m:
            measures[r["symbol"]] = m
    for m in mids:
        if sum(1 for s in top if (measures.get(s) or {}).get(m) is not None) < 2:
            return None
    ends = {m.get("period_end") for m in measures.values() if m.get("period_end")}
    latest = max(ends) if ends else None
    when = max((caps[s][1] for s in top if caps[s][1] is not None), default=None)
    day = KC._when(when.date().isoformat() if hasattr(when, "date") else when) if when else ""
    head = ["Company", "Market value"]
    for m in mids:
        head += ["Net profit", "Change on a year"] if m == "net_profit" else ["ROE"]
    level_word = "basic industry" if level == "basic_industry" else "industry"
    # the answer first (the coordinator's read of #2784, point 5), as light_table opens; the caption goes under the table
    one = first_line([{"symbol": s, "name": name_of.get(s) or s} for s in top], measures, mids, label, True, latest)
    lines = ([one] if one else []) + ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for s in top:
        m = measures.get(s) or {}
        cells = [str(name_of.get(s) or s), _cap_text(caps[s][0])]
        for mid in mids:
            if mid == "net_profit":
                np_, yoy, end = m.get("net_profit"), m.get("net_profit_yoy"), m.get("period_end")
                other = f" ({quarter_label(end)})" if np_ is not None and end and latest and end != latest else ""
                cells.append(_rupees_cr(np_) + other if np_ is not None else "not in FinLit's company report")
                cells.append((f"up {yoy:.1f}%" if yoy >= 0 else f"down {abs(yoy):.1f}%") if np_ is not None and yoy is not None
                             else "not worked out (a loss in one of the two quarters, or not held)")
            else:
                cells.append(f"{m['roe']:.1f}%" if m.get("roe") is not None else "not in FinLit's company report")
        lines.append("| " + " | ".join(cells) + " |")
    what = (["net profit: the " + _month_quarter(latest) + ", and its change on the same quarter a year earlier"] if "net_profit" in mids else []) + \
        (["ROE: return on equity"] if "roe" in mids else [])
    lines.append(f"The {len(top)} largest {label} (NSE {level_word}: {nse}) by market value (FinLit's nightly listing quotes"
                 + (f", {day}" if day else "") + "); " + "; ".join(what) + ". [FinLit company report, results and ratios]")
    pages = [{"to": f"/stocks/{s}", "label": f"{s} company report"} for s in top[:3]]
    slug = re.sub(r"[^a-z0-9]+", "-", nse.lower()).strip("-")
    return {"kind": "largest", "text": "\n".join(lines), "pages": pages, "sources": ["get_ratios", "get_financials"], "shared": False,
            "subject": {"kind": "sector", "id": slug[:80]}}


NUMBER_WORD = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _month_quarter(d: Optional[date]) -> str:
    return f"{d:%b %Y} quarter" if d else "latest quarter"


def _and(items: Sequence[str]) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


def first_line(rows: Sequence[Dict[str, Any]], measures: Dict[str, Dict[str, Any]], mids: Sequence[str], label: str, by_size: bool,
               latest: Optional[date]) -> Optional[str]:
    """The answer first (row 24, the coordinator's words): who earned the most, whose profit grew fastest, who earns the most on its
    shareholders' money, each over the companies with a figure only ("of the four with a figure"), never over a blank. Pure: tested."""
    n = len(rows)
    head = f"Of the {NUMBER_WORD.get(n, n)} largest {label} by market value" if by_size else f"Of these {NUMBER_WORD.get(n, n)} {label}"
    nm = lambda r: str(r.get("name") or r["symbol"]).replace(" Ltd", "").replace(" Limited", "")     # noqa: E731

    def over(vals: Sequence[Any]) -> str:
        k = len(vals)
        return "" if k == n else f", of the {NUMBER_WORD.get(k, k)} with a figure"
    clauses: List[str] = []
    most_sym = None
    if "net_profit" in mids:
        got = [r for r in rows if (measures.get(r["symbol"]) or {}).get("net_profit") is not None
               and (measures.get(r["symbol"]) or {}).get("period_end") == latest]
        if len(got) >= 2:
            top = max(got, key=lambda r: measures[r["symbol"]]["net_profit"])
            most_sym = top["symbol"]
            clauses.append(f"{nm(top)} earned the most in the {_month_quarter(latest)} "
                           f"({_rupees_cr(measures[top['symbol']]['net_profit']).replace(' Cr', ' crore')}{over(got)})")
        grew = [r for r in got if (measures.get(r["symbol"]) or {}).get("net_profit_yoy") is not None]
        if len(grew) >= 2:
            fast = max(grew, key=lambda r: measures[r["symbol"]]["net_profit_yoy"])
            y = measures[fast["symbol"]]["net_profit_yoy"]
            who = "its" if fast["symbol"] == most_sym else f"{nm(fast)}'s"         # never the same name twice in one sentence
            clauses.append(f"{who} profit grew fastest ({y:.1f}%{over(grew)})" if y > 0 else f"{who} profit fell least ({y:.1f}%{over(grew)})")
    roe_part = None
    if "roe" in mids:
        got = [r for r in rows if (measures.get(r["symbol"]) or {}).get("roe") is not None]
        if len(got) >= 2:
            top = max(got, key=lambda r: measures[r["symbol"]]["roe"])
            roe_part = f"{nm(top)} earns the most on its shareholders' money (ROE {measures[top['symbol']]['roe']:.1f}%{over(got)})"
    if not clauses and not roe_part:
        return None
    body = " and ".join(clauses)
    return f"{head}, " + (f"{body}; {roe_part}" if body and roe_part else body or roe_part) + "."


def light_table(rows: Sequence[Dict[str, Any]], kpis: Sequence[str], defs: Dict[str, Dict[str, Any]], qs: Sequence[str],
                measures: Dict[str, Dict[str, Any]], mids: Sequence[str], label: str, by_size: bool) -> List[str]:
    """Row 24's answer (the coordinator, 27 Dec 2026): the first line from the figures held, then a table with short heads (Company, Net
    profit, Change on a year, ROE, then each KPI), sorted as chosen (by market value), the sources under it; a KPI cell FinLit could not read
    says "not read yet" and ONE line below names whose filings hold the figure. Pure: tested."""
    name = lambda k: (defs.get(k) or {}).get("name") or k            # noqa: E731
    nm = lambda r: str(r.get("name") or r["symbol"])                 # noqa: E731
    ends = {m.get("period_end") for m in measures.values() if m and m.get("period_end")}
    latest = max(ends) if ends else None
    out: List[str] = []
    one = first_line(rows, measures, mids, label, by_size, latest)
    if one:
        out.append(one)
    head = ["Company"] + [{"net_profit": "Net profit", "roe": "ROE"}[m] if m == "roe" else "Net profit" for m in mids if m in ("net_profit", "roe")]
    if "net_profit" in mids:
        head.insert(head.index("Net profit") + 1, "Change on a year")
    head += [name(k) for k in kpis]
    out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    unread: Dict[Tuple[str, str], List[str]] = {}
    other: List[str] = []
    none_kept: List[str] = []
    filed_from: List[str] = []
    for r in rows:
        m = measures.get(r["symbol"]) or {}
        cells = [nm(r)]
        for mid in mids:
            if mid == "net_profit":
                np_, yoy, end = m.get("net_profit"), m.get("net_profit_yoy"), m.get("period_end")
                elsewhere = f" ({_month_quarter(end).replace(' quarter', '')})" if np_ is not None and end and latest and end != latest else ""
                cells.append(_rupees_cr(np_) + elsewhere if np_ is not None else "not held")
                cells.append((f"up {yoy:.1f}%" if yoy >= 0 else f"down {abs(yoy):.1f}%") if np_ is not None and yoy is not None else "not worked out")
            elif mid == "roe":
                cells.append(f"{m['roe']:.1f}%" if m.get("roe") is not None else "not held")
        for k in kpis:
            got = ((r.get("kpis") or {}).get(k) or [])
            c = got[0] if got else None
            if _filed(c):
                cells.append(str(c["valueText"]))
                filed_from.append((nm(r).replace(" Ltd", ""), c))
            elif c and (_not_found(c) or _unread(c)) and (c.get("document") or {}).get("kind"):
                # decided by the reason code alone (the coordinator, #2784 point 6): FinLit's reader found nothing, or has not read the filing
                cells.append("not read yet" if _unread(c) else "not found yet")
                d = c.get("document") or {}
                required = bool((defs.get(k) or {}).get("requiredByFormat"))
                unread.setdefault((k, "unread" if _unread(c) else "required" if required else "not found", str(d.get("kind") or "filing").lower(),
                                   KC._when(d.get("filed")) or ""), []).append(nm(r).replace(" Ltd", ""))
            else:
                cells.append(_blank(c or {}))
                if c and str(c.get("reason") or "") == "no_document":
                    none_kept.append(nm(r).replace(" Ltd", ""))
                elif c and c.get("why"):
                    other.append(f"{nm(r)}: {' '.join(str(c['why']).split())}")
        out.append("| " + " | ".join(cells) + " |")
    if "net_profit" in mids or "roe" in mids:
        parts = []
        if "net_profit" in mids:
            parts.append(f"Net profit: the {_month_quarter(latest)}, and its change on the same quarter a year earlier")
        if "roe" in mids:
            parts.append("ROE: return on equity")
        out.append("; ".join(parts) + ". [FinLit company report, results and ratios]")
    if filed_from:
        kinds = {str((c.get("document") or {}).get("kind") or "filing") for _, c in filed_from}
        one_kind = kinds.pop().lower() if len(kinds) == 1 else None

        def where(c: Dict[str, Any]) -> str:
            d = c.get("document") or {}
            bits = ([] if one_kind else [str(d.get("kind") or "filing")]) + [f"filed {KC._when(d.get('filed'))}" if d.get("filed") else ""]
            bits += [f"p.{d['page']}"] if d.get("page") else []
            return ", ".join(b for b in bits if b)
        out.append(f"{_and([name(k) for k in kpis])}, {qs[0]}: copied from each company's {one_kind or 'filing'}: "
                   + "; ".join(f"{who} ({where(c)})" for who, c in filed_from) + ". [FinLit KPI registry]")
    for (k, why, kind, when), who in unread.items():
        whose, many = _and(who), len(who) > 1
        docs = f"{whose}'s {kind}{'s' if many else ''}" + (f" of {when}" if when else "")
        if why == "required":            # a rule makes the company print it there: the filing holds it, FinLit hasn't read it
            out.append(f"{docs} hold{'' if many else 's'} the {name(k)}, which the filing's format requires; FinLit hasn't read "
                       f"{'them' if many else 'it'} there yet. [FinLit KPI registry]")
        elif why == "unread":
            out.append(f"FinLit hasn't read {docs} yet. [FinLit KPI registry]")
        else:
            out.append(f"FinLit hasn't found the {name(k)} in {docs}. [FinLit KPI registry]")
    if none_kept:
        out.append(f"FinLit keeps no {qs[0]} filing for {_and(none_kept)} yet. [FinLit KPI registry]")
    out += [f"- {x} [FinLit KPI registry]" for x in other]
    for k in kpis:
        d = (defs.get(k) or {}).get("definition")
        if d:
            out.append(f"- What {name(k)} measures: {d} [FinLit KPI registry]")
    return out
