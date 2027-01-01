"""Task #961, fix 3: the questions FinLit AI suggests fit the kind of business, and a bank's four are answered from its own filings.

Found on 1 January 2027: the panel suggested "operating profit (EBITDA)" and "net debt or net cash" for HDFC Bank. It took the first five
questions of one list for every company, and no page told it the company was a bank. Neither measure fits a bank: borrowing and lending is its
business.

The kind of business is the one FinLit Prism already keeps with each company's report (eight kinds); there is no second list here. The kind
itself stays on the server: the page gets only the questions.

  bank                       the four bank questions, when FinLit keeps filings of the bank to answer from
  lender, insurer            the usual questions less those on EBITDA, EV/EBITDA, net debt and debt-to-equity
  the five other kinds       the usual questions, as before
  no kind kept               general questions on sales, profit and the latest quarter's filing

Each bank question is answered by rules from the filings (ask/secondread.py), with the document, page and date, for the latest quarter, the
quarter before and the same quarter a year before; or with the one line that says it was not found and what was read.
"""
from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

BANK, LENDER, INSURER = "BANK", "NBFC", "INSURANCE"            # the names prism_reports keeps (rating.group)

# (id, the brief's words, what the question is matched by, the measures its answer gives)
BANK_QUESTIONS: Tuple[Tuple[str, str, str, Tuple[str, ...]], ...] = (
    ("B.margin", "What is {company}’s net interest margin, and how has it moved?", r"what is (.+?)s net interest margin and how has it moved", ("nim",)),
    ("B.badloans", "Are {company}’s bad loans rising or falling?", r"are (.+?)s bad loans (?:rising or falling|falling or rising)", ("gnpa", "nnpa")),
    ("B.deposits", "How fast are {company}’s deposits growing?", r"how fast are (.+?)s deposits growing", ()),
    ("B.capital", "How strong is {company}’s capital ratio?", r"how strong (?:is|are) (.+?)s capital ratios?", ("car", "cet1")),
)
# the questions of the listed bank (frontend content/questionSuggestions.json) on a measure that does not fit a bank, a lender or an insurer
UNFIT = re.compile(r"\bebitda\b|\bnet debt\b|\bdebt[- ]to[- ]equity\b", re.I)
GENERAL = (("C.2.1.2", "What is {company}’s YoY and QoQ revenue growth in the latest quarter?"),
           ("C.2.Q7", "What are {company}’s 3-year and 5-year profit CAGRs?"),
           ("F.latest", "What did {company} report in its latest results filing?"))
NAMES = {"nim": "Net interest margin", "gnpa": "Gross NPA", "nnpa": "Net NPA", "car": "Total capital ratio (CRAR)", "cet1": "CET1 capital ratio"}
MEANS = {"B.margin": "Net interest margin is the interest a bank earns less the interest it pays, as a share of the money it has lent or invested.",
         "B.badloans": "Gross NPA is the share of loans not being repaid on time; net NPA is what is left of them after the money the bank has set aside.",
         "B.deposits": "Deposits are the money customers keep with the bank, and the main source of what it lends.",
         "B.capital": "A capital ratio is the bank's own money as a share of its loans and other assets, each counted by how risky it is. The total ratio (CRAR) counts every kind of capital; "
                      "CET1 counts only the core part, mostly shareholders' money."}
LTD = re.compile(r"\s+(?:ltd|limited)\.?$", re.I)


def asked(question: str) -> Optional[str]:
    """Which bank question this is ("B.margin"), however its apostrophe and case are typed, or None. Pure: tested."""
    q = re.sub(r"[’'`]", "", (question or "").lower())
    q = " ".join(re.sub(r"[?,.]", " ", q).split())
    return next((i for i, _, rx, _ in BANK_QUESTIONS if re.fullmatch(rx, q)), None)


def set_for(kind: Optional[str], documents: bool) -> str:
    """"bank", "no-ebitda", "usual" or "general": the set of questions for a kind of business. Pure: tested."""
    if kind == BANK:
        return "bank" if documents else "no-ebitda"
    if kind in (LENDER, INSURER):
        return "no-ebitda"
    return "usual" if kind else "general"


async def kind_of(conn: Any, symbol: str) -> Optional[str]:
    """The kind of business kept with the company's newest Prism report, or None. Server only."""
    got = await conn.fetchval("SELECT report->'rating'->>'group' FROM prism_reports WHERE symbol = $1 AND report->'rating'->>'group' IS NOT NULL "
                              "ORDER BY generated_at DESC LIMIT 1", symbol)
    return str(got) if got else None


async def suggestions(conn: Any, symbol: str) -> Dict[str, Any]:
    """What the panel shows for a company: {set, questions}. `questions` is None when the page's own list is used (less the unfit ones for
    "no-ebitda"). A question on a filing is offered only when FinLit keeps one of the company's filings."""
    from .secondread import KINDS
    kind = await kind_of(conn, symbol)
    docs = bool(await conn.fetchval("SELECT 1 FROM document_pages WHERE symbol = $1 AND kind = ANY($2::text[]) LIMIT 1", symbol, list(KINDS[:2])))
    which = set_for(kind, docs)
    name = LTD.sub("", str(await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", symbol) or symbol))
    if which == "bank":
        return {"set": which, "questions": [{"id": i, "text": t.replace("{company}", name)} for i, t, _, _ in BANK_QUESTIONS]}
    if which == "general":
        return {"set": which, "questions": [{"id": i, "text": t.replace("{company}", symbol).replace("’", "'")} for i, t in GENERAL if docs or i != "F.latest"]}
    return {"set": which, "questions": None}


# ---------------------------------------------------------------------------------------------------- the answers
def _value(h: Any) -> float:
    from .secondread import _num
    return _num(h.figures[0])[0]


def _base(h: Any) -> str:
    """The base a figure is printed on, when another base would give another figure ("on total assets"). An NPA ratio has one base only. Pure."""
    b = str(h.figures[0].base)
    return "" if re.fullmatch(r"of (?:the )?(?:gross|net|total) advances", b) else b


def comparable(a: Any, b: Any) -> bool:
    """Two quarters' figures can be set side by side: on the same base, and not one of the group and the other of the bank alone. Pure: tested."""
    return _base(a) == _base(b) and (a.basis == b.basis or not a.basis or not b.basis)


def gap(a: Any, b: Any) -> Tuple[float, int]:
    """(latest less earlier, decimals) at the coarser of the two printed roundings: 18.9% against 19.57% is 0.7 lower, never 0.67. Pure: tested."""
    from .secondread import _num
    (x, dx, _), (y, dy, _) = _num(a.figures[0]), _num(b.figures[0])
    d = min(dx, dy)
    return round(round(x, d) - round(y, d), d), d


def moved_line(hits: Sequence[Any]) -> str:
    """How the latest figure stands against the quarter before and the year before, in plain words; "" with nothing to set it against. Pure: tested."""
    said = []
    for h in hits[1:]:
        if comparable(hits[0], h):
            d, n = gap(hits[0], h)
            said.append(f"the same as in {h.period}" if d == 0 else f"{abs(d):.{n}f} percentage points {'higher' if d > 0 else 'lower'} than in {h.period}")
    return " and ".join(said) or (f"{hits[0].move} (the filing's own words)" if hits[0].move else "")


def direction(hits: Mapping[str, Sequence[Any]]) -> str:
    """Whether bad loans rose or fell, said only for a quarter against which gross and net NPA (those found) moved the same way. Pure: tested."""
    ways: Dict[str, List[int]] = {}
    for m in ("gnpa", "nnpa"):
        for h in (hits.get(m) or [])[1:]:
            if comparable(hits[m][0], h):
                d = gap(hits[m][0], h)[0]
                ways.setdefault(h.period, []).append(0 if d == 0 else 1 if d > 0 else -1)
    same = [(p, w[0]) for p, w in ways.items() if len(set(w)) == 1]
    if not same:
        return ""
    word = {1: "higher than", -1: "lower than", 0: "the same as"}
    return f"bad loans, as a share of all loans, were {' and '.join(f'{word[w]} in {p}' for p, w in same)}"


def _said(h: Any) -> str:
    return " and ".join(f"{f.text}{' ' + f.base if f.base else ''}" for f in h.figures) + f" in {h.period}"


def measure_line(measure: str, hits: Sequence[Any]) -> str:
    """One line for a measure: its quarters, the latest first, each with the document and page it was copied from (the links under the answer
    open that page with the figure marked), then how it moved. Quarters read from the same words share one source. Pure: tested."""
    from .secondread import doc_name
    groups: List[List[Any]] = []
    for h in hits:
        if groups and (groups[-1][0].doc.get("link"), groups[-1][0].page, groups[-1][0].quote) == (h.doc.get("link"), h.page, h.quote):
            groups[-1].append(h)
        else:
            groups.append([h])
    out = []
    for g in groups:
        basis = f", {g[0].basis}" if g[0].basis else ""
        out.append(f"{', '.join(_said(h) for h in g[:-1])}{' and ' if len(g) > 1 else ''}{_said(g[-1])}{basis} [{doc_name(g[0].doc)}, p.{g[0].page}]")
    moved = moved_line(hits)
    return f"- {NAMES[measure]}: {'; '.join(out)}." + (f" That is {moved}." if moved else "")


def read(symbol: str, name: str, measures: Sequence[str], seasons: Sequence[Tuple[str, Sequence[Mapping[str, Any]]]]) -> Dict[str, List[Any]]:
    """{measure: [the latest quarter's figure, then the quarter before's and the year before's when found]}. Each season is (quarter, its
    documents), the latest first; an earlier quarter is read from the latest documents first, which set it beside today's figure, then from its
    own. A figure withdrawn by hand never comes back. Pure: tested."""
    from ..kpireg import service as KS
    from . import secondread as SR
    out: Dict[str, List[Any]] = {}
    for k in measures:
        m = SR.measure_of_kpi(k, NAMES[k], "%")
        if m is None:
            continue
        hits: List[Any] = []
        for i, (quarter, docs) in enumerate(seasons):
            got: List[Any] = []
            for d in ([seasons[0][1]] if i == 0 else [seasons[0][1], docs]):
                got = [h for h in SR.search(d, m, quarter, name)
                       if not any(KS._figure_withdrawn({"symbol": symbol, "kpi": k, "period_end": SR._end(h.period), "value": SR._num(f)[0]}) for f in h.figures)]
                if got:
                    break
            if i == 0 and not got:
                break
            hits += got[:1]
        out[k] = hits
    return out


def deposits_lines(name: str, docs: Sequence[Mapping[str, Any]]) -> Tuple[List[str], List[Dict[str, str]]]:
    """How fast the deposits grew, from the first document that prints it, with its page; ([], []) when none does. Pure: tested."""
    from . import secondread as SR
    for d in sorted(docs, key=lambda x: SR.RANK.get(str(x.get("kind")), 9)):
        found = SR.deposit_growth([str(p or "") for p in d.get("pages") or []], d.get("filed"), name)
        if not found:
            continue
        g = found[0]
        rest = next((x for x in found[1:] if x.over != g.over and x.what == g.what), None)
        lines, links = [], []
        for x in [g] + ([rest] if rest else []):
            lines.append(f"- {x.what[0].upper()}{x.what[1:]}: {x.percent} {'higher' if x.up else 'lower'} than {x.over} "
                         f"[{SR.doc_name(d)}, p.{x.page}]")
            links.append({"to": SR.page_link(d, x.page, x.percent), "label": f"{d.get('kind') or 'Filing'} p.{x.page}"[:80]})
        return lines, links
    return [], []


def answer(which: str, symbol: str, name: str, seasons: Sequence[Tuple[str, Sequence[Mapping[str, Any]]]]) -> Dict[str, Any]:
    """The card for a bank question from the kept documents: the answer, its sources, and what the measure is. Pure: tested."""
    from . import secondread as SR
    measures = next(m for i, _, _, m in BANK_QUESTIONS if i == which)
    latest, docs = seasons[0]
    body: List[str] = []
    links: List[Dict[str, str]] = []
    missing: List[Any] = []
    head = f"from its own filings for {latest}"
    if which == "B.deposits":
        body, links = deposits_lines(name, docs)
        if not body:
            body = [f"- Growth in total deposits: {SR.NOT_FOUND}"]
            missing = [SR.Measure("deposits", "Total deposits", "money", r"(?:total|aggregate|global|average|avg\.?) (?:total )?deposits?")]
    else:
        found = read(symbol, name, measures, seasons)
        if which == "B.badloans" and direction(found):
            head = f"in {latest}, {direction(found)}"
        for k in measures:
            hits = found.get(k) or []
            if hits:
                body.append(measure_line(k, hits))
                links += [x for x in SR.hit_links(hits) if x not in links]
                if which == "B.margin" and not moved_line(hits):
                    body.append("- How it moved: FinLit has not found an earlier quarter's figure on the same base, so no change is shown.")
            else:
                body.append(f"- {NAMES[k]}: {SR.NOT_FOUND}")
                missing.append(SR.measure_of_kpi(k, NAMES[k], "%"))
    lines = [f"{name} ({symbol}): {head}."] + body + [f"- What it measures: {MEANS[which]}"]
    if missing:
        said, more = SR.read_list(docs, missing)
        lines += ["Documents read:"] + said
        links += more
    return {"kind": "kpi", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{symbol}", "label": f"{symbol} company report"}] + links[:5],
            "sources": ["search_documents"], "shared": False, "subject": {"kind": "company", "id": symbol}}


async def card(conn: Any, question: str, names: Any, symbols: set, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The answer to one of the four bank questions, or None: another question, no bank named, or no filing kept of it."""
    which = asked(question)
    if which is None:
        return None
    from . import companies as C
    found = C.find(question, names, symbols, limit=2)
    page = (page_symbol or "").upper()
    sym = page if page and (page in found or not found) else found[0] if len(found) == 1 else None
    return await bank_card(conn, which, sym) if sym and await kind_of(conn, sym) == BANK else None


async def bank_card(conn: Any, which: str, sym: str) -> Optional[Dict[str, Any]]:
    """The card for one bank question from the filings FinLit keeps of the bank; None when it keeps none. The reading runs off the event loop."""
    from . import secondread as SR
    from ..kpireg.bank_results import _label_of
    from ..kpireg.deck_results import reports_on
    docs = await SR.documents(conn, sym)
    if not docs:
        return None
    latest = _label_of(reports_on(max(d["filed"] for d in docs if d.get("filed"))))
    seasons: List[Tuple[str, Sequence[Mapping[str, Any]]]] = [(latest, docs)]
    if which != "B.deposits":
        for n in (1, 4):
            q = SR.back(latest, n)
            end: Optional[date] = SR._end(q)
            seasons.append((q, await SR.documents(conn, sym, end, KINDS_BEFORE) if end else []))
    name = LTD.sub("", str(docs[0].get("company") or sym))
    return await asyncio.to_thread(answer, which, sym, name, seasons)


KINDS_BEFORE = ("Results filing", "Investor presentation")      # an earlier quarter's own documents: the two that print the ratios
