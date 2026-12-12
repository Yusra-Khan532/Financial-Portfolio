"""The Global Desk's gold set and its scores (Part 12, docs/WORLD.md D77 and D78, task #637).

The gold set is finlit/world/gold_set.txt: 300 stories, each labelled for the world drivers it reports (Part 10's taxonomy), the entities a reader
links (Part 2's dictionary) and India relevance, with who labelled each part. It is versioned here (VERSION) together with the taxonomy it was
labelled against (taxonomy_version) and scored against the rules' version (impact.rules_version), so a score always says what it measured.

  * load()                      the stories, parsed and checked
  * score(stories, d, tagger)   tp, fp, fn, precision and recall for drivers (Part 10's tagger), entities (Part 2's matcher) and India relevance
                                (a driver shown, or an entity whose country is India linked), plus the stories it got wrong
  * FLOORS, MEASURED            the floors CI holds (tests/test_world_gold.py) and the figures they were set from
  * check(store)                the nightly world-gold job: the live dictionary and rules scored, stored in world_gold_runs (migration 204)
  * agreement(stories, labels)  the agreement between the file's first label and the team's second labels (world_gold_labels)
  * alerts(pool, now)           the admin bell when the latest live score is under a floor

A method figure, never a performance claim about investments: it measures how often the desk's tags and links match a careful reader's.
"""
from __future__ import annotations

import hashlib
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .. import jsonx
from . import entity_data as ED

log = logging.getLogger("finlit.world.gold")

VERSION = "2026-12-10.1"
PATH = Path(__file__).with_name("gold_set.txt")
FIELDS = ("drivers", "entities", "india")
FIELD_NAME = {"drivers": "Driver labels", "entities": "Entity links", "india": "India relevance", "events": "Event types (v2)",
              "links": "Entity links after v2's linking", "cards": "Impact cards v2"}

# The floors CI holds (tests/test_world_gold.py) and the alert threshold of the nightly check. Set on 10 Dec 2026 a little under the figures
# measured that day (MEASURED), so a change that loses more than a handful of correct tags or links fails the build. Part 10's own release floor
# (driver precision 0.85, the plan's proof of done) is below these.
FLOORS: Dict[str, Dict[str, float]] = {
    "drivers": {"precision": 0.93, "recall": 0.86},
    "entities": {"precision": 0.93, "recall": 0.95},
    "india": {"precision": 0.96, "recall": 0.87},
    # Part 15 (task #643, D103): the impact engine v2 on the same 300 stories. Event types against gold_events.txt (rules, then the recorded
    # classify answers in gold_classify.json through the router's own checks), entity links after v2's linking (the rules' false-link filter and
    # the router's choice among Part 2's candidates), and the v2 cards: every statement cites its evidence and every card passes the linter
    # (CI: the 200 recorded cases of tests/fixtures/world/impact_v2; the nightly check: the cards written in the last 30 days). The plan's
    # release floors (event types 0.85, link precision 0.95) are below these.
    "events": {"accuracy": 0.95},
    "links": {"precision": 0.97},
    "cards": {"cited": 1.0, "lint": 1.0},
}

# What the floors were set from: tests/test_world_gold.py on 10 Dec 2026 (the offline dictionary built from tests/fixtures/finedge, the same one
# Part 2's and Part 10's tests use; rules 2026-12-07.1). The test prints the figures every run and checks them against these while the rules'
# version is the same, so a stale record is caught.
MEASURED: Dict[str, Any] = {
    "on": "2026-12-10",
    "rules": "2026-12-07.1:48735aa798",
    "how": "tests/test_world_gold.py, offline dictionary from tests/fixtures/finedge/stock_symbols.json.gz",
    "drivers": {"tp": 173, "fp": 9, "fn": 22, "precision": 0.951, "recall": 0.887},
    # task #646 (11 Dec 2026): Broadcom and AMD became global peers; g025 names Broadcom, which its labels (made before Broadcom was an entity)
    # do not hold, so that correct link counts as the 23rd false one
    "entities": {"tp": 439, "fp": 23, "fn": 9, "precision": 0.95, "recall": 0.98},
    "india": {"tp": 227, "fp": 4, "fn": 26, "precision": 0.983, "recall": 0.897},
    # Part 15, measured on 10 Dec 2026 by tests/test_world_impact_v2.py (engine 2026-12-10.1): 215 stories typed by rules (all 215 right; the
    # rules were written while reading this set, so this is an in-sample figure) and 85 by the recorded router answers (78 right).
    "events": {"n": 300, "correct": 293, "accuracy": 0.977, "byRules": 215, "byRouter": 85},
    "links": {"tp": 439, "fp": 3, "fn": 9, "precision": 0.993, "recall": 0.98},
    "cards": {"cases": 200, "cited": 1.0, "lint": 1.0},
}

_ID = re.compile(r"^g[0-9]{3,5}$")
_TOKEN = re.compile(r"^[a-zA-Z0-9:&_.-]{1,48}$")


@dataclass(frozen=True)
class Story:
    id: str
    title: str
    india_outlet: bool
    source_id: str
    drivers: frozenset
    entities: frozenset
    india: bool
    by: Mapping[str, str]


def taxonomy_version(drivers: Iterable[Mapping[str, Any]] = ED.DRIVERS) -> str:
    """The driver taxonomy the labels were written against: how many drivers and a hash of their codes (a rename or a new driver changes it)."""
    codes = sorted(str(d["code"]) for d in drivers)
    return f"{len(codes)}:{hashlib.sha1(','.join(codes).encode(), usedforsecurity=False).hexdigest()[:8]}"   # a change stamp, not security


def parse_line(line: str) -> Optional[Story]:
    if not line.strip() or line.startswith("#"):
        return None
    parts = [p.strip() for p in line.split("|||")]
    if len(parts) != 5:
        raise ValueError(f"expected 5 parts: {line[:80]}")
    head, drivers, ents, india, who = parts
    sid, _, title = head.partition(" ")
    if not _ID.match(sid):
        raise ValueError(f"bad story id {sid!r}")
    title, outlet, src = title.strip(), False, ""
    while title.startswith("["):
        tag, _, title = title[1:].partition("]")
        title = title.strip()
        if tag == "in":
            outlet = True
        elif tag.startswith("src:"):
            src = tag[4:]
        else:
            raise ValueError(f"{sid}: unknown tag [{tag}]")
    if india not in ("yes", "no"):
        raise ValueError(f"{sid}: india must be yes or no")
    by = dict(p.split(":", 1) for p in who.split())
    if set(by) != {"d", "e", "i"}:
        raise ValueError(f"{sid}: who labelled each part (d:, e:, i:)")
    for t in drivers.split() + ents.split():
        if not _TOKEN.match(t):
            raise ValueError(f"{sid}: bad label {t!r}")
    return Story(sid, title, outlet, src, frozenset(drivers.split()), frozenset(ents.split()), india == "yes",
                 {"drivers": by["d"], "entities": by["e"], "india": by["i"]})


def load(path: Path = PATH) -> List[Story]:
    out = [s for s in (parse_line(x) for x in path.read_text(encoding="utf-8").splitlines()) if s]
    ids = [s.id for s in out]
    if len(set(ids)) != len(ids):
        raise ValueError("a story id is used twice")
    return out


def labellers(stories: Sequence[Story]) -> Dict[str, Dict[str, int]]:
    """Who wrote the first labels: {part: {labeller: stories}}."""
    out: Dict[str, Dict[str, int]] = {f: {} for f in FIELDS}
    for s in stories:
        for f in FIELDS:
            out[f][s.by[f]] = out[f].get(s.by[f], 0) + 1
    return out


def _pr(tp: int, fp: int, fn: int) -> Dict[str, Any]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3)}


def score(stories: Sequence[Story], dictionary: Any, tagger: Any, rules_version: str = "") -> Dict[str, Any]:
    """Runs Part 2's matcher and Part 10's tagger on each headline as the desk does (the outlet and publisher as context, the matched names as
    evidence) and counts. Drivers and entities are counted per label (micro); India relevance per story."""
    from .impact import Report
    c = {f: [0, 0, 0] for f in FIELDS}
    tn = 0
    misses: List[Dict[str, Any]] = []
    ents_of = getattr(dictionary, "entities", {}) or {}

    def indian(eid: str) -> bool:
        return eid in ("cty:IN", "cur:INR") or str((ents_of.get(eid) or {}).get("country") or "") == "IN"

    for s in stories:
        ents = set(dictionary.match(s.title).entity_ids)
        got = {t[0] for t in tagger.tags([Report(title=s.title, india=s.india_outlet, source_id=s.source_id, entities=tuple(sorted(ents)))])}
        india = bool(got) or any(indian(e) for e in ents)
        for f, exp, have in (("drivers", s.drivers, got), ("entities", s.entities, ents)):
            c[f][0] += len(exp & have)
            c[f][1] += len(have - exp)
            c[f][2] += len(exp - have)
        c["india"][0] += int(india and s.india)
        c["india"][1] += int(india and not s.india)
        c["india"][2] += int(s.india and not india)
        tn += int(not india and not s.india)
        if got != s.drivers or ents != s.entities or india != s.india:
            misses.append({"id": s.id, "title": s.title,
                           "drivers": {"expected": sorted(s.drivers), "got": sorted(got)} if got != s.drivers else None,
                           "entities": {"expected": sorted(s.entities), "got": sorted(ents)} if ents != s.entities else None,
                           "india": {"expected": s.india, "got": india} if india != s.india else None})
    metrics = {f: {**_pr(*c[f]), "n": len(stories)} for f in FIELDS}
    metrics["india"]["tn"] = tn
    metrics["drivers"]["labels"] = sum(len(s.drivers) for s in stories)
    metrics["entities"]["labels"] = sum(len(s.entities) for s in stories)
    return {"goldVersion": VERSION, "rulesVersion": rules_version, "taxonomyVersion": taxonomy_version(), "stories": len(stories),
            "metrics": metrics, "below": below(metrics), "misses": misses}


def below(metrics: Mapping[str, Mapping[str, Any]], floors: Mapping[str, Mapping[str, float]] = FLOORS) -> List[str]:
    """The floors a score is under. Part 12's three parts are always scored (a missing one counts as 0); a Part 15 part that was not measured
    (no cards written yet) is left out rather than read as 0."""
    out = []
    for f, fl in floors.items():
        if f not in FIELDS and (f not in metrics or not metrics.get(f)):
            continue
        for k, v in fl.items():
            got = (metrics.get(f) or {}).get(k)
            if got is None and f not in FIELDS:
                continue
            if float(got or 0.0) < v:
                out.append(f"{f}.{k}")
    return out


# ------------------------------------------------------------------------------------------------ agreement between labellers
def _value(s: Story, field: str) -> frozenset:
    return s.drivers if field == "drivers" else s.entities if field == "entities" else frozenset({"yes" if s.india else "no"})


def agreement(stories: Sequence[Story], labels: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """The file's first label against each second label (world_gold_labels rows: story_id, field, value). Per part: how many stories carry a
    second label, the share where the two agree exactly, the mean overlap (Jaccard: shared labels over all labels, 1 when both are empty) and,
    for India relevance, Cohen's kappa (agreement beyond chance; None while every label is the same)."""
    by_id = {s.id: s for s in stories}
    out: Dict[str, Any] = {}
    rows = [r for r in labels if r["story_id"] in by_id]
    for f in FIELDS:
        pairs = [(_value(by_id[r["story_id"]], f), frozenset(r["value"] or ())) for r in rows if r["field"] == f]
        n = len(pairs)
        if not n:
            out[f] = {"n": 0, "stories": 0, "exact": None, "overlap": None, "kappa": None}
            continue
        exact = sum(1 for a, b in pairs if a == b) / n
        overlap = sum((len(a & b) / len(a | b)) if (a | b) else 1.0 for a, b in pairs) / n
        kappa = None
        if f == "india":
            ya = sum(1 for a, _ in pairs if "yes" in a) / n
            yb = sum(1 for _, b in pairs if "yes" in b) / n
            pe = ya * yb + (1 - ya) * (1 - yb)
            kappa = round((exact - pe) / (1 - pe), 3) if pe < 1 else None
        out[f] = {"n": n, "stories": len({r["story_id"] for r in rows if r["field"] == f}), "exact": round(exact, 3),
                  "overlap": round(overlap, 3), "kappa": kappa}
    return out


# ------------------------------------------------------------------------------------------------ the server side
async def latest(conn: Any) -> Optional[Dict[str, Any]]:
    r = await conn.fetchrow("SELECT * FROM world_gold_runs ORDER BY run_at DESC, id DESC LIMIT 1")
    return run_json(r) if r else None


def run_json(r: Mapping[str, Any]) -> Dict[str, Any]:
    j = lambda v: jsonx.loads(v) if isinstance(v, (str, bytes)) else v   # noqa: E731
    return {"id": r["id"], "runAt": r["run_at"].isoformat(), "goldVersion": r["gold_version"], "rulesVersion": r["rules_version"],
            "taxonomyVersion": r["taxonomy_version"], "dictionary": r["dictionary"], "stories": r["stories"], "metrics": j(r["metrics"]),
            "floors": j(r["floors"]), "below": list(r["below"] or []), "misses": j(r["misses"]), "seconds": r["seconds"],
            "startedBy": r["started_by"]}


async def check(store: Any, now: Optional[datetime] = None, started_by: str = "job", dictionary: Any = None, tagger: Any = None) -> Dict[str, Any]:
    """The world-gold job: the gold set scored with the dictionary and rules the server holds now, stored as one world_gold_runs row. A score
    under a floor is a finding (the admin bell, alerts below), never a failed run: the job completed its work."""
    from . import impact, matcher
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    stories = load()
    if dictionary is None:
        dictionary = await matcher.load(store.pool)
    if tagger is None:
        async with store.pool.acquire() as conn:
            tagger = await impact.load_tagger(conn)
    res = score(stories, dictionary, tagger, impact.rules_version())
    try:
        res["metrics"].update(await v2_metrics(store, stories, dictionary, tagger, now))
    except Exception:   # Part 15's part is scored separately: a failure there never loses Part 12's run
        log.warning("world gold: the v2 part could not be scored", exc_info=True)
    res["below"] = below(res["metrics"])
    secs = round(time.monotonic() - t0, 2)
    async with store.pool.acquire() as conn:
        rid = await conn.fetchval(
            "INSERT INTO world_gold_runs (run_at, gold_version, rules_version, taxonomy_version, dictionary, stories, metrics, floors, below, misses, "
            "seconds, started_by) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9, $10::jsonb, $11, $12) RETURNING id",
            now, res["goldVersion"], res["rulesVersion"], res["taxonomyVersion"], len(getattr(dictionary, "entities", {}) or {}), res["stories"],
            jsonx.dumps(res["metrics"]).decode(), jsonx.dumps(FLOORS).decode(), res["below"], jsonx.dumps(res["misses"][:60]).decode(), secs,
            started_by[:40])
        # the 400-day retention of these runs (the newest always kept) is world/retention.py's, in the nightly housekeeping (Part 16, D108)
    m = res["metrics"]
    return {"status": "ok", "run": rid, "stories": res["stories"], "seconds": secs, "below": res["below"],
            "drivers": [m["drivers"]["precision"], m["drivers"]["recall"]], "entities": [m["entities"]["precision"], m["entities"]["recall"]],
            "india": [m["india"]["precision"], m["india"]["recall"]], "events": (m.get("events") or {}).get("accuracy"),
            "links": (m.get("links") or {}).get("precision")}


async def v2_metrics(store: Any, stories: Sequence[Story], dictionary: Any, tagger: Any, now: datetime) -> Dict[str, Any]:
    """Part 15's parts of the nightly check: event types and links on the gold set (the rules with the live dictionary, the recorded classify
    answers through the router's checks), and the audit of the v2 cards written in the last 30 days (shown cards whose every statement cites
    its evidence; shown cards that pass the linter today)."""
    from . import classify
    from . import impact_v2 as V2
    g = await classify.score_gold(stories, dictionary, tagger=tagger)
    out: Dict[str, Any] = {"events": {**g["events"], "byRules": g["events"]["byRules"]["n"], "byRouter": g["events"]["byRouter"]["n"],
                                      "rulesAccuracy": g["events"]["byRules"]["accuracy"], "routerAccuracy": g["events"]["byRouter"]["accuracy"]},
                           "links": {**g["links"], "n": g["stories"], "dropped": g["dropped"]}}
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT output FROM impact_cards WHERE created_at >= $1::timestamptz - interval '30 days' "
                                "AND status IN ('published', 'review', 'approved')", now)
    if rows:
        cited = clean = 0
        for r in rows:
            o = r["output"]
            o = jsonx.loads(o) if isinstance(o, (str, bytes)) else o
            ids = {e["id"] for e in o.get("evidence") or ()} | {s["id"] for s in o.get("sectors") or ()} | {c["id"] for c in o.get("companies") or ()}
            ok = all(s["id"] in (s.get("cites") or ()) for s in o.get("sectors") or ()) and \
                all(c["id"] in (c.get("cites") or ()) and c.get("rule") in (c.get("cites") or ()) for c in o.get("companies") or ())
            cited += int(ok and bool(ids))
            clean += int(V2.lint(o, [s["text"] for s in o.get("sectors") or ()] + [c["text"] for c in o.get("companies") or ()],
                                 V2.names_from_card(o))["ok"])
        out["cards"] = {"cases": len(rows), "cited": round(cited / len(rows), 3), "lint": round(clean / len(rows), 3)}
    return out


async def alerts(pool: Any, now: datetime) -> List[Tuple[str, str, str]]:
    """The admin bell: the latest live score is under a floor (the rules, the dictionary or the taxonomy changed in a way that loses tags)."""
    async with pool.acquire() as conn:
        last = await latest(conn)
    if not last or not last["below"]:
        return []
    m = last["metrics"]
    parts = "; ".join(f"{FIELD_NAME[b.split('.')[0]]} {b.split('.')[1]} {m[b.split('.')[0]][b.split('.')[1]]:.3f} (floor {FLOORS[b.split('.')[0]][b.split('.')[1]]:.2f})"
                      for b in last["below"] if b.split(".")[0] in FLOORS)
    return [("world-gold", "FinLit Global Desk: the gold-set score is under its floor",
             f"The gold set ({last['stories']} stories, version {last['goldVersion']}) was scored at {last['runAt'][:16]} UTC with rules "
             f"{last['rulesVersion']}: {parts}. Console > World health lists the stories it got wrong. The tags and links stay on the site; "
             f"tests/test_world_gold.py holds the same floors in CI (docs/WORLD.md, Part 12).")]


async def labels(conn: Any, version: str = VERSION) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT story_id, field, value, labeller, labeller_id, note, labelled_at FROM world_gold_labels WHERE gold_version = $1 "
                            "ORDER BY labelled_at", version)
    return [{"story_id": r["story_id"], "field": r["field"], "value": list(r["value"] or []), "labeller": r["labeller"],
             "labellerId": str(r["labeller_id"]), "note": r["note"], "labelledAt": r["labelled_at"].isoformat()} for r in rows]


def check_value(field: str, value: Sequence[str], known_drivers: Iterable[str], known_entities: Optional[Callable[[str], bool]] = None) -> List[str]:
    """What is wrong with a label before it is saved (empty when it is sound)."""
    errs: List[str] = []
    vals = [v.strip() for v in value if v and v.strip()]
    if field not in FIELDS:
        return ["unknown part"]
    if field == "india":
        if len(vals) != 1 or vals[0] not in ("yes", "no"):
            errs.append("India relevance is yes or no")
        return errs
    if len(vals) > 12:
        errs.append("at most 12 labels")
    for v in vals:
        if not _TOKEN.match(v):
            errs.append(f"{v[:20]!r} is not a code")
        elif field == "drivers" and v not in set(known_drivers):
            errs.append(f"{v} is not a driver of the taxonomy")
        elif field == "entities" and known_entities is not None and not known_entities(v):
            errs.append(f"{v} is not in the entity dictionary")
    return errs
