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
rank ranked ranking order ordered sort sorted first share shares revenue revenues get gets got clients client customers do does""".split())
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


def leftover(question: str, kpi_ids: Sequence[str], names_removed: str, group_span: Optional[Tuple[int, int]] = None) -> List[str]:
    """The words of the question not accounted for by the companies (already removed), the group, the KPIs asked and the table words: a
    measure FinLit does not hold shows here. Pure: tested."""
    q = f" {names_removed} "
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


_SHORT = {"due": "not due yet", "no_document": "no filing kept yet", "not_read": "filing not read yet", "not_printed": "not printed in the filing",
          "not_applicable": "not reported by this kind of company"}


def _blank(cell: Dict[str, Any]) -> str:
    return _SHORT.get(str(cell.get("reason") or ""), "not in FinLit's filings")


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


def table_card(block: Dict[str, Any], kpis: Sequence[str], n_quarters: int, order: Tuple[str, Optional[int]], label: str,
               caps: Optional[Dict[str, float]] = None, named: Optional[Sequence[str]] = None, side: bool = False) -> Optional[Dict[str, Any]]:
    """The card from an industry block (service.industry_table) for the KPIs asked, or None when fewer than two companies have a filed newest
    figure for every KPI. `order`: from order_asked; `caps`: market value by symbol (for "largest"); `named`: the symbols named, in order;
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
    for k in kpis:
        if sum(1 for r in rows if _newest(r, k) is not None) < 2:
            return None
    names = " and ".join((defs.get(k) or {}).get("name") or k for k in kpis)
    span = qs[0] if len(qs) == 1 else f"{qs[0]} back to {qs[-1]}"
    if side:
        lines = [f"{names} of {label}, each on its own basis, not ranked" + (f", {note}" if note else "") + f" ({span}): each company's own "
                 f"figure as it prints it, copied from its "
                 f"filings (FinLit KPI registry):"]
    else:
        lines = [f"{names} of {label}" + (f", {note}" if note else "") + f" ({span}): each company's own figures, copied from its filings "
                 f"(FinLit KPI registry):"]
    for r in rows:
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
    if leftover(question, kpis, rest):
        return None                             # a word the table does not answer (a measure FinLit does not hold): the written answer
    block = await KS.industry_table(conn, ind, scope[0], scope[1], today, symbols=syms)
    order = ("size", top_of_group(question)) if side and grp is not None else order_asked(question)
    caps: Dict[str, float] = {}
    if grp is not None:
        got = [r["symbol"] for r in block.get("companies") or []]
        caps = {r["symbol"]: float(r["market_cap"]) for r in await conn.fetch(
            "SELECT symbol, market_cap FROM listing_quotes WHERE symbol = ANY($1::text[]) AND market_cap IS NOT NULL", got)}
    return table_card(block, kpis, quarters_asked(question), order, label, caps, named if grp is None else None, side=side)
