"""Task #868 part 3 (FinLit AI, B3): a company's own KPI, from FinLit's KPI registry, answered by a no-model card.

"HDFC Bank's CASA ratio", "Infosys attrition", "UltraTech EBITDA per tonne": one company named, one or two KPIs of its industry asked, and nothing
else (no why, no comparison, no forecast). The card reads the registry's company block (finlit/kpireg/service.py company_table, task #887; the
same block the company page and A14's charts read) and prints only FILLED cells: each value as the registry writes it (valueText), its quarter,
the document it was copied from (kind, filing date, PDF page) and, for the newest quarter, the line it was copied from when the registry kept it.
The last three filed quarters are listed, newest first, so a change reads from the company's own documents. The KPI's definition is the
registry's own. A KPI with no filed value gives no card: the question goes on to the ladder (the industry's Learn doc KPI table first, part 2,
then the model or the no-model data answer); a blank is never printed as 0 and never filled by FinLit. Every line ends with its source, like the
other document cards (sources: search_documents, the tool that reads the same company documents).

Agreed with the A13 session (KPI registry): rows are read in-process through finlit.kpireg.service, only cells with status "filed".
Describes the company's filings; never advises. Pure helpers tested in tests/test_kpi_cards_868.py.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import companies as C

# The words a member uses for each registry KPI (finlit/kpireg/registry.py ids). Matched only against the KPIs of the named company's industry,
# so "volume" is a cement company's tonnes and an automaker's vehicles, never both.
WORDS: Dict[str, str] = {
    # banks
    "casa": r"casa(?: ratio)?|current (?:and|&) savings? accounts?(?: deposits?)?(?: ratio| share)?",
    "nim": r"nims?|net interest margins?",
    "gnpa": r"gnpa|gross npas?|gross non[- ]performing (?:assets?|loans?)|gross bad loans?|gross stage ?(?:3|iii)(?: assets?)?|gs3",
    "nnpa": r"nnpa|net npas?|net non[- ]performing (?:assets?|loans?)|net stage ?(?:3|iii)(?: assets?)?|ns3",
    "pcr": r"pcr|provision(?:ing)? coverage(?: ratio)?",
    "credit_cost": r"credit costs?",
    "car": r"car|crar|capital adequacy(?: ratio)?|capital to risk[- ]weighted assets(?: ratio)?",
    "cet1": r"cet ?1(?: ratio)?|common equity tier ?(?:1|one)(?: ratio)?",
    "roa": r"roa|return on (?:total )?assets",
    "roe": r"roe|return on equity",
    # IT services
    "cc_growth": r"(?:revenue )?growth in constant currency|constant currency(?: revenue)?(?: growth)?|cc (?:revenue )?growth",
    "deal_wins": r"deal wins?|tcv|total contract value|large deals?",
    "headcount": r"headcount|head count|employees?|employee count|staff strength|workforce",
    "attrition": r"attrition(?: rate)?",
    "utilisation": r"utili[sz]ation(?: rate)?",
    "geo_north_america": r"(?:revenue (?:share )?(?:from|of) )?(?:north america|the americas|the us|usa)(?: revenue)?(?: share)?|us (?:revenue|sales) share",
    "geo_europe": r"(?:revenue (?:share )?(?:from|of) )?europe(?:an)?(?: revenue)?(?: share)?",
    "geo_india": r"(?:revenue (?:share )?(?:from|of) )?india(?:n)? (?:revenue|business)(?: share)?|revenue (?:share )?from india",
    # M6-11 (B3, 23 Dec 2026; A13's #2320 registry entry): the BFSI vertical's share
    "vertical_bfsi": r"(?:revenue (?:share )?(?:from|of) )?(?:bfsi|banking,? financial services,? (?:and|&) insurance)(?: clients?| vertical| customers?)?"
                     r"(?: revenue)?(?: share)?",
    # pharma
    "us_revenue": r"us (?:revenue|sales|business)|us formulations?|north america (?:revenue|sales)",
    "india_revenue": r"india (?:revenue|sales|business)|domestic (?:formulations?|revenue|sales|business)|branded generics",
    "rnd_spend": r"r ?(?:&|and) ?d (?:spend|expense|expenditure|cost)s?|research (?:and|&) development (?:spend|expense|expenditure)s?",
    "rnd_pct": r"r ?(?:&|and) ?d (?:as a )?(?:%|percent|share) of (?:revenue|sales)|r ?(?:&|and) ?d intensity",
    "anda_filed": r"andas? filed|anda filings?",
    "anda_pending": r"andas? pending(?: approval)?|pending andas?",
    # cement
    "volume": r"sales volumes?|volumes? sold|tonnes? sold|volumes?",
    "capacity": r"installed capacity|capacity|mtpa",
    "ebitda_per_tonne": r"ebitda (?:per|/|a) (?:tonne|ton)",
    "realisation": r"reali[sz]ations?(?: per (?:tonne|ton))?|price per (?:tonne|ton)",
    # automobiles
    "vol_total": r"vehicles? sold|total (?:sales )?volumes?|sales volumes?|units? sold|volumes?",
    "vol_pv": r"passenger vehicles?(?: sales| sold| volumes?)?|pv (?:sales|volumes?)",
    "vol_cv": r"commercial vehicles?(?: sales| sold| volumes?)?|cv (?:sales|volumes?)",
    "vol_2w": r"two[- ]wheelers?(?: sales| sold| volumes?)?|2w (?:sales|volumes?)",
    "vol_3w": r"three[- ]wheelers?(?: sales| sold| volumes?)?|3w (?:sales|volumes?)",
    "vol_tractor": r"tractors?(?: sales| sold| volumes?)?",
    "vol_export": r"exports?(?: volumes?| sales)?|vehicles? exported",
    "asp": r"average selling prices?|asp|average realisation per vehicle",
    "ev_share": r"ev (?:share|mix|penetration)|electric vehicles?(?: share| mix| penetration)?",
    # insurance
    "solvency": r"solvency(?: ratio| margin)?",
    "expense_ratio": r"expense (?:of management )?ratio|expenses? of management",
    "persistency_13m": r"13th month persistency|13 ?(?:th )?month persistency|persistency",
    "persistency_61m": r"61st month persistency|61 ?(?:st )?month persistency",
    "conservation": r"conservation ratio",
    "combined_ratio": r"combined ratio",
    "net_retention": r"net retention(?: ratio)?",
    "net_commission": r"net commission(?: ratio)?",
    "ronw": r"ronw|return on net ?worth",
    # NBFC and housing finance (B3's sector probe, 22 Dec 2026: the registry holds these, the card had no words for them)
    "lcr": r"lcr|liquidity coverage(?: ratio)?",
    "debt_equity": r"debt[- ]to[- ]equity(?: ratio)?|debt[- ]equity(?: ratio)?|d ?/? ?e ratio|gearing",
}
_RX = {k: re.compile(rf"(?<![a-z0-9])(?:{v})(?![a-z0-9])") for k, v in WORDS.items()}
# A place or a client group is a revenue share only when the question asks about revenue (BND-03, 23 Dec 2026: "Is the US yield curve
# inverted?" is not the IT companies' North America revenue share).
REVENUE_ASK = re.compile(r"\b(?:revenues?|shares?|sales|business(?:es)?|clients?|customers?|geograph\w*|earns?|comes? from|get from)\b")
NEEDS_REVENUE = ("geo_north_america", "geo_europe", "geo_india", "vertical_bfsi")


def _rx_hit(k: str, q: str) -> Optional[Any]:
    """The KPI's words in the (normalised, space-padded) question, with the revenue condition for a share by place or client group."""
    rx = _RX.get(k)
    if rx is None or (k in NEEDS_REVENUE and not REVENUE_ASK.search(q)):
        return None
    return rx.search(q)
ANY = re.compile(r"(?<![a-z0-9])(?:" + "|".join(WORDS.values()) + r")(?![a-z0-9])")

# A question that asks more than the figure: the model answers it (with this same block among its reads).
OTHER = re.compile(r"\b(?:why|how come|reason|reasons|explain|because|cause[sd]?|should|buy|sell|hold|invest|worth|good|bad|better|worse|best|"
                   r"worst|safe|risky|forecast|predict|expect(?:ed)?|outlook|guidance|target|will|going to|next (?:quarter|year)|compare[sd]?|"
                   r"comparison|versus|vs|peers?|industry average|sector average|rank|ranking|improv\w*|deteriorat\w*|impact|affect\w*|"
                   r"mean|means|meaning|define|definition)\b")
MOST = 3            # filed quarters listed, newest first


# "gross and net NPA" asks both KPIs (B3's launch run, 22 Dec 2026: the bank's BNK-06 was read as net NPA only)
_BOTH = re.compile(r"\bgross (?:and|&) net (npas?|non performing (?:assets?|loans?)|stage 3(?: loans?)?)\b")


def norm(question: str) -> str:
    q = " ".join(re.sub(r"[^a-z0-9%&/ ]+", " ", (question or "").lower().replace("'s", " ").replace("’s", " ")).split())
    return _BOTH.sub(lambda m: f"gross {m.group(1)} and net {m.group(1)}", q)


def asks_kpi(question: str) -> bool:
    """A cheap first look, before any read: the question has a KPI word and asks nothing else. Pure: tested."""
    q = norm(question)
    return bool(q) and len(question) <= 160 and ANY.search(q) is not None and OTHER.search(q) is None


def kpis_asked(question: str, kpi_ids: Sequence[str], names_removed: str = "", most: int = 2) -> List[str]:
    """The registry KPIs of one industry a question asks, in the industry's order, the longest words first so "net npa" is not also "npa"; at
    most `most` (two; three for a side-by-side table, M6-11), else none. Pure: tested."""
    q = f" {names_removed or norm(question)} "
    found: List[Tuple[int, str]] = []
    for k in kpi_ids:
        m = _rx_hit(k, q)
        if m:
            found.append((m.start(), k))
            q = q[:m.start()] + " " * (m.end() - m.start()) + q[m.end():]       # each word answers one KPI
    found.sort()
    return [k for _, k in found][:most] if len(found) <= most else []


def _without_names(question: str, sym: str, names: List[Tuple[str, str, bool]]) -> str:
    """The question with the company's own words taken out (its name may hold a KPI word: "Capacity Infra", "Ambuja Cements"). Pure."""
    q = f" {norm(question)} "
    keys = sorted({k for k, s, _ in names if s == sym} | {a for a, s in C.ALIASES.items() if s == sym} | {sym.lower()}, key=len, reverse=True)
    for k in keys:
        q = q.replace(f" {norm(k)} ", " ")
    return " ".join(q.split())


def period_asked(question: str) -> str:
    """"Q1 FY27" when the question names one quarter that way, else "". Pure: tested."""
    m = re.search(r"\bq([1-4])\s*(?:of\s*)?(?:fy)?\s*'?(?:20)?(\d{2})\b", (question or "").lower())
    return f"Q{m.group(1)} FY{m.group(2)}" if m else ""


def _filed(row: Dict[str, Any], kpi: str) -> List[Dict[str, Any]]:
    return [c for c in (row.get("kpis") or {}).get(kpi) or [] if c.get("status") == "filed" and c.get("value") is not None and c.get("valueText")]


def _when(iso: Optional[str]) -> str:
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def cite(c: Dict[str, Any]) -> str:
    """'Investor presentation, filed 18 Oct 2026, p.12' from a filled cell's document. Pure: tested."""
    d = c.get("document") or {}
    parts = [d.get("kind") or "Company filing"]
    when = _when(d.get("filed"))
    if when:
        parts.append(f"filed {when}")
    if d.get("page"):
        parts.append(f"p.{d['page']}")
    return ", ".join(parts)


def doc_links(row: Dict[str, Any], kpis: Sequence[str]) -> List[Dict[str, str]]:
    """The filing page of each KPI's newest filed value (the owner, 21 Dec 2026: "the presentation p.9 itself is not a link"): FinLit's own page
    of the document (task #840, /filing/<id>/<page>), the figure marked, the same link a FinLit AI answer's figure opens. Pure: tested."""
    from urllib.parse import quote as q
    from .figcheck import filing_id
    out: List[Dict[str, str]] = []
    for k in kpis:
        cells = _filed(row, k)
        d = (cells[0].get("document") or {}) if cells else {}
        if not d.get("link") or not d.get("page"):
            continue
        num = re.sub(r"[^0-9.,]", "", str(cells[0].get("valueText") or "")).strip(".,")
        to = f"/filing/{filing_id(d['link'])}/{int(d['page'])}" + (f"?f={q(num, safe='')}" if num else "")
        label = f"{d.get('kind') or 'Filing'} p.{d['page']} ({cells[0].get('quarter')})"
        if all(x["to"] != to for x in out):
            out.append({"to": to[:199], "label": label[:80]})
    return out[:3]


# A blank KPI (UPGRADE-PLAN §2 "a missing value shows its reason, never 0.00"; §3.2 "never a dead end", #866): a settled reason is said on the
# card in the registry's own words; a reason the written answer can still do better on (the document is kept but not read yet, or the required
# line is in the filing but could not be read by rules) gives no card, so the answer reads the document itself.
SETTLED = ("due", "no_document", "not_kept", "not_printed", "not_applicable")


def blank_line(row: Dict[str, Any], kpi: str, label: str) -> Optional[str]:
    """The line for a KPI with no filed value, from its newest blank quarter's reason, or None when the written answer should read the document.
    Pure: tested."""
    cells = (row.get("kpis") or {}).get(kpi) or []
    if not cells:
        return None
    c = cells[0]
    why = " ".join(str(c.get("why") or "").split())
    if c.get("reason") not in SETTLED or not why or "the figure is in the filing" in why:
        return None
    if c.get("reason") in ("no_document", "due") and any(x.get("quarter") == c.get("quarter") and x.get("status") == "filed"
                                                          for k2, lst in (row.get("kpis") or {}).items() if k2 != kpi for x in lst or []):
        return None             # "no document for the quarter" beside a figure filed from that quarter's document: not trusted, never said
    if c.get("reason") == "not_applicable":
        return f"- {label}: {why} [FinLit KPI registry]"
    return f"- {label}, {c.get('quarter')}: no filed value. {why} [FinLit KPI registry]"


NOT_SETTLED = ("due", "not_applicable")      # nothing was filed to search, or the measure is not this company's


async def second_reads(conn: Any, sym: str, block: Dict[str, Any], kpis: Sequence[str], period: str = "") -> Dict[str, Dict[str, Any]]:
    """Task #961, fix 2: before a card says a KPI is missing, that quarter's kept documents are searched again, every page, by every name the
    measure is printed under (ask/secondread.py). {kpi: {hits, docs}} for each KPI whose newest quarter is blank for a reason a second look can
    change. A figure withdrawn by hand (kpireg/service) never comes back this way. The search runs off the event loop."""
    import asyncio
    from ..kpireg import service as KS
    from . import secondread as SR
    row, defs = block.get("company") or {}, {k["id"]: k for k in block.get("kpis") or []}
    out: Dict[str, Dict[str, Any]] = {}
    docs: Optional[List[Dict[str, Any]]] = None
    for k in kpis:
        cells = (row.get("kpis") or {}).get(k) or []
        c = next((x for x in cells if period and x.get("quarter") == period), None) or (cells[0] if cells else None)
        m = SR.measure_of_kpi(k, (defs.get(k) or {}).get("name") or k, (defs.get(k) or {}).get("unit") or "")
        if c is None or m is None or c.get("status") == "filed" or c.get("reason") in NOT_SETTLED or not c.get("periodEnd"):
            continue
        end = date.fromisoformat(str(c["periodEnd"])[:10])
        if docs is None:
            docs = await SR.documents(conn, sym, end)
        if not docs:
            continue
        hits = [h for h in await asyncio.to_thread(SR.search, docs, m, str(c.get("quarter") or ""))
                if not any(KS._figure_withdrawn({"symbol": sym, "kpi": k, "period_end": end, "value": SR._num(f)[0]}) for f in h.figures)]
        out[k] = {"hits": hits, "docs": docs, "measure": m}
    return out


async def filled(pool: Any, sym: str, block: Dict[str, Any], question: str) -> Dict[str, Any]:
    """The registry's company block with the figures the second search found put in their blank cells, for the explainer's measure answer (task
    #961). The block comes back as it was when nothing was asked, found or read. Never raises."""
    import copy
    from . import secondread as SR
    try:
        row, defs = block.get("company") or {}, [k["id"] for k in block.get("kpis") or []]
        asked = kpis_asked(question, defs)
        if pool is None or not row or not asked:
            return block
        async with pool.acquire() as conn:
            got = await second_reads(conn, sym, block, asked)
    except Exception:            # not read: the registry's own words
        return block
    out = copy.deepcopy(block)
    for k, g in got.items():
        if not g["hits"]:
            continue
        h = g["hits"][0]
        c = next(x for x in out["company"]["kpis"][k] if x.get("quarter") == h.period) if any(
            x.get("quarter") == h.period for x in out["company"]["kpis"][k]) else None
        if c is None:
            continue
        c.update(value=SR._num(h.figures[0])[0], valueText=" and ".join(f"{f.text}{' ' + f.base if f.base else ''}" for f in h.figures), unit="%",
                 status="filed", basis=h.basis or None, quote=h.quote, quoteHasLabel=True, source="second search",
                 document={"kind": h.doc.get("kind"), "filed": h.doc["filed"].isoformat() if h.doc.get("filed") else None, "page": h.page,
                           "link": h.doc.get("link"), "title": h.doc.get("title")})
        c.pop("reason", None)
        c.pop("why", None)
    return out


def card(block: Dict[str, Any], kpis: Sequence[str], second: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The card from a registry company block (service.company_table) and the KPIs asked: the filed values, and for a KPI with none its settled
    reason; None when a KPI has neither (the written answer reads the document). Pure: tested."""
    row = block.get("company") or {}
    sym = block.get("symbol") or row.get("symbol")
    if not row or not sym or not kpis:
        return None
    defs = {k["id"]: k for k in block.get("kpis") or []}
    name = row.get("name") or sym
    lines = [f"{name} ({sym}), {block.get('industry')}: the company's own figures, copied from its filings (FinLit KPI registry):"]
    any_filed = False
    links: List[Dict[str, str]] = []
    from . import secondread as SR
    for k in kpis:
        cells = _filed(row, k)
        again = (second or {}).get(k)
        name_ = (defs.get(k) or {}).get("name") or k
        if again and again["hits"]:                        # task #961: printed after all, found by the second search
            any_filed = True
            lines += [SR.found_line(name_, h) for h in again["hits"]] + [x for x in (SR.both_line(again["hits"]),) if x]
            links += SR.hit_links(again["hits"])
            lines += [f"- {name_}, {c['quarter']}: {c['valueText']} [{cite(c)}]" for c in cells[:MOST - 1]]
            continue
        if again and not cells:                            # searched twice and not found: the one other ending, with what was read
            said, more = SR.not_found(again["docs"], [again["measure"]])
            lines += [f"- {name_}: {said.splitlines()[0]}"] + said.splitlines()[1:]
            links += more
            continue
        if not cells:
            gap = blank_line(row, k, (defs.get(k) or {}).get("name") or k)
            if gap is None:
                return None
            lines.append(gap)
            continue
        any_filed = True
        label = (defs.get(k) or {}).get("name") or cells[0].get("label") or k
        newest = cells[0]
        # A13's #1975: quoteHasLabel is false for a bare row of numbers (which figure is which quarter is not in it): then the document and
        # page stand alone. A cell without the field (before #1975) keeps its quote.
        quote = "" if newest.get("quoteHasLabel") is False else " ".join(str(newest.get("quote") or "").replace('"', "'").split())
        lines.append(f"- {label}, {newest['quarter']}: {newest['valueText']} [{cite(newest)}" + (f': "{quote}"' if quote and len(quote) <= 200 else "") + "]")
        for c in cells[1:MOST]:
            lines.append(f"- {label}, {c['quarter']}: {c['valueText']} [{cite(c)}]")
        d = (defs.get(k) or {}).get("definition")
        if d and len(kpis) == 1:
            lines.append(f"- What it measures: {d} [FinLit KPI registry: {label}]")
    if not any_filed:
        lines[0] = f"{name} ({sym}), {block.get('industry')}: what the company's filings hold for what was asked (FinLit KPI registry):"
    out = {"kind": "kpi", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}] + links + doc_links(row, kpis),
           "sources": ["search_documents"], "shared": False, "subject": {"kind": "company", "id": sym}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on: one KPI with filed values
    if answershape.enabled() and len(kpis) == 1 and _filed(row, kpis[0]) and not (second or {}).get(kpis[0]):
        k = kpis[0]
        cells = _filed(row, k)
        lab = (defs.get(k) or {}).get("name") or cells[0].get("label") or k
        out = shapedcards.shaped(out, shapedcards.kpi_parts(name, lab, cells[:MOST], (defs.get(k) or {}).get("definition") or "", cite))
    return out


async def with_kpi(conn: Any, question: str, syms: Sequence[str], names: List[Tuple[str, str, bool]]) -> List[str]:
    """The named companies classified into a registry industry that has a KPI the question asks, in the order given (S2, B7's dry run of
    23 Dec 2026: "HDFC Bank's NIM bridge ... in basis points" also matched a listed "Basis Points" name; a stray word is not a second bank)."""
    from ..kpireg import registry as R
    rows = await conn.fetch("SELECT symbol, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", list(syms))
    keep = set()
    for r in rows:
        ind = R.for_classification(r["industry"], r["basic_industry"])
        if ind is not None and kpis_asked(question, ind.kpi_ids, _without_names(question, r["symbol"], names)):
            keep.add(r["symbol"])
    return [s for s in syms if s in keep]


async def kpi_card(conn: Any, question: str, names: List[Tuple[str, str, bool]], symbols: set,
                   today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The KPI card for a question naming one company, or None (no KPI word, another ask, not one company, an industry the registry does not
    cover yet, or no filed value)."""
    if not asks_kpi(question):
        return None
    found = C.find(question, names, symbols, limit=3)
    if len(found) > 1:                     # S2: a stray word naming a listed company is not a second company with the KPI asked
        found = await with_kpi(conn, question, found, names)
    if len(found) != 1:
        return None
    sym = found[0]
    from ..kpireg import registry as R
    from ..kpireg import service as KS
    c = await conn.fetchrow("SELECT industry, basic_industry FROM company_classification WHERE symbol = $1", sym)
    ind = R.for_classification(c["industry"], c["basic_industry"]) if c else None
    if ind is None:
        return None
    asked = kpis_asked(question, ind.kpi_ids, _without_names(question, sym, names))
    if not asked:
        return None
    block = await KS.company_table(conn, sym, today)
    return card(block, asked, await second_reads(conn, sym, block, asked, period_asked(question)))


# ------------------------------------------------------------------------------------------------ a KPI never ranked across companies
# The coordinator, 21 Dec 2026 (with A13's registry flag Kpi.comparable, API comparableAcrossCompanies): NIM, PCR and credit cost are printed by
# each company on its own base, so FinLit never ranks or compares them across companies. A question asking for such a ranking or comparison
# ("Which bank has the highest NIM?", "Compare HDFC Bank and ICICI Bank PCR") gets a short card saying why, in the registry's own words; a
# question about one company's figure still gets that company's card above.
RANK = re.compile(r"\b(?:highest|lowest|best|worst|top|bottom|rank|ranks|ranked|ranking|rankings|most|least|largest|smallest|biggest|"
                  r"strongest|weakest|leaders?|laggards?|compare[sd]?|comparing|comparison|vs|versus|better|worse|peers?|across (?:banks|"
                  r"companies|lenders|nbfcs)|among (?:banks|companies|lenders|nbfcs)|which (?:banks?|compan(?:y|ies)|lenders?|nbfcs?|one))\b")


def not_comparable(question: str) -> List[Tuple[str, List[Any]]]:
    """The KPIs a question names that the registry marks not comparable across companies, each with its registry entries (one per industry
    that has it), in the order asked. Pure: tested."""
    from ..kpireg import registry as R
    from .kpitable import group_of
    q = f" {norm(question)} "
    out: Dict[str, List[Any]] = {}
    at: Dict[str, int] = {}
    grp = group_of(question)          # a group named ("IT companies"): only its own industry's KPIs (a pharma KPI is not an IT answer)
    for ind in R.INDUSTRIES:
        if grp is not None and (grp[0], grp[1]) not in ind.levels:
            continue
        for k in ind.kpis:
            if getattr(k, "comparable", True):
                continue
            m = _rx_hit(k.id, q)
            if m:
                out.setdefault(k.id, []).append((ind, k))
                at.setdefault(k.id, m.start())
    return [(i, out[i]) for i in sorted(out, key=lambda x: at[x])]


# With one company named, only words that bring in other companies make it a comparison ("HDFC Bank's NIM compared with last year" is its own past).
# S2 (23 Dec 2026): "any other drivers" is not another company; "other" counts only as "other banks / companies / lenders / NBFCs", "others" as such
CROSS = re.compile(r"\b(?:peers?|rivals?|competitors?|others|other (?:banks|companies|lenders|nbfcs)|industry|sector|across|among|rank|ranks|"
                   r"ranked|ranking|highest|lowest|best|worst|top|bottom)\b")


def asks_ranking(question: str, companies: int = 0) -> bool:
    """A ranking or comparison across companies: two companies named, one company with words that bring in others, or no company and a
    ranking word. Pure: tested."""
    q = norm(question)
    if companies >= 2:
        return True
    if companies == 1:
        return CROSS.search(q) is not None
    return RANK.search(q) is not None


def not_ranked_card(question: str, companies: int = 0) -> Optional[Dict[str, Any]]:
    """The card saying why a KPI is not ranked across companies, or None (not a ranking, or every KPI asked is comparable). Pure: tested."""
    if not question or len(question) > 200 or not asks_ranking(question, companies):
        return None
    asked = not_comparable(question)
    if not asked:
        return None
    lines: List[str] = []
    for _, entries in asked[:2]:
        ind, k = entries[0]
        who = " and ".join(sorted({e[0].name for e in entries}))
        lines.append(f"{k.name} is not ranked or compared across companies on FinLit ({who}): each company prints it on its own base, so its "
                     f"figure is read against the company's own past, never against another company's. [FinLit KPI registry: {k.name}]")
        for e_ind, e_k in entries:
            lines.append(f"- {e_ind.name}: {e_k.read} [FinLit KPI registry: {e_k.name}]")
        lines.append(f"- What it measures: {k.definition} [FinLit KPI registry: {k.name}]")
    ind0, k0 = asked[0][1][0]          # no company named: a hard-coded bank read wrong for an IT measure (#2433's live check)
    lines.append(f"- One company's own figures, quarter by quarter with the document and page, come up when one {ind0.name} company is asked "
                 f"by name with the measure (its name and \"{k0.name}\"). [FinLit KPI registry]")
    return {"kind": "kpi_not_ranked", "text": "\n".join(lines), "pages": [], "sources": ["search_documents"], "shared": False,
            "subject": {"kind": "general", "id": "kpi-not-ranked"}}
