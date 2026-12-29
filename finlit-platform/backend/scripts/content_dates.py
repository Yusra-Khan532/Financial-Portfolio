"""Bring finlit/data/content_dates.json up to date (task #664, part 2): the day each glossary term, F&O Academy lesson or tool and tracked investor last changed.

    python scripts/content_dates.py              # entries whose text changed (or are new) get the day of the commit that changed them, or
                                                 # today (IST) when the change is not committed yet; removed ones are dropped
    python scripts/content_dates.py --from-git   # rebuild every date from the git history of the three source files (needs the full history)

Run it after changing a glossary term, an F&O lesson or a tracked investor; until then the changed page has no date in the sitemap (finlit/content_dates.py).
"""
from __future__ import annotations

import argparse
import json
import subprocess  # nosec B404 - git only, fixed arguments
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit import content_dates as cd  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
REL = {"glossary": "finlit/normalize/glossary_data.json", "fno": "finlit/data/fno_academy.json", "investors": "finlit/data/tracked_investors.json"}
BACKEND = Path(__file__).resolve().parents[1]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=BACKEND, check=True, capture_output=True, text=True).stdout  # nosec B603 B607 - fixed git arguments


def _at(commit: str, rel: str) -> dict:
    try:
        return json.loads(_git("show", f"{commit}:./{rel}"))
    except (subprocess.CalledProcessError, ValueError):
        return {}


def from_git() -> dict:
    """Walk every commit that touched any of the files, oldest first, and date each entry by the commit that last changed it (IST day)."""
    log = _git("log", "--reverse", "--format=%H %cI", "--", *REL.values()).split("\n")
    out: dict = {}
    for line in filter(None, log):
        commit, when = line.split(" ", 1)
        day = datetime.fromisoformat(when).astimezone(IST).date().isoformat()
        for path, entry in cd.entries(_at(commit, REL["glossary"]), _at(commit, REL["fno"]), _at(commit, REL["investors"])).items():
            d = cd.digest(entry)
            if path not in out or out[path][1] != d:
                out[path] = [day, d]
    return out


def _sources(commit: str) -> dict:
    return {p: cd.digest(e) for p, e in cd.entries(_at(commit, REL["glossary"]), _at(commit, REL["fno"]), _at(commit, REL["investors"])).items()}


def changed_on(pages: dict, today: str) -> dict:
    """{page: day} for pages {address: digest of its text now}: the day of the commit that gave it this text, today when that is not committed yet.
    A page whose text is the same in the oldest commit at hand of a clone without the full history is left out: its day is not known."""
    out: dict = {}
    left = dict(pages)
    log = [x.split(" ", 1) for x in _git("log", "--format=%H %cI", "--", *REL.values()).split("\n") if x]
    if not log:
        return {p: today for p in left}
    head = _sources("HEAD")
    out.update({p: today for p, d in left.items() if head.get(p) != d})
    left = {p: d for p, d in left.items() if p not in out}
    for i, (_, when) in enumerate(log):
        if not left:
            break
        before = _sources(log[i + 1][0]) if i + 1 < len(log) else {}
        if i + 1 == len(log) and _git("rev-parse", "--is-shallow-repository").strip() == "true":
            print(f"not dated (the clone's history is cut short; run git fetch --unshallow): {', '.join(sorted(left))}")
            break
        day = datetime.fromisoformat(when).astimezone(IST).date().isoformat()
        out.update({p: day for p, d in left.items() if before.get(p) != d})
        left = {p: d for p, d in left.items() if p not in out}
    return out


def update(today: str) -> dict:
    rec = cd._recorded()
    now = cd._current()
    fresh = {p: d for p, d in now.items() if not (isinstance(rec.get(p), list) and rec[p][1] == d)}
    days = changed_on(fresh, today) if fresh else {}
    return {p: ([days[p], d] if p in fresh else rec[p]) for p, d in now.items() if p not in fresh or p in days}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-git", action="store_true")
    a = ap.parse_args()
    out = from_git() if a.from_git else update(datetime.now(IST).date().isoformat())
    out = {p: out[p] for p in sorted(cd._current()) if p in out}       # only pages that exist now
    body = ",\n".join(f"{json.dumps(p, ensure_ascii=False)}: {json.dumps(v)}" for p, v in out.items())   # one page a line: readable diffs
    cd.DATES_FILE.write_text("{\n" + body + "\n}\n", encoding="utf-8")
    days = sorted({v[0] for v in out.values()})
    print(f"{len(out)} pages dated, {days[0] if days else '-'} to {days[-1] if days else '-'}")


if __name__ == "__main__":
    main()
