"""The weekly drift check of the Global Desk's sources (docs/WORLD.md, Part 22; .github/workflows/world-drift.yml).

Asks every source that has an adapter once, from GitHub's machines (outside AWS), and reads the answer through the same adapter the site uses.
A source whose layout changed answers with nothing the adapter can read, and is listed. No database, no keys, nothing stored.

    python -m finlit.world.drift            the sources in use (status active); exit 1 if any of them fails
    python -m finlit.world.drift --all      also the planned sources with an adapter (listed, never a failure: their part is not built yet)

The table goes to the workflow's summary page (GITHUB_STEP_SUMMARY) when it runs on Actions.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List

from . import register
from .adapters import SourceError, adapter_for
from .adapters.http import Http


async def check(include_planned: bool = False) -> List[Dict[str, Any]]:
    rows = [{**s, "grp": s["group"], "enabled": True} for s in register.seed() if s["status"] != "retired"]
    rows = [r for r in rows if adapter_for(r) and (include_planned or r["status"] == "active")]
    now = datetime.now(timezone.utc)
    out: List[Dict[str, Any]] = []
    async with Http(gap_s=1.0) as http:
        for r in rows:
            try:
                items = await adapter_for(r).collect(http, r)
                newest = max(i.as_of for i in items)
                age_h = register.age_h(r, newest, now)    # weekend hours do not count for a business-day source
                out.append({"id": r["id"], "status": r["status"], "ok": True, "items": len(items), "newest": newest.isoformat(timespec="minutes"),
                            "note": "" if age_h <= r["max_age_h"] else f"newest item {age_h:.0f} h old (stale after {r['max_age_h']} h)"})
            except Exception as e:
                why = str(e) if isinstance(e, SourceError) else f"the adapter failed ({type(e).__name__}: {e})"
                out.append({"id": r["id"], "status": r["status"], "ok": False, "items": 0, "newest": "", "note": why[:200]})
    return out


def table(rows: List[Dict[str, Any]]) -> str:
    lines = ["| Source | In use | Answer | Items | Newest | Note |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {'yes' if r['status'] == 'active' else 'planned'} | {'read' if r['ok'] else '**failed**'} | {r['items']} | {r['newest']} | {r['note']} |")
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--all", action="store_true", help="also the planned sources with an adapter")
    a = p.parse_args(argv)
    rows = asyncio.run(check(a.all))
    text = table(rows)
    print(text)
    bad = [r["id"] for r in rows if not r["ok"] and r["status"] == "active"]
    summary = f"\n\n{len(rows)} source(s) asked; {sum(r['ok'] for r in rows)} read. " + (f"In use and failing: {', '.join(bad)}." if bad else "Every source in use read cleanly.")
    print(summary.strip())
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write("## Global Desk sources: weekly drift check\n\n" + text + summary + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
