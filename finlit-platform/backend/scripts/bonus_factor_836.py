"""Task #836: which stored company reports carry a dividend adjustment worked out with the old bonus factor? READ-ONLY.

Until task #836, normalize/events.py read a bonus ratio like a split (the larger side over the smaller), so a 1:1 bonus counted as factor 1 (it doubles
the shares: 2) and a 2:1 bonus as 2 (it is 3, or 1.5 if FinEdge wrote it the other way round). That factor was used for one thing only: a dividend
paid BEFORE a split or bonus whose adjustment FinEdge sent as missing or 0 (events._fill_missing_adjustments). FinEdge's own valid adjustments were
never changed.

For every stored `events` section that holds a bonus, this script re-derives each dividend's adjustment twice, as if FinEdge had left it out: with
the old reading of the factor and with the new one. A dividend is listed when its STORED adjusted amount equals the old reading's result and the
new reading gives something else: that adjustment was most probably filled in by the old rule. (A dividend whose stored figure is FinEdge's own
valid adjustment almost never equals the old reading's result, because the old factor is wrong.)

    python scripts/bonus_factor_836.py                 # the server's database (DATABASE_URL), only SELECTs
    python scripts/bonus_factor_836.py --json out.json

It only reads (one SELECT over the events sections that mention a bonus, in batches of 200), changes nothing, and calls no provider. Run it in the
quiet window (21:30 to 23:00 IST). Nothing needs recomputing by hand: the events section is rebuilt from the provider's answer every time a report
is rebuilt (snapshot.build -> events.corporate_actions), so each listed company is corrected at its next nightly reload once this fix is live; the
list says which reports to look at afterwards.
"""
from __future__ import annotations

import argparse
import asyncio
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.normalize import events  # noqa: E402

BONUS_SQL = ("SELECT symbol, statement, body FROM snapshots WHERE section = 'events' AND body ~ '\"type\":\\s*\"bonus\"' "
             "ORDER BY symbol, statement LIMIT $1 OFFSET $2")
BATCH = 200


def old_ratio_factor(ratio: Any, kind: str = "split") -> Optional[float]:
    """The rule before task #836: the larger side over the smaller, whatever the action."""
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(ratio or ""))][:2]
    if len(nums) != 2 or min(nums) <= 0:
        return None
    return max(nums) / min(nums)


def _refill(actions: List[dict], i: int, rule) -> float:
    """Dividend i's adjusted amount as _fill_missing_adjustments would work it out if FinEdge had left it out, with `rule` as the factor reader."""
    acts = copy.deepcopy(actions)
    acts[i]["adjustedAmount"] = 0
    saved = events._ratio_factor
    events._ratio_factor = rule
    try:
        events._fill_missing_adjustments(acts)
    finally:
        events._ratio_factor = saved
    return acts[i].get("adjustedAmount") or 0


def affected(actions: List[dict]) -> List[Dict[str, Any]]:
    """The dividends of one company whose stored adjustment matches the old rule's result and not the new one's."""
    out = []
    bonuses = [a for a in actions if a.get("type") == "bonus"]
    if not bonuses:
        return out
    for i, d in enumerate(actions):
        if not str(d.get("type") or "").endswith("dividend") or not (d.get("amount") or 0) > 0:
            continue
        if not any(b["date"] > d["date"] for b in bonuses):
            continue                                                      # no bonus after it: the factor never touched it
        stored = d.get("adjustedAmount") or 0
        old, new = _refill(actions, i, old_ratio_factor), _refill(actions, i, events._ratio_factor)
        if abs(old - new) > 1e-4 and abs(stored - old) <= 1e-4:
            out.append({"date": d["date"], "amount": d["amount"], "stored": stored, "oldRule": old, "newRule": new or None,
                        "bonuses": [f"{b['date']} {b.get('ratio')}" for b in bonuses if b["date"] > d["date"]]})
    return out


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", default=None, help="also write the list to this file")
    args = ap.parse_args()
    import asyncpg
    from finlit.config import get_settings
    conn = await asyncpg.connect(get_settings().database_url)
    seen = with_bonus = 0
    found: Dict[str, List[Dict[str, Any]]] = {}
    try:
        async with conn.transaction(readonly=True):   # the database refuses any write inside it
            offset = 0
            while True:
                rows = await conn.fetch(BONUS_SQL, BATCH, offset)
                if not rows:
                    break
                offset += len(rows)
                for r in rows:
                    seen += 1
                    try:
                        acts = (json.loads(r["body"]) or {}).get("actions") or []
                    except (TypeError, ValueError):
                        continue
                    with_bonus += 1
                    hit = affected(acts)
                    if hit:
                        found[f"{r['symbol']} ({r['statement']})"] = hit
    finally:
        await conn.close()
    print(f"events sections that mention a bonus: {seen} (read: {with_bonus})")
    print(f"reports with a dividend adjustment filled by the old bonus factor: {len(found)} ({sum(len(v) for v in found.values())} dividends)")
    for k, v in sorted(found.items()):
        print(f"  {k}: " + "; ".join(f"{x['date']} Rs {x['amount']} stored {x['stored']} (new rule {x['newRule']}) after bonus {', '.join(x['bonuses'])}" for x in v))
    if args.json:
        Path(args.json).write_text(json.dumps(found, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
