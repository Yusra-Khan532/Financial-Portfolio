"""Promoter pledges and promoter sales: what they tell an investor, with the latest cases filed (B3, 26 Dec 2026; the coordinator's queue after
the dividend card; M9 Q16 of the owner's 25 Dec member run: "What do promoter pledging and promoter selling tell an investor? Give recent Indian
examples with dates.", which got the "nothing held" fallback).

The answer comes first, in the lead, as description, cited (the coordinator's wording of 26 Dec 2026): what a pledge shows, from the Glossary, and
why a rising pledged share is widely watched; then what a sale shows (who, how much, when; the filing gives no reason, so FinLit reads none in).
The definitions follow. Then a table of the latest promoter pledges, pledge releases, pledge invocations and sales filed with the exchange, newest
first, from FinLit's insider filings (GET /api/insider with its filter, applied in SQL before the limit): the date filed, the company, who as filed
(the category, never a person's name: the filing link has it), what, the shares, the holding before and after, the filing. Sales leave out
inter-se transfers, gifts and off-market moves (not sales to the public). Fewer than six held: what there is, with the dates covered. Never the
word "recent": every case carries its date. What FinLit does not hold is said: the separate SAST encumbrance disclosures (Regulation 31).
Describes what was disclosed; never reads a filing as a signal. Pure helpers tested in tests/test_pledge_card_m9q16.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import answershape as A
from . import companies as C
from . import phrase as F

PLEDGE = re.compile(r"\bpledg\w*\b|\bencumb\w*\b", re.I)
SELLING = re.compile(r"\bpromoters?(?:'s?)?\s+(?:selling|sales?|sold|stake sales?|share sales?)\b|\bpromoters?\s+(?:who\s+)?sell\w*\b", re.I)
TELLS = re.compile(r"\b(?:tell\w*|mean\w*|matlab|show\w*|signal\w*|indicat\w*|watch\w*|read|explain\w*|examples?|cases?|why)\b", re.I)
NOT_THIS = re.compile(r"\b(?:which|highest|top|list|screen|nifty|sensex|index|stocks where|companies where|how much|percentage|%|should|buy|sell (?:it|my)|"
                      r"will|forecast\w*|my portfolio|holdings?\s+i)\b", re.I)
# The coordinator's ruling (26 Dec 2026): "promoter" is required; a personal, gold, margin or broker pledge is another thing.
PROMOTER = re.compile(r"\bpromoters?\b|\bpromoter group\b", re.I)
OTHER_PLEDGE = re.compile(r"\bgold\b|\bbrokers?\b|\bpersonal\b", re.I)      # a promoter's margin pledge is still a promoter pledge
SIX = 6
MOST_OF_ONE = 4
KINDS = ("pledge", "pledge_release", "invocation")
LEFT_OUT_MODES = ("off market", "inter-se transfer", "gift")
WHAT = {"pledge": "Pledge", "pledge_release": "Pledge release", "invocation": "Pledge invocation", "sale": "Sale"}
WHO = {"promoter": "Promoter", "promoter_group": "Promoter group"}
GLOSS_PLEDGE = "Promoter holding and promoter pledge"
SOURCE = "FinLit insider filings"
NOT_ADVICE = "These describe what was disclosed; FinLit does not read a filing as a signal."


def asks_pledges(question: str, page_symbol: Optional[str] = None) -> bool:
    """A question about what promoter pledges or sales tell an investor, or for cases of them, naming no company and asking no screen, figure,
    forecast or advice. Pure: tested."""
    q = " ".join((question or "").split())
    if not q or len(q) > 220 or NOT_THIS.search(q):
        return False
    if F.how_calculated(q) or F.reversed_rank(q):
        return False                         # "how is it calculated" is the Glossary's; "the lowest pledges" is a list ask (the coordinator, 26 Dec 2026)
    if not (PLEDGE.search(q) or SELLING.search(q)) or not TELLS.search(q):
        return False
    if not PROMOTER.search(q) or F.mine(q) or F.abroad(q) or F.fund(q) or OTHER_PLEDGE.search(q):
        return False                         # the promoters' pledge only: not the member's own, a gold or broker pledge, a fund, another country
    if page_symbol and not re.search(r"\b(?:examples?|cases?|investors?)\b", q, re.I):
        return False                         # on a company's page, "what does the pledge show?" is about that company
    return True


def _pct(v: Any) -> Optional[str]:
    return f"{float(v):.2f}%" if isinstance(v, (int, float)) else None


def _shares(v: Any) -> str:
    return f"{int(v):,}" if isinstance(v, (int, float)) else "not stated"


def _day(iso: Any) -> str:
    from datetime import date
    try:
        return day_text(date.fromisoformat(str(iso)[:10]))
    except ValueError:
        return str(iso or "not dated")


def pick(pledges: Sequence[Dict[str, Any]], sales: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Up to six cases, newest first, both kinds where held: at most four of one kind while the other has more to give. Pure: tested."""
    k_p, k_s = min(len(pledges), MOST_OF_ONE), min(len(sales), MOST_OF_ONE)
    while k_p + k_s > SIX:                   # four and four, or four and three: the older of the two last cases gives way
        if str(pledges[k_p - 1].get("filed") or "") <= str(sales[k_s - 1].get("filed") or ""):
            k_p -= 1
        else:
            k_s -= 1
    while k_p + k_s < SIX and (k_p < len(pledges) or k_s < len(sales)):
        if k_p < len(pledges):
            k_p += 1
        else:
            k_s += 1
    rows = list(pledges[:k_p]) + list(sales[:k_s])
    return sorted(rows, key=lambda r: (str(r.get("filed") or ""), r.get("id") or 0), reverse=True)


def row_line(r: Dict[str, Any]) -> str:
    who = WHO.get(str(r.get("category") or "").lower()) or (str(r.get("category") or "").replace("_", " ").capitalize() or "Promoter")
    what = WHAT.get(str(r.get("how") or ""), str(r.get("how") or "").replace("_", " ").capitalize())
    if r.get("how") == "sale":
        what += f" ({r['mode']})" if r.get("mode") else " (mode not stated)"
    b, a = _pct(r.get("beforePct")), _pct(r.get("afterPct"))
    held = f"{b} → {a}" if b and a else "not stated"
    co = str(r.get("company") or r.get("symbol") or "")
    if r.get("symbol") and r.get("symbol") not in co:
        co += f" ({r['symbol']})"
    link = f"[filing]({r['link']})" if str(r.get("link") or "").startswith("http") else "not linked"
    return f"| {_day(r.get('filed'))} | {co} | {who} | {what} | {_shares(r.get('shares'))} | {held} | {link} |"


FOLLOW_SCREEN = "Which Nifty 500 companies' promoter pledge rose more than 5 percentage points last quarter?"   # the shareholding screen's wording


def card_parts(rows: Sequence[Dict[str, Any]], gloss: Dict[str, Dict[str, Any]], read_pledges: bool = True, read_sales: bool = True) -> A.Parts:
    """The card's parts from the cases and the Glossary entries. A kind that could not be read is said so, and never counted as none: the
    table then covers only the kind that was read. Pure: tested."""
    from .cards import _gkey
    pl = gloss.get(_gkey(GLOSS_PLEDGE)) or {}
    pro = gloss.get(_gkey("Promoter")) or {}
    inv = gloss.get(_gkey("Pledge invocation")) or {}
    cite = f"[FinLit Glossary: {pl.get('term') or GLOSS_PLEDGE}]"
    lead = ("What a pledge shows: part of the promoters' holding is security for a loan, and a fall in price can lead lenders to sell it, which "
            f"can push the price down further {cite}. That is why a rising pledged share is widely watched.")
    points = ["What a sale shows: who sold, how much and when, as filed with the exchange. The filing does not give the reason, and reasons vary, "
              f"so FinLit does not read one in. [{SOURCE}]"]
    if pl.get("meaning"):
        points.append(f"{pl['meaning']} {cite}")
    if pro.get("meaning"):
        points.append(f"Promoter: {pro['meaning']} [FinLit Glossary: {pro.get('term')}]")
    table: List[str] = []
    kinds = ("promoter pledges, releases, invocations and sales" if read_pledges and read_sales
             else "promoter pledges, releases and invocations" if read_pledges else "promoter sales")
    unread = ("" if read_pledges and read_sales else
              f"FinLit's insider filings could not be read just now for promoter {'sales' if read_pledges else 'pledges, releases and invocations'}, "
              "so they are not shown.")
    if unread:
        points.append(f"{unread} [{SOURCE}]")
    if rows:
        days = sorted(str(r.get("filed") or "")[:10] for r in rows if r.get("filed"))
        span = f"filed {_day(days[0])} to {_day(days[-1])}" if days and days[0] != days[-1] else (f"filed {_day(days[0])}" if days else "")
        n = len(rows)
        table = [f"The latest {n} {kinds if n != 1 else kinds.replace('pledges', 'pledge', 1)} in FinLit's insider filings, newest first"
                 + (f" ({span})" if span else "") + (f"; only {n} are held" if n < SIX else "") + ":",
                 "| Filed | Company | Who (as filed) | What | Shares | Holding before → after | Filing |", "|---|---|---|---|---|---|---|"]
        table += [row_line(r) for r in rows]
        table.append(f"Source: {SOURCE} (SEBI Form C and Regulation 29 disclosures filed with the exchange, each checked by the form's own sum). "
                     "Sales leave out inter-se transfers, gifts and off-market moves within the promoter group: they are not sales to the public; "
                     "a sale whose filing states no mode is shown as such. "
                     "FinLit does not hold the separate SAST encumbrance disclosures (Regulation 31), so a pledge filed only there is not shown.")
    elif read_pledges and read_sales:
        points.append(f"No promoter pledge, pledge release, pledge invocation or sale is in FinLit's insider filings yet. [{SOURCE}]")
    else:
        points.append(f"No {kinds} are in FinLit's insider filings yet. [{SOURCE}]")       # only the kind that was read; the other is said above
    meaning = []
    if inv.get("meaning"):
        meaning.append(f"Pledge invocation: {inv['meaning']} [FinLit Glossary: {inv.get('term')}]")
    meaning.append(f"Pledge release: the lender returns the pledged shares to the promoter; it is filed with the exchange the same way. [{SOURCE}]")
    context = ["A company's own record: its promoter shares pledged (% of promoter shares) by quarter is in the ownership section of its FinLit "
               "company report. [FinLit company report, ownership]",
               f"{NOT_ADVICE} [{SOURCE}]"]
    return A.Parts(lead=lead, lead_points=points, table=table, meaning=meaning[:A.MOST["meaning"]], context=context,
                   followups=["What is a pledge invocation?", FOLLOW_SCREEN])


async def _rows(gw: Any, params: Dict[str, str]) -> Tuple[List[Dict[str, Any]], bool]:
    from .tools import ToolError
    try:
        data = await gw.json("/api/insider", params, subject="The insider filings")
    except ToolError:
        return [], False
    return [r for r in ((data or {}).get("rows") or []) if isinstance(r, dict)], True


async def pledge_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask; a company named; the filings could not be read)."""
    if not asks_pledges(question, page_symbol):
        return None
    names, symbols = await C.load(gw)
    if C.find(question, names, symbols, limit=1):
        return None                          # one company's pledge is that company's figure, not this card
    pledges, ok_p = await _rows(gw, {"promoter": "true", "how": ",".join(KINDS), "limit": str(SIX)})
    sales, ok_s = await _rows(gw, {"promoter": "true", "how": "sale", "not_mode": ",".join(LEFT_OUT_MODES), "limit": str(SIX)})
    if not ok_p and not ok_s:
        return None
    from .cards import glossary_index
    parts = card_parts(pick(pledges, sales), glossary_index(), ok_p, ok_s)
    card = {"kind": "pledges", "text": A.render(parts),
            "pages": [{"to": "/glossary#promoter-holding-and-promoter-pledge", "label": "Glossary: Promoter holding and promoter pledge"}],
            "sources": ["get_insider_trades", "lookup_glossary"], "shared": False}
    if A.enabled():
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
