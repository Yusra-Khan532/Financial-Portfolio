"""Measure the Hindi "What changed" lines before the switch `hindi` goes on (FinLit AI plan D8 part 2).

    DATABASE_URL=... python scripts/hindi_measure.py [--n 50]

Read-only. Takes the newest N filing lines (doc_change, kind 'filing') and reports: how many have a Hindi line (one is kept only when its
figures match the English and it holds no call word), the figure check run again on every stored pair, and N pairs side by side for a person
who reads Hindi to judge. The switch goes on only after that read (the coordinator's rule: measured on 50 real lines first).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys

import asyncpg

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from finlit import hindi  # noqa: E402


def plain(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    a = ap.parse_args()
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        rows = await conn.fetch("SELECT doc_id, happened_on, text_html, text_hi FROM doc_change WHERE kind = 'filing' ORDER BY happened_on DESC, change_id DESC LIMIT $1", a.n)
    finally:
        await conn.close()
    with_hi = [r for r in rows if r["text_hi"]]
    recheck = sum(1 for r in with_hi if hindi.figures_match(r["text_html"], r["text_hi"]) and not hindi.advice_hi(r["text_hi"]))
    print(json.dumps({"lines": len(rows), "withHindi": len(with_hi), "figuresMatchOnRecheck": recheck}))
    for r in rows:
        print(f"\n{r['happened_on']} {r['doc_id']}\nEN: {plain(r['text_html'])}\nHI: {plain(r['text_hi']) if r['text_hi'] else '(none: the English is shown)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
