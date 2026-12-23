"""Task #862 (A3-auto, step c): which deep report the pipeline writes next (docs/finlit-ai/A3-AUTO.md, point 1).

    rows = ranking()                       the 227 docs of docs/learn-deep/A3-RANKING.md, in rank order
    queue(published, written_recently)     the docs the pipeline may write, in order: not yet deep, not a session's, not written lately
    shadow_ids()                           the session-written reports the shadow run writes beside (step d)

Never a doc a session is writing: the A3 sessions hold the odd ranks up to SESSION_RANKS["odd"] and the even ranks up to SESSION_RANKS["even"]
(20 Dec 2026, 13:10 UTC: odd to 143, even to 56; HANDOVER and task #796; 21 Dec 2026, 06:00 UTC: even to 78, data-even taking ranks 58-72 and the spares 74-78; 21 Dec 2026, 07:30 UTC: every even rank to 226, the last, split between
data-even and A3-even-2, with A12b's, so the pipeline writes no even rank unless the coordinator frees one; 21 Dec 2026, 12:00 UTC: odd 145-195 A3-odd and 197-225 A3-odd-2 but 219,
named in SESSION_HOLDS; 21 Dec 2026, 22:08 UTC: the A3-extra ranks of queue "auto" too, 228-245 A3-even-2, 246-263 data-even, 264-273 A3-odd-2
and 274-282 A12b, also in SESSION_HOLDS; moved again on 23 Dec 2026, see SESSION_HOLDS), and any doc with a deep report on main. When a session takes more ranks, the
coordinator moves these numbers in a pull request. Rewrites (a C1 flag, a C2 line) come after the new docs, and only of docs the pipeline itself
published: a session's report is rewritten by its session.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

from .. import pack, tree

# the order of docs/learn-deep/A3-RANKING.md, kept in the package (the server's image holds no docs/ folder); a test keeps the two the same
RANKING = Path(__file__).resolve().parents[1] / "data" / "a3_ranking.json"
SESSION_RANKS = {"odd": 143, "even": 226}
# ranks a named session holds above SESSION_RANKS (the coordinator, 21 Dec 2026, 12:00 UTC): (session, queue, first, last, ranks left to the pipeline)
# 21 Dec 2026, 22:08 UTC (the coordinator): every A3-extra rank (queue "auto", 228-282) is hand-written by a named session, so the pipeline skips them
# 23 Dec 2026, 09:00 UTC (the coordinator; the owner: every deep report done today): the 16 auto ranks still unwritten are split again.
# A3-even-2 keeps 233, 240, 241 and 242 (written, waiting for #2082); 235 and 237 go to the pipeline (A3-auto); 243 and 245, and 274 and 276,
# to data-even; 277-282 to A3-even-2. The first matching row wins.
SESSION_HOLDS = (("A3-odd", "odd", 145, 195, ()), ("A3-odd-2", "odd", 197, 225, (219,)),
                 ("data-even", "auto", 243, 245, (244,)), ("A3-even-2", "auto", 228, 245, (235, 237)),
                 ("data-even", "auto", 246, 263, ()), ("A3-odd-2", "auto", 264, 273, ()),
                 ("data-even", "auto", 274, 276, (275,)), ("A3-even-2", "auto", 277, 282, (278,)), ("A12b", "auto", 274, 282, ()))


def holder(row: Dict[str, Any], ranks: Dict[str, int] = SESSION_RANKS, holds=SESSION_HOLDS) -> Optional[str]:
    """The A3 session that holds the doc's rank ("an A3 session" below SESSION_RANKS, else the named session), or None."""
    if row["rank"] <= ranks.get(row["queue"], 0):
        return "an A3 session"
    return next((who for who, q, lo, hi, left in holds if q == row["queue"] and lo <= row["rank"] <= hi and row["rank"] not in left), None)


@lru_cache(maxsize=1)
def ranking() -> List[Dict[str, Any]]:
    """The 227 docs in rank order: rank, queue (odd / even), doc_id, name, level; status "deep" when a session's report is on main."""
    if not RANKING.is_file():
        return []
    deep = set(pack.deep_ids())
    return [{"rank": r[0], "queue": r[1], "doc_id": r[2], "name": r[3], "level": r[4], "status": "deep" if r[2] in deep else ""}
            for r in json.loads(RANKING.read_text(encoding="utf-8"))["rows"]]


def session_holds(row: Dict[str, Any], ranks: Dict[str, int] = SESSION_RANKS, holds=SESSION_HOLDS) -> bool:
    return holder(row, ranks, holds) is not None


def queue(published: Iterable[str] = (), recent: Iterable[str] = (), rows: Optional[List[Dict[str, Any]]] = None,
          ranks: Dict[str, int] = SESSION_RANKS, deep: Optional[Iterable[str]] = None, holds=SESSION_HOLDS) -> List[Dict[str, Any]]:
    """The docs the pipeline may write next, in rank order, each with why it is in the queue ("new"). Empty while every rank is a session's
    (21 Dec 2026, 22:08 UTC: the A3-extra ranks too); `holds` lets a test ask the queue in a fixed state."""
    rows = ranking() if rows is None else rows
    skip: Set[str] = set(deep if deep is not None else pack.deep_ids()) | set(published) | set(recent)
    return [dict(r, why="new") for r in rows if r["doc_id"] not in skip and r["status"] != "deep" and not session_holds(r, ranks, holds)
            and not redirected(r["doc_id"])]


def redirected(doc_id: str) -> Optional[str]:
    """The industry page a single-child sub-industry's page redirects to (tree `canonical`), else None. Its report would sit unseen behind
    the redirect, so the pipeline writes the industry's report instead, with the facts built at industry level (A14 and the coordinator,
    21 Dec 2026; tests/test_learn_890_deep_redirect.py guards the deep files)."""
    return (tree.by_id().get(doc_id) or {}).get("canonical") or None


def shadow_ids(written_by_sessions: Iterable[str]) -> List[str]:
    """The session-written reports, in rank order (the shadow run writes its own beside each and compares)."""
    have = set(written_by_sessions)
    return [r["doc_id"] for r in ranking() if r["doc_id"] in have]


def why_not(doc_id: str, published: Iterable[str] = (), ranks: Dict[str, int] = SESSION_RANKS) -> Optional[str]:
    """Why a doc is not in the queue, in plain words (the Console panel), or None when it is."""
    row = next((r for r in ranking() if r["doc_id"] == doc_id), None)
    if row is None:
        return "not one of the 227 docs of A3-RANKING.md"
    if doc_id in pack.deep_ids() or row["status"] == "deep":
        return "a session's deep report is on main"
    if session_holds(row, ranks):
        return f"rank {row['rank']} ({row['queue']}) is held by {holder(row, ranks)}"
    if redirected(doc_id):
        return f"its page redirects to its industry ({redirected(doc_id)}): the industry's report is written instead"
    if doc_id in set(published):
        return "the pipeline's report is published"
    return None
