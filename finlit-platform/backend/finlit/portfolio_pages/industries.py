"""Your industries (task #929): the Sector Pulse reading of each industry a list is in, for the Equity portfolio's step and for New for you.

  readings(rel)          every industry of the live board: {slug: {slug, n, st, pv, w, us, up, of, rk, ranked, sec, week}}
                           st / pv  the state now, and the state last week when it changed since then (else None)
                           w / us   weeks in this state, and how many weeks a spell in this state usually lasts (the middle length of the finished
                                    spells of every industry in the stored year; None below FEW of them)
                           up / of  companies above their 20-week line of the companies counted ("stocks rising" on Sector Pulse)
                           rk       place among the ranked industries by return over 6 months (Sector Rotation)
  mine(rel, symbols)     {slug: [symbols]} for the shares that belong to an industry with a reading

Reads the nightly files of the live release only (sector_data); writes nothing. Gold and Platinum, as every sector reading (sector_api.opens_sectors):
the callers check it. Information only, not investment advice."""

from __future__ import annotations

from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import sector_data as sd
from ..sector_alerts import WORD
from ..sector_history import week_ends

FEW = 5            # finished spells needed before "usually about N weeks" is said
_kept: Tuple[Optional[str], Dict[str, Dict[str, Any]]] = (None, {})


def weekly(dates: List[str], codes: List[Any]) -> List[Any]:
    """The state at the close of each week, oldest first (the last one is the week so far)."""
    if not dates or len(dates) != len(codes):
        return []
    return [codes[i] for i in week_ends([str(d)[:10] for d in dates])]


def spells(states: List[Any]) -> List[Tuple[Any, int, bool, bool]]:
    """Runs of one state: (state, weeks, it starts inside the record, it has ended)."""
    out: List[List[Any]] = []
    for s in states:
        if out and out[-1][0] == s:
            out[-1][1] += 1
        else:
            out.append([s, 1])
    return [(s, n, i > 0, i < len(out) - 1) for i, (s, n) in enumerate(out)]


def _read(rel) -> Dict[str, Dict[str, Any]]:
    board = sd.read_json(rel / "sectors" / "_board.json")
    if not isinstance(board, dict):
        return {}
    rmap = sd.read_json(rel / "rotation" / "_map.json")
    ranks = {r["slug"]: r for r in (rmap or {}).get("rows", []) if isinstance(r, dict) and r.get("slug")} if isinstance(rmap, dict) else {}
    out: Dict[str, Dict[str, Any]] = {}
    ended: Dict[Any, List[int]] = {}
    for r in board.get("rows") or []:
        slug = str(r.get("slug") or "") if isinstance(r, dict) else ""
        if not slug or not sd.SLUG.match(slug):
            continue
        page = sd.read_json(rel / "sectors" / f"{slug}.json")
        hist = (page or {}).get("history") if isinstance(page, dict) else None
        runs = spells(weekly(list((hist or {}).get("dates") or []), list((hist or {}).get("state_code") or [])))
        for s, n, whole, over in runs:
            if s and whole and over:
                ended.setdefault(s, []).append(n)
        code = r.get("state_code")
        same = bool(runs) and runs[-1][0] == code
        above, counted = (r.get("breadth") or {}).get("above_20"), r.get("stocks_counted")
        rank = ranks.get(slug) or {}
        out[slug] = {"slug": slug, "n": r.get("name") or slug, "sec": r.get("sector"), "code": code, "st": WORD.get(code), "week": str(r.get("date") or board.get("date") or "")[:10] or None,
                     "w": runs[-1][1] if same else None, "pv": WORD.get(runs[-2][0]) if same and runs[-1][1] == 1 and len(runs) > 1 else None,
                     "up": round(above * counted / 100) if isinstance(above, (int, float)) and counted else None, "of": counted or None,
                     "rk": rank.get("rank"), "ranked": rank.get("ranked")}
    for x in out.values():
        past = ended.get(x["code"]) or []
        x["us"] = round(median(past)) if len(past) >= FEW else None
    return out


def readings(rel) -> Dict[str, Dict[str, Any]]:
    """The readings of the live release, worked out once for each release and kept in this process."""
    global _kept
    key = str(rel.resolve()) if rel is not None else None
    if key is None:
        return {}
    if _kept[0] != key:
        got = _read(rel)
        if not got:
            return {}
        _kept = (key, got)
    return _kept[1]


def mine(rel, symbols: Iterable[str]) -> Dict[str, List[str]]:
    from ..sector_api import _group_maps, _nse_classes   # imported here: sector_api is the web layer
    board = sd.read_json(rel / "sectors" / "_board.json") if rel is not None else None
    if not isinstance(board, dict):
        return {}
    by_ind, by_sec = _group_maps(board)
    cls = _nse_classes()
    out: Dict[str, List[str]] = {}
    for sym in symbols:
        if sym not in cls:
            continue
        ind, sec = cls[sym]
        hit = by_ind.get(ind) or (by_sec.get(sec) if sec else None)
        if hit:
            out.setdefault(hit["slug"], []).append(sym)
    return out


def table(rel, symbols: List[str]) -> Dict[str, Any]:
    """The step's answer: the industries of these shares, and the shares with no industry reading."""
    all_, groups = readings(rel), mine(rel, symbols)
    rows = [{**{k: v for k, v in all_[g].items() if k != "code"}, "sy": sy} for g, sy in groups.items() if g in all_]
    placed = {s for r in rows for s in r["sy"]}
    return {"rows": rows, "none": [s for s in symbols if s not in placed], "week": next((r["week"] for r in rows if r["week"]), None), "groups": len(all_)}
