"""Narrowing the official wire's catch-all sources at the source (task #646, docs/WORLD.md D110).

The owner, 10 Dec 2026: "most of the government portal related news is there ... that should be not be there." Some sources the wire reads
publish everything a government or a newswire puts out. Where the source itself says what an item is (the ministry of a PIB release, the policy
area of a European Commission release, the company that filed an 8-K or issued a press release), the wire stores only the items of the kinds
that move markets; the others are counted, never stored. Headline wording is not judged here: that is the market gate's work on read
(world/market_gate.py, D109), so a rule change there applies at once and nothing is lost for good.

  pib-rss          the economic ministries, the Cabinet and NITI Aayog only (PIB_ECONOMIC), when the release page names the ministry; a
                   release whose ministry is not known is stored and the gate judges its headline
  eu-presscorner   the policy areas of trade, customs, competition (mergers, State aid), the economy and finance, industry, energy and climate
                   (EU_AREAS), when the feed gives them
  sec-8k           filings by a mapped global peer of an Indian sector (market_gate PEERS) only
  prnewswire, globenewswire, businesswire
                   press releases that name a mapped global peer only

Already narrowed in their addresses before this task, and unchanged: GOV.UK (HM Treasury and the Department for Business and Trade) and the
Federal Register (the trade, export-control and sanctions agencies, adapters/official.py TRADE_AGENCIES). Describes; never advises.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, Mapping, Optional, Tuple

PIB_ECONOMIC = ("finance", "commerce", "petroleum", "power", "new and renewable energy", "coal", "mines", "steel", "heavy industries",
                "corporate affairs", "road transport", "railways", "ports, shipping", "shipping", "civil aviation", "electronics",
                "communications", "telecommunications", "chemicals", "fertilizers", "pharmaceuticals", "agriculture", "consumer affairs",
                "food processing", "textiles", "micro, small and medium", "msme", "statistics", "cabinet", "niti aayog", "housing and urban",
                "economic affairs", "revenue", "expenditure", "financial services", "investment and public asset", "dipam", "dpiit",
                "industrial policy", "promotion of industry")
EU_AREAS = frozenset(("TRADEPOL", "CUSTOMS", "COMPETY", "MERGERS", "STATAID", "ECOMONAFF", "FINSTAB", "BUDFINPROG", "BUSINDUS", "GROWTH",
                      "COMPETITIVE", "ENERGY", "CLIMACTION", "TAXATION", "TAXUD", "DIGAG", "TECH", "TRANSPORT"))
PEER_ONLY = frozenset(("sec-8k", "prnewswire", "globenewswire", "businesswire"))
SOURCES = frozenset(("pib-rss", "eu-presscorner")) | PEER_ONLY
REASONS = {
    "pib-ministry": "a PIB release of a ministry outside the economic ministries",
    "eu-area": "a European Commission release outside trade, competition, energy and the economy",
    "not-a-peer": "a filing or press release by a company that is not a mapped global peer of an Indian sector",
}
_SUFFIX = re.compile(r"\b(inc|incorporated|corp|corporation|co|company|plc|ltd|limited|ag|se|sa|nv|n v|holdings?|group|the|class [a-c])\b")
_WORD = re.compile(r"[^\W_]+", re.U)


def _norm(text: str) -> str:
    return " ".join(_WORD.findall(_SUFFIX.sub(" ", (text or "").lower().replace("&", " and "))))


@lru_cache(maxsize=1)
def peer_names() -> Tuple[frozenset, Tuple[str, ...]]:
    """(the peers' names and plain aliases in normal form, the same as whole-word phrases for a headline), from Part 2's companies."""
    from . import entity_data as ED
    from .gate_data import PEERS
    names = set()
    for e in ED.FOREIGN_COMPANIES:
        if e["id"] not in PEERS:
            continue
        for a in (e["name"],) + tuple(a for a in e.get("aliases") or () if isinstance(a, str)):
            n = _norm(a)
            if len(n.replace(" ", "")) >= 3:
                names.add(n)
    return frozenset(names), tuple(sorted(names, key=len, reverse=True))


def _phrase(text: str) -> str:
    return " " + " ".join(_WORD.findall((text or "").lower().replace("&", " and "))) + " "


def is_economic(ministry: str) -> bool:
    """A PIB ministry or office that is one of the economic ones (PIB_ECONOMIC, read as whole words: "Empowerment" is not "Power")."""
    m = _phrase(ministry)
    return any(_phrase(w) in m for w in PIB_ECONOMIC)


def is_peer_filer(title: str) -> bool:
    """An 8-K's filer ("CITIGROUP INC files 8-K: ...") is a mapped global peer."""
    filer = re.split(r"\s+files\s+8-K", title or "", maxsplit=1, flags=re.I)[0]
    return _norm(filer) in peer_names()[0]


def names_peer(title: str) -> bool:
    padded = " " + _norm(title) + " "
    return any(f" {n} " in padded for n in peer_names()[1])


def keep(source_id: str, title: str, extra: Optional[Mapping[str, Any]] = None) -> Tuple[bool, Optional[str]]:
    """(store it?, the reason code when not) for one item of a narrowed source; any other source is always stored."""
    x = extra or {}
    if source_id == "pib-rss":
        ministry = str(x.get("ministry") or "")
        if ministry.strip() and not is_economic(ministry):
            return False, "pib-ministry"
    elif source_id == "eu-presscorner":
        areas = {a.strip().upper() for a in x.get("areas") or () if a and a.strip()}
        if areas and not areas & EU_AREAS:
            return False, "eu-area"
    elif source_id == "sec-8k":
        if not is_peer_filer(title):
            return False, "not-a-peer"
    elif source_id in PEER_ONLY:
        if not names_peer(title):
            return False, "not-a-peer"
    return True, None


def areas_of(categories) -> list:
    """A Press Corner item's policy areas from its <category> lines ("POLICY_AREA=TRADEPOL,BUSINDUS")."""
    out = []
    for c in categories or ():
        c = str(c or "")
        if c.upper().startswith("POLICY_AREA="):
            out += [a.strip().upper() for a in c.split("=", 1)[1].split(",") if a.strip()]
    return out[:8]


DAY_KEY = "world:narrow:{day}"
DAY_S = 3 * 86400


async def count(redis: Any, day: str, source_id: str, reasons: Dict[str, int]) -> None:
    """Adds the day's counts of items left out at the source (the Console's "Not market-moving" view reads them)."""
    if redis is None or not reasons:
        return
    try:
        key = DAY_KEY.format(day=day)
        for code, n in reasons.items():
            await redis.hincrby(key, f"{source_id}|{code}", int(n))
        await redis.expire(key, DAY_S)
    except Exception:   # nosec B110 - the counts are a convenience; the items are left out either way
        pass


async def counts(redis: Any, days) -> Dict[str, Dict[str, int]]:
    """{source: {reason: n}} over the given IST days."""
    out: Dict[str, Dict[str, int]] = {}
    if redis is None:
        return out
    for day in days:
        try:
            raw = await redis.hgetall(DAY_KEY.format(day=day)) or {}
        except Exception:
            raw = {}
        for k, v in raw.items():
            k = k.decode() if isinstance(k, bytes) else str(k)
            src, _, code = k.partition("|")
            row = out.setdefault(src, {})
            row[code] = row.get(code, 0) + int(v)
    return out


__all__ = ["keep", "is_economic", "areas_of", "is_peer_filer", "names_peer", "count", "counts", "REASONS", "SOURCES", "PIB_ECONOMIC", "EU_AREAS"]
