"""Export FinLit's training pairs as JSON lines (FinLit AI plan F1 -> F7, task #782).

    python -m scripts.export_training_pairs OUT.jsonl [--feature doc-articles] [--verdict passed] [--since 2026-12-01]

Reads training_pairs (finlit/ai/pairs.py) from the database in DATABASE_URL, oldest first, and writes one JSON object a line: feature, model,
made, verdict, grade, refs, input, output. Read-only: nothing in the database changes. The same lines come from GET /api/admin/ai-pairs/export."""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

import asyncpg

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from finlit.ai import pairs  # noqa: E402


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--feature", default="")
    ap.add_argument("--verdict", default="", choices=["", *pairs.VERDICTS])
    ap.add_argument("--since", default=None)
    a = ap.parse_args()
    pool = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=2)
    n = 0
    try:
        with open(a.out, "w", encoding="utf-8") as f:
            async for line in pairs.export(pool, a.feature, a.verdict, a.since):
                f.write(line)
                n += 1
    finally:
        await pool.close()
    print(f"{n} pairs written to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
