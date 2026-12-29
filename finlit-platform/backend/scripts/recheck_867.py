"""Task #867: grade the owner's recheck FINAL REPORT in one step (finlit/ask/recheck867.py). Reads a file, prints; no network, no writes.

    python scripts/recheck_867.py report.md --version <sha> [--when "2026-12-23 07:30 UTC"] [--answers answers.json] [--json]

answers.json (optional): {"<check id>": "<the whole answer text>"}; a whole answer is checked in place of the row's excerpt.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.ask import recheck867  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--version", default="")
    ap.add_argument("--when", default=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    ap.add_argument("--answers")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    answers = json.loads(Path(a.answers).read_text(encoding="utf-8")) if a.answers else None
    out = recheck867.grade(Path(a.report).read_text(encoding="utf-8"), answers=answers, version=a.version, when=a.when)
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(recheck867.table(out))
        print()
        print(out["note"])
    return 0 if out["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
