"""The latest quarterly results card (B3, 22 Dec 2026, item 8 of B3's no-card list: COM-07 "What were the highlights of Tata Motors' latest
quarterly results?"). For one company (named in the question, or the page's company when none is named and the question points at it):

  - the latest quarter in the company report's quarterly results: revenue, operating profit, net profit and EPS, each beside the same quarter a
    year earlier and the quarter before, with the change worked out only when both figures are positive (a loss gives no percentage);
  - for a bank or finance company, the operating profit is the report's own, struck after interest (task #789), and is labelled so;
  - the results filing's own words: up to three quotes from FinLit's checked article of that quarter's results filing (the overview and the
    headline figures), each checked again on its cited page of the filing; said plainly when FinLit has no checked article of it.

Figures and checked quotes only, never a verdict ("highlights" are the figures and the filing's words, not FinLit's view). Pure helpers tested
in tests/test_results_card.py.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence

from ..normalize.sanity import no_sales_of, no_sales_text, total_only_of, total_only_text
from ..report_format import day_text, fmt_unit
from . import companies as C

ASKS = re.compile(r"\bresults?\b")
WHICH = re.compile(r"\b(?:latest|last|recent|most recent|this quarter'?s?|the quarter'?s?|quarterly|q[1-4](?: fy ?\d{2})?|highlights?)\b")
NOT = re.compile(r"\bwhy\b|\bshould\b|\bgood\b|\bbad\b|\bbeat\b|\bmiss\w*\b|\bestimat\w*\b|\bexpect\w*\b|\bconsensus\b|\bguid\w*\b|\bwhen\b|"
                 r"\bnext\b|\bdate\b|\brecord\b|\bwill\b|\bwould\b|\bforecast\w*\b|\bcompare\w*\b|\bvs\b|\bversus\b|\bpeers?\b|\bsector\b|"
                 r"\bindustry\b|\bcompanies\b|\bseason\b|\bnifty\b|\bsensex\b|\bwhich\b|\bcall\b|\bmanagement\b|\bsay\b|\bsaid\b|\bworth\b|\breact\w*\b|"
                 r"\bstock (?:fall|fell|rise|rose|move\w*)\b|\bshare price\b|"
                 # not a company's quarter: the economy, a survey, a stress test, an election, an exam (B3's check layer, 22 Dec 2026)
                 r"\bgdp\b|\bsurvey\w*\b|\bstress tests?\b|\belections?\b|\bexams?\b|\bpoll\w*\b|\brbi\b|\bgovernment\b|\beconomy\b")
POINTS = re.compile(r"\bits\b|\b(?:the|this) (?:company|stock|bank|business)'?s?\b")
MEASURES = (("revenue", "Revenue"), ("operating_profit", "Operating profit"), ("net_profit", "Net profit"), ("eps", "EPS"))
LENDER_OP = "Operating profit (after interest, as FinLit's company report works it out for a lender)"
SRC_ART = "FinLit's checked article of the results filing"
MOST_QUOTES = 3


def norm(question: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%&'\- ]+", " ", (question or "").lower().replace("’", "'")).split())


def asks_results(question: str) -> bool:
    """A question about a company's latest quarterly results as figures (not a view, a date, a comparison or the call). Pure: tested."""
    from .pagecards import wrong_subject
    q = norm(question)
    return bool(q) and len(q) <= 200 and bool(ASKS.search(q)) and bool(WHICH.search(q)) and not NOT.search(q) and not wrong_subject(q)


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) else None


def _shown(key: str, v: float) -> str:
    return "₹" + fmt_unit(v) if key == "eps" else fmt_unit(v, "Cr")


def _change(now: float, then: Optional[float]) -> str:
    if then is None or now <= 0 or then <= 0:
        return ""
    d = (now / then - 1) * 100
    return f", {'up' if d >= 0 else 'down'} {abs(d):.1f}%"


def _ended(iso: Any) -> str:
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def year_on_year(fin: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """The latest quarter's change on a year earlier, in %, for revenue and net profit, worked out only when both figures are positive (as
    figure_lines does); None where it is not. Pure: tested."""
    q = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    per, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    latest = next((i for i in range(len(per) - 1, -1, -1) if _num((rows.get("revenue") or [None] * len(per))[i]) is not None
                   or _num((rows.get("net_profit") or [None] * len(per))[i]) is not None), None)
    out: Dict[str, Optional[float]] = {"revenue": None, "net_profit": None}
    if latest is None or latest >= len(ends) or not ends[latest]:
        return out
    try:
        e = date.fromisoformat(str(ends[latest])[:10])
        ago = next((i for i, x in enumerate(ends) if x and (date.fromisoformat(str(x)[:10]).year, date.fromisoformat(str(x)[:10]).month) == (e.year - 1, e.month)), None)
    except ValueError:
        return out
    for key in out:
        vals = rows.get(key) or []
        now = _num(vals[latest]) if latest < len(vals) else None
        then = _num(vals[ago]) if ago is not None and ago < len(vals) else None
        if now is not None and then is not None and now > 0 and then > 0:
            out[key] = (now / then - 1) * 100
    return out


def figure_lines(fin: Dict[str, Any], lender: bool) -> List[str]:
    """The latest quarter's revenue, operating profit, net profit and EPS beside a year earlier and the quarter before. Pure: tested."""
    q = (((fin or {}).get("quarterly") or {}).get("pl")) or {}
    per, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    if not per:
        return []
    latest = next((i for i in range(len(per) - 1, -1, -1) if _num((rows.get("revenue") or [None] * len(per))[i]) is not None
                   or _num((rows.get("net_profit") or [None] * len(per))[i]) is not None), None)
    if latest is None:
        return []
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    src = "FinLit company report, quarterly results" + (f" · {basis}" if basis else "")
    end = ends[latest] if latest < len(ends) else None
    year_ago = None
    if end:
        try:
            e = date.fromisoformat(str(end)[:10])
            want = (e.year - 1, e.month)
            year_ago = next((i for i, x in enumerate(ends) if x and (date.fromisoformat(str(x)[:10]).year, date.fromisoformat(str(x)[:10]).month) == want), None)
        except ValueError:
            year_ago = None
    before = latest - 1 if latest > 0 else None
    out = [f"- Quarter: {per[latest]}" + (f" (ended {_ended(end)})" if end else "") + f" [{src}]"]
    for key, label in MEASURES:
        vals = rows.get(key) or []
        now = _num(vals[latest]) if latest < len(vals) else None
        none = no_sales_of(q).get(str(per[latest])) if key == "revenue" else None   # task #940: said plainly, never the other income as revenue
        only = total_only_of(q).get(str(per[latest])) if key == "revenue" else None
        if only:   # task #944: the total income under its own name
            out.append(f"- Revenue: not shown: {total_only_text(only)} [{src}]")
            continue
        if now is None:
            if none:
                out.append(f"- {label}: {no_sales_text(none)} [{src}]")
            continue
        if key == "operating_profit" and lender:
            label = LENDER_OP
        parts = [f"{_shown(key, now)}" + (f" ({no_sales_text(none)})" if key == "revenue" and none else "")]
        for idx, what in ((year_ago, "a year earlier"), (before, "the quarter before")):
            then = _num(vals[idx]) if idx is not None and idx < len(vals) else None
            if then is not None:
                parts.append(f"{_shown(key, then)} {what} ({per[idx]}){_change(now, then)}")
        out.append(f"- {label}: " + "; ".join(parts) + f" [{src}]")
    return out


def quote_lines(art: Optional[Dict[str, Any]]) -> List[str]:
    """Up to three quotes of the results filing (overview, then headline figures), each found on its cited page of the filing; never the
    article's summary line. Pure: tested."""
    from .articles import _norm
    if not art:
        return [f"- The results filing's own words: FinLit has no checked article of this quarter's results filing yet [{SRC_ART}]"]
    secs = (art.get("article") or {}).get("sections") or {}
    normed = [_norm(str(t or "")) for t in art.get("pages") or []]
    filed = _ended(art.get("filed"))
    out, seen = [], set()
    for p in list(secs.get("overview") or []) + list(secs.get("figures") or []):
        quote = " ".join(str((p or {}).get("quote") or "").split()).strip(' "“”')
        try:
            page = int((p or {}).get("page") or 0)
        except (TypeError, ValueError):
            page = 0
        if len(quote.split()) < 4 or quote.lower() in seen or not (0 < page <= len(normed) and _norm(quote) in normed[page - 1]):
            continue
        seen.add(quote.lower())
        out.append(f"- “{quote}” (page {page}) [Results filing filed {filed}]")
        if len(out) >= MOST_QUOTES:
            break
    return out or [f"- The results filing's own words: none of the points of FinLit's article of it is found on its cited page [{SRC_ART}]"]


async def latest_filing(store: Any, sym: str, quarter_end: Optional[str]) -> Optional[Dict[str, Any]]:
    """FinLit's checked article of the company's results filing for that quarter (filed after the quarter ended, within 120 days), with its
    pages' text, or None."""
    if not quarter_end:
        return None
    try:
        e = date.fromisoformat(str(quarter_end)[:10])
    except ValueError:
        return None
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT a.link, a.filed, a.article, d.pages FROM doc_articles a JOIN document_pages d ON d.link = a.link "
                                "WHERE a.symbol = $1 AND a.kind = 'Results filing' AND a.status = 'ok' AND a.filed > $2 AND a.filed <= $3 "
                                "ORDER BY a.filed DESC LIMIT 1", sym, e, e + timedelta(days=120))
    if not r:
        return None

    def js(v: Any, empty: Any) -> Any:
        return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))
    return {"link": r["link"], "filed": r["filed"].isoformat() if hasattr(r["filed"], "isoformat") else r["filed"], "article": js(r["article"], {}),
            "pages": js(r["pages"], [])}


async def results_card(gw: Any, store: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card, or None: not this ask, not one company, or no quarterly figures."""
    if store is None or not asks_results(question):
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if len(found) > 1:
        return None
    if found:
        sym = found[0]
    elif page_symbol and POINTS.search(norm(question)):
        sym = page_symbol.upper()
    else:
        return None
    from .cards import _is_lender
    fin = await gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements")
    lines = figure_lines(fin, await _is_lender(gw, sym))
    if not lines:
        return None
    q = ((fin or {}).get("quarterly") or {}).get("pl") or {}
    ends = q.get("periodEnds") or []
    per = q.get("periods") or []
    shown = re.match(r"- Quarter: (.+?)(?: \(ended| \[)", lines[0])
    idx = per.index(shown.group(1)) if shown and shown.group(1) in per else len(per) - 1
    nfig = len(lines)
    lines += quote_lines(await latest_filing(store, sym, ends[idx] if idx < len(ends) else None))
    stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    name = ((stock or {}).get("profile") or {}).get("name") or sym
    text = "\n".join([f"{name} ({sym}): its latest quarterly results, from its FinLit company report and its results filing:"] + lines)
    card = {"kind": "results", "text": text, "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_financials", "search_documents"], "shared": False, "subject": {"kind": "company", "id": sym}}
    from . import answershape, shapedcards       # the qualitative shape (24 Dec 2026), with ASK_EXPLAIN on
    if answershape.enabled():
        card = shapedcards.shaped(card, shapedcards.results_parts(name, sym, per[idx] if idx < len(per) else "", lines[:nfig], lines[nfig:],
                                                                  year_on_year(fin)), question)
    return card
