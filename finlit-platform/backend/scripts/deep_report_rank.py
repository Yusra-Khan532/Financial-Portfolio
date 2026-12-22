"""Task #776 (FinLit AI plan A3): the order the 227 deep reports are written in, shared by the A3 sessions.

    python scripts/deep_report_rank.py [--base https://finlitventures.com] [--out ../docs/learn-deep/A3-RANKING.md]

The 227 are every family-A Learn doc with a Full report (finlit/learn/tree: macro sectors, sectors, industries and basic industries). Each is
ranked by the total market value of its companies, the companies learn/groups.py places in it (FinLit's classification table, the one the
nightly live figures read), market values from /api/screener/universe; ties (a macro sector and a sector holding the same companies) by doc_id.
One session takes the odd ranks, the other the even ones; the five pilot reports (task #754) are marked done. Read-only: GET requests to the
public site.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"


def rank(rows: List[Dict[str, Any]], cls: Dict[str, Dict[str, Any]], extra: bool = False) -> List[Dict[str, Any]]:
    """The docs with a Full report in value order; `extra` (task #862): instead the family-A docs with no Full report yet (A3-extra)."""
    from finlit.learn import groups, pack, tree
    from finlit.learn import measures
    rows = measures.once([dict(r, isin=r.get("isin") or (cls.get(r["symbol"]) or {}).get("isin")) for r in rows])   # one company, one count
    cap = {r["symbol"]: r.get("market_cap") or 0 for r in rows}
    # a Full report in the team's own pack: tree's full_report also counts a session's hand-written deep report (A3-even-2, ranks 228-245),
    # which is an A3-extra doc's first and never moves it into the 227
    team = {k[0] for k in pack._index() if k[1] == "full"}
    out = []
    for d in tree.by_id().values():
        if d.get("family") != "A" or (d["doc_id"] in team) == extra:
            continue
        g = groups.of(d)
        syms = groups.members(g, cap, cls)
        out.append({"doc_id": d["doc_id"], "name": d["name"], "level": g["level"], "companies": len(syms),
                    "value_cr": round(sum(cap[s] for s in syms)), "deep": (DEEP / f"{d['doc_id']}.json").exists(),
                    "redirect": bool(d.get("canonical"))})       # a sub whose page redirects to its industry: the industry's report covers it
    out.sort(key=lambda x: (-x["value_cr"], x["doc_id"]))
    for i, x in enumerate(out, 1):
        x["rank"] = i
    return out


def main() -> None:
    from deep_report_facts import classify, get, inr
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://finlitventures.com")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "A3-RANKING.md"))
    ap.add_argument("--json", help="also write the ranking as JSON here")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    uni = get(base, "/api/screener/universe")
    rows = uni["rows"]
    cls = classify(base, [r["symbol"] for r in rows])
    got = rank(rows, cls)
    if a.json:
        Path(a.json).write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"| {x['rank']} | {'odd' if x['rank'] % 2 else 'even'} | `{x['doc_id']}` | {x['name']} | {x['level']} | {x['companies']} | "
             f"{inr(x['value_cr'])} | {'deep' if x['deep'] else 'redirect' if x.get('redirect') else ''} |" for x in got]
    head = (f"# A3: the order of the 227 deep reports\n\nMade by `backend/scripts/deep_report_rank.py` from {base}/api/screener/universe "
            f"(prices of {uni.get('as_of')}) and FinLit's classification table (learn/groups.py). The odd ranks are one A3 session's queue, the even "
            "ranks the other's (FinLit AI plan, A3); `deep` marks a doc whose deep report is in `backend/finlit/learn/data/deep/`, and `redirect` a sub-industry whose page "
            "redirects to its industry, whose report covers it (never written on its own). The order is "
            "fixed on the day it was made so the two queues never overlap; re-running it later moves the ranks with prices.\n\n"
            "| Rank | Queue | Doc | Name | Level | Companies | Value (₹ Cr) | Status |\n|---|---|---|---|---|---|---|---|\n")
    Path(a.out).write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    print(a.out, len(got), "docs,", sum(1 for x in got if x["deep"]), "deep")


if __name__ == "__main__":
    main()
