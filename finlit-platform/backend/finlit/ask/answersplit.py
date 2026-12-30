"""Companies that split in two (or more), and figures from before the split that still hold what left (the coordinator, 27 Dec 2026).

A year-ago quarter that still holds a business since split off is no base for a change: Vedanta's sales did not "fall 33.9%", its aluminium, power, oil
and steel left. For the companies listed here the quarters before `quarter` (the first on the company's own basis) are not set against later ones, and
the answer says why. What each entry says is in FinLit's own reports or its company list; nothing is told from memory. For any other company the figures
themselves give it away (a result from discontinued operations in a later quarter and none in the earlier one), and the answer says the two may not be
like for like. Pure: tests/test_answer_split.py."""
from __future__ import annotations

from typing import Any, Dict, Mapping, NamedTuple, Optional, Sequence


class Split(NamedTuple):
    quarter: str           # the end of the first quarter held on the company's own basis; '' when every one is
    says: str              # the one line
    other: str             # the listed company that holds what is not in this one, by its name on FinLit's list
    symbol: str
    gone: str = ""         # the quarter whose result holds the gain on the separation, and what it came from
    gain: str = ""
    filing: Dict[str, Any] = {}          # where the line was read, when it is a company's own filing: the line then stands in a block of its own with that page
    apart: tuple = ()      # the years whose own figures hold what left on a line of its own, so that year alone stands beside a peer's
    older: str = ""        # what the quarters before `quarter` are, for the answer's scope: "still hold its ice cream business"


_KWIL = {"name": "Kwality Wall's (India), results release", "link": "/filing/3df7b9838022c167/2", "date": "2026-11-06", "page": 2}
_ENRIN = {"name": "Siemens Energy India, results filing", "link": "/filing/ca83e46c92f90985/4", "date": "2026-02-13", "page": 4}
SPLITS: Dict[str, Split] = {
    "TMCV": Split("", "Cars and Jaguar Land Rover are a separate listed company, Tata Motors Passenger Vehicles.", "Tata Motors Passenger Vehicles", "TMPV"),
    "TMPV": Split("2025-09-30", "Trucks and buses are a separate listed company, Tata Motors Commercial Vehicles.", "Tata Motors Commercial Vehicles", "TMCV", "2025-09-30", "separating its trucks business"),
    # FinLit Learn, Diversified Metals (20 Dec 2026): the demerger took effect on 1 May 2026; the quarters from Dec 2025 are held without what left
    "VEDL": Split("2025-12-31", "Its aluminium, power, oil and gas, and iron and steel businesses became separate companies on 1 May 2026.", "Vedanta Aluminium Metal", "VAML"),
    # read by RESULTS-READER in the companies' own filings (27 Dec 2026). Hindustan Unilever's Sep 2025 quarter is held as first filed, ice cream inside;
    # its Dec 2025 quarter has that business apart. Siemens Energy India's quarters are like for like, its first year is not a whole one.
    "KWIL": Split("2025-12-31", "The ice cream business came over from Hindustan Unilever when the demerger took effect on 1 Dec 2025; the company listed on 16 Feb 2026, and quarters before the demerger are pro forma.",
                  "Hindustan Unilever", "HINDUNILVR", filing=_KWIL, older="are pro forma"),
    "HINDUNILVR": Split("2025-12-31", "Its ice cream business moved to a separate company, Kwality Wall's (India), on 1 Dec 2025, listed since 16 Feb 2026.", "Kwality Wall's (India)", "KWIL",
                        "2025-12-31", "separating its ice cream business", _KWIL, older="still hold its ice cream business", apart=("FY26",)),
    "ENRIN": Split("", "Siemens Limited's energy business came over under a scheme the company law tribunal approved on 25 Mar 2025; the accounts count it from 7 Feb 2024, with the Dec 2024 quarter restated.",
                   "Siemens Limited", "SIEMENS", filing=_ENRIN),
    "SIEMENS": Split("2025-06-30", "Its energy business moved to a separate company, Siemens Energy India, under a scheme approved on 25 Mar 2025. FinLit compares from the Jun 2025 quarter, the first to start after the approval.", "Siemens Energy India", "ENRIN",
                     filing=_ENRIN, older="still hold its energy business"),
}


def one_year(symbol: Any, year: str) -> bool:
    """Whether a single year of the company may stand beside a peer's: always for one that did not split; for one that did, only a year whose own
    figures leave out what left (Hindustan Unilever's FY26: its sales are below the sum of its four quarters as first filed)."""
    s = SPLITS.get(str(symbol or ""))
    return s is None or year in s.apart


def own_from(symbol: Any) -> str:
    s = SPLITS.get(str(symbol or ""))
    return s.quarter if s else ""


def scope_line(symbol: str, first: str) -> str:
    """Why the quarters before `first`, the first on the company's own basis, are not set beside this one; '' for a company not listed here."""
    s = SPLITS.get(symbol)
    if not s:
        return ""
    return f"Quarters before {first} {s.older}" if s.older else f"{s.says.rstrip('.')}; quarters before {first} still hold them"


def across(symbol: str, first: Any, last: Any) -> bool:
    """Whether a company's years run from before its split to after it."""
    own = own_from(symbol)
    return bool(own) and str(first)[:10] < own <= str(last)[:10]


def left_at(symbol: str, end: Any) -> str:
    """What the gain from a business that left came from, in the quarter that holds it: "separating its trucks business"; '' for any other."""
    s = SPLITS.get(symbol)
    return s.gain if s and s.gone and s.gone == str(end)[:10] else ""


def left_between(ends: Sequence[Any], rows: Mapping[str, Any], then: Optional[int], now: int, material: float) -> Optional[int]:
    """The quarter after `then`, up to `now`, that holds a large result from a business sold or separated, where `then` holds none: the earlier
    quarter may still have it inside its sales. None when nothing of the kind is seen."""
    if then is None:
        return None
    gone, net = rows.get("discontinued_profit") or [], rows.get("net_profit") or []

    def at(vals: Sequence[Any], i: int) -> float:
        return float(vals[i]) if i < len(vals) and isinstance(vals[i], (int, float)) else 0.0
    if at(gone, then):
        return None
    return next((i for i in range(then + 1, now + 1) if at(gone, i) and abs(at(gone, i)) >= material * abs(at(net, i) or 1)), None)


def told(doc: Optional[Dict[str, Any]], symbol: str, words: int = 45) -> Optional[Dict[str, Any]]:
    """The one line in the document's scope, the other company's page behind its name, and a question on it among the follow-ups."""
    from . import answerdoc as D
    s = SPLITS.get(symbol)
    if not doc or not s or doc["type"] == "comparison":
        return doc
    blocks = [dict(b) for b in doc["blocks"]]
    scope = next((b for b in blocks if b["kind"] == "scope"), None)
    more: Dict[str, Any] = {}
    if s.filing and doc["type"] == "holders":              # who owns it, its dividends: nothing in them turns on the business that moved
        return doc
    if s.filing:                                           # its own block, after the scope, with the filing's page
        sources = next((b for b in blocks if b["kind"] == "sources"), None)
        if not scope or not sources:
            return doc
        sid = f"s{1 + max([int(str(x['id'])[1:]) for x in sources['items']] or [0])}"
        sources["items"] = [*sources["items"], {"id": sid, **s.filing}]
        blocks.insert(blocks.index(scope) + 1, {"kind": "howtoread", "title": "A business that moved", "text": s.says, "source": sid})
        more = {s.other: f"/stocks/{s.symbol}"}
    elif scope and s.says not in scope["text"] and D.words_in(f"{scope['text']} {s.says}", doc["cells"]) <= words:
        scope["text"] += " " + s.says
    ask = f"How were {s.other}{chr(39) if s.other.endswith('s') else chr(39) + 's'} latest results?"
    for b in blocks:
        if b["kind"] == "followups":
            b["items"] = [{"text": ask}, *b["items"][:2]]
    shown = any(s.other in str(b.get("text")) for b in blocks if b["kind"] == "scope")
    return {**doc, "blocks": blocks, **({"links": {**(doc.get("links") or {}), s.other: f"/stocks/{s.symbol}"}} if shown or more else {})}
