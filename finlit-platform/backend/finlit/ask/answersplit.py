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


SPLITS: Dict[str, Split] = {
    "TMCV": Split("", "Cars and Jaguar Land Rover are a separate listed company, Tata Motors Passenger Vehicles.", "Tata Motors Passenger Vehicles", "TMPV"),
    "TMPV": Split("2025-09-30", "Trucks and buses are a separate listed company, Tata Motors Commercial Vehicles.", "Tata Motors Commercial Vehicles", "TMCV", "2025-09-30", "separating its trucks business"),
    # FinLit Learn, Diversified Metals (20 Dec 2026): the demerger took effect on 1 May 2026; the quarters from Dec 2025 are held without what left
    "VEDL": Split("2025-12-31", "Its aluminium, power, oil and gas, and iron and steel businesses became separate companies on 1 May 2026.", "Vedanta Aluminium Metal", "VAML"),
}


def own_from(symbol: Any) -> str:
    s = SPLITS.get(str(symbol or ""))
    return s.quarter if s else ""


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
    if scope and s.says not in scope["text"] and D.words_in(f"{scope['text']} {s.says}", doc["cells"]) <= words:
        scope["text"] += " " + s.says
    ask = f"How were {s.other}{chr(39) if s.other.endswith('s') else chr(39) + 's'} latest results?"
    for b in blocks:
        if b["kind"] == "followups":
            b["items"] = [{"text": ask}, *b["items"][:2]]
    shown = any(s.other in str(b.get("text")) for b in blocks if b["kind"] == "scope")
    return {**doc, "blocks": blocks, **({"links": {**(doc.get("links") or {}), s.other: f"/stocks/{s.symbol}"}} if shown else {})}
