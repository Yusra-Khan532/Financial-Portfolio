"""Task #862 (A3-auto), step f: the weekly coverage run (docs/finlit-ai/A3-AUTO.md, point 10). Pure: reads the deep reports in the checkout.

    python scripts/deep_coverage.py --out coverage.json [--before last-week.json]

Writes every deep report's questions answered and its gaps (learn/autowrite/coverage.py), prints the totals, the ten lowest, the gap kinds,
the bank buckets no aspect answers, and with --before the week's change: the lines posted on task #862 and handed to the A3 sessions through
the coordinator. No network, no database, nothing written but --out.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn.autowrite import coverage  # noqa: E402


def lines(s, change=None):
    q = s["questions"]
    out = [f"Coverage of {s['docs']} deep reports: {q['answered']} of {q['asked']} of the standard's questions answered ({q['pct']}%).",
           "Gaps: " + ", ".join(f"{k} {v}" for k, v in sorted(s["gap_kinds"].items())) + " (fact: the fact builder adds it; rewrite: the "
           "writer's text was held or not written; unaccounted: the audit fails the report).",
           "Lowest: " + "; ".join(f"{x['doc_id']} {x['pct']}%" for x in s["lowest"]) + ".",
           "Bank buckets no aspect answers: " + (", ".join(f"{b} ({n})" for b, n in s["unanswered_buckets"].items()) or "none") + "."]
    if change:
        out.append(f"This week: {change['total_pct'][0]}% to {change['total_pct'][1]}%; added {len(change['added'])} reports; "
                   f"{len(change['moved'])} moved" + (": " + "; ".join(f"{d} {v:+}" for d, v in list(change["moved"].items())[:10]) if change["moved"] else "") + ".")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--before")
    a = ap.parse_args()
    s = coverage.all_scores()
    Path(a.out).write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    change = coverage.weekly_change(json.loads(Path(a.before).read_text(encoding="utf-8")), s) if a.before else None
    print("\n".join(lines(s, change)))


if __name__ == "__main__":
    main()
