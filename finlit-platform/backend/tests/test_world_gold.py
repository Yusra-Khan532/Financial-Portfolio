"""Global Desk Part 12 (docs/WORLD.md D77 and D78, task #637): the gold set and the floors CI holds.

The gold set (finlit/world/gold_set.txt, 300 stories) is scored with the offline dictionary (tests/fixtures/finedge, the one Part 2's and Part 10's
tests use) and Part 10's rules. The build fails when precision or recall of driver tags, entity links or India relevance falls under gold.FLOORS.
The figures are printed every run (pytest -s) and must equal gold.MEASURED while the rules' version is the one MEASURED names, so the record the
floors were set from cannot go stale unnoticed.
"""
from __future__ import annotations

import gzip
import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import pytest

from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import entities as E
from finlit.world import entity_data as ED
from finlit.world import gold
from finlit.world import impact as I
from finlit.world import matcher as M
from test_integration import make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
DOCS = Path(__file__).parents[2] / "docs"
NOW = datetime(2026, 12, 10, 16, 10, tzinfo=timezone.utc)


@lru_cache(maxsize=1)
def offline():
    b = E.build(json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read()))
    return M.Dictionary(b.aliases, b.entities), I.tagger_from(b.entities)


@lru_cache(maxsize=1)
def scored():
    d, tg = offline()
    return gold.score(gold.load(), d, tg, I.rules_version())


# ------------------------------------------------------------------------------------------------ the file
def test_the_gold_set_has_300_labelled_stories_and_says_who_labelled_them():
    stories = gold.load()
    assert len(stories) == 300 and len({s.id for s in stories}) == 300
    head = gold.PATH.read_text(encoding="utf-8")[:4000]
    assert f"Version {gold.VERSION}: 300 stories" in head and "not by a person" in head
    codes = {d["code"] for d in ED.DRIVERS}
    d, _ = offline()
    for s in stories:
        assert s.drivers <= codes, s.id
        assert all(e in d.entities for e in s.entities), (s.id, s.entities - set(d.entities))
        assert s.title and set(s.by) == set(gold.FIELDS)
        if s.drivers:
            assert s.india, f"{s.id}: a driver applies, so the story is India-relevant by the labelling rules"
    who = gold.labellers(stories)
    assert set(who["drivers"]) == {"auto-592", "auto-637"} and who["drivers"]["auto-592"] == 188
    assert who["entities"] == {"auto-637": 217, "auto-569": 83}
    assert sum(who["india"].values()) == 300
    # every driver of the taxonomy is in the set at least once, and the set reaches well past India-only stories
    assert {x for s in stories for x in s.drivers} == codes
    assert 30 <= sum(1 for s in stories if not s.india) <= 120


def test_the_versions_name_what_was_measured():
    assert gold.VERSION == "2026-12-10.1"
    assert gold.taxonomy_version() == "27:c25da8d5"                 # 27 drivers; a rename or a new driver changes it (a new gold-set version)
    assert gold.taxonomy_version([{"code": "a"}, {"code": "b"}]) != gold.taxonomy_version([{"code": "a"}, {"code": "c"}])
    assert gold.MEASURED["how"].startswith("tests/test_world_gold.py")


def test_parse_line_refuses_what_is_not_a_label():
    ok = gold.parse_line("g901 [in] [src:wire-rbi] RBI keeps repo rate at 6.5% ||| rbi-policy ||| cb:rbi ||| yes ||| d:x e:y i:z")
    assert ok and ok.india_outlet and ok.source_id == "wire-rbi" and ok.title == "RBI keeps repo rate at 6.5%" and ok.by["entities"] == "y"
    assert gold.parse_line("# a comment") is None and gold.parse_line("   ") is None
    for bad in ("g9 x ||| ||| ||| no ||| d:a e:a i:a",                          # id
                "g901 x ||| ||| ||| maybe ||| d:a e:a i:a",                     # india
                "g901 x ||| ||| ||| no ||| d:a e:a",                            # who
                "g901 [zz] x ||| ||| ||| no ||| d:a e:a i:a",                   # tag
                "g901 x ||| a,b ||| ||| no ||| d:a e:a i:a",                    # label
                "g901 x ||| ||| no ||| d:a e:a i:a"):                           # parts
        with pytest.raises(ValueError):
            gold.parse_line(bad)


# ------------------------------------------------------------------------------------------------ the floors (CI)
def test_the_rules_and_the_matcher_stay_above_the_floors():
    res = scored()
    m = res["metrics"]
    print("\ngold set", res["goldVersion"], "rules", res["rulesVersion"], "taxonomy", res["taxonomyVersion"],
          {f: {k: m[f][k] for k in ("tp", "fp", "fn", "precision", "recall")} for f in gold.FIELDS}, "misses", len(res["misses"]))
    assert res["stories"] == 300 and m["drivers"]["n"] == 300
    assert res["below"] == [], f"under the floors {gold.FLOORS}: {res['below']}; first misses: {res['misses'][:5]}"
    # Part 10's own release floor (D73) is below these
    assert m["drivers"]["precision"] >= 0.85


def test_the_recorded_figures_are_the_ones_measured():
    res = scored()
    if res["rulesVersion"] != gold.MEASURED["rules"]:
        pytest.skip("the rules changed: record the new figures in gold.MEASURED (and the floors, if they moved) with the new version")
    for f in gold.FIELDS:
        got = {k: res["metrics"][f][k] for k in ("tp", "fp", "fn", "precision", "recall")}
        assert got == gold.MEASURED[f], (f, got)
    for f, fl in gold.FLOORS.items():                               # the floors sit under the measured figures, never above
        for k, v in fl.items():
            assert v <= gold.MEASURED[f][k]


def test_score_counts_per_label_and_per_story():
    class D:
        entities = {"cty:IN": {"country": "IN"}, "co:x": {"country": "US"}}

        def match(self, text):
            return type("R", (), {"entity_ids": ["co:x"] if "X" in text else ["cty:IN"] if "India" in text else []})()

    class T:
        def tags(self, reports):
            return [("us-fed", 0.9, "")] if "Fed" in reports[0].title else []
    st = [gold.Story("g001", "Fed lifts rates; X falls", False, "", frozenset({"us-fed"}), frozenset({"co:x"}), True, {}),
          gold.Story("g002", "India rain", False, "", frozenset({"monsoon"}), frozenset({"cty:IN"}), True, {}),
          gold.Story("g003", "X opens a shop", False, "", frozenset(), frozenset(), False, {})]
    r = gold.score(st, D(), T(), "v")
    m = r["metrics"]
    assert (m["drivers"]["tp"], m["drivers"]["fp"], m["drivers"]["fn"]) == (1, 0, 1)
    assert (m["entities"]["tp"], m["entities"]["fp"], m["entities"]["fn"]) == (2, 1, 0)
    assert (m["india"]["tp"], m["india"]["fp"], m["india"]["fn"], m["india"]["tn"]) == (2, 0, 0, 1)
    assert [x["id"] for x in r["misses"]] == ["g002", "g003"] and r["misses"][0]["drivers"] == {"expected": ["monsoon"], "got": []}
    assert gold.below({"drivers": {"precision": 0.9, "recall": 0.9}, "entities": {"precision": 1, "recall": 1}, "india": {"precision": 1, "recall": 1}}) == ["drivers.precision"]


# ------------------------------------------------------------------------------------------------ agreement between labellers
def test_agreement_exact_overlap_and_kappa():
    st = [gold.Story(f"g00{i}", "t", False, "", frozenset(d), frozenset(), y, {}) for i, (d, y) in
          enumerate(((["us-fed"], True), (["us-fed", "us-yields"], True), ([], False), ([], True)), start=1)]
    second = [{"story_id": "g001", "field": "drivers", "value": ["us-fed"]},
              {"story_id": "g002", "field": "drivers", "value": ["us-fed"]},          # overlap 1/2
              {"story_id": "g003", "field": "drivers", "value": []},                  # both empty: agree, overlap 1
              {"story_id": "g001", "field": "india", "value": ["yes"]},
              {"story_id": "g002", "field": "india", "value": ["yes"]},
              {"story_id": "g003", "field": "india", "value": ["no"]},
              {"story_id": "g004", "field": "india", "value": ["no"]},                # disagrees
              {"story_id": "g999", "field": "india", "value": ["no"]}]                # not in the set: ignored
    a = gold.agreement(st, second)
    assert a["drivers"] == {"n": 3, "stories": 3, "exact": round(2 / 3, 3), "overlap": round((1 + 0.5 + 1) / 3, 3), "kappa": None}
    # India: 3 of 4 agree; first says yes 3/4, second yes 2/4: pe = 0.75*0.5 + 0.25*0.5 = 0.5, kappa = (0.75 - 0.5) / 0.5 = 0.5
    assert a["india"]["exact"] == 0.75 and a["india"]["kappa"] == 0.5 and a["india"]["n"] == 4
    assert a["entities"] == {"n": 0, "stories": 0, "exact": None, "overlap": None, "kappa": None}


def test_a_label_is_checked_before_it_is_saved():
    codes = [d["code"] for d in ED.DRIVERS]
    assert gold.check_value("drivers", ["us-fed", "rupee"], codes) == []
    assert gold.check_value("drivers", ["us-feds"], codes) == ["us-feds is not a driver of the taxonomy"]
    assert gold.check_value("india", ["yes"], codes) == [] and gold.check_value("india", ["yes", "no"], codes)
    assert gold.check_value("entities", ["co:x"], codes, lambda e: False) == ["co:x is not in the entity dictionary"]
    assert gold.check_value("entities", ["<b>"], codes)
    assert gold.check_value("nope", [], codes) == ["unknown part"]
    assert gold.check_value("drivers", codes[:13], codes) == ["at most 12 labels"]


# ------------------------------------------------------------------------------------------------ the nightly job
def test_the_world_gold_job_is_declared_in_full():
    job = next(j for j in build_jobs({}) if j.name == "world-gold")
    assert job.args == ("refresh-world-gold", "--max-minutes", "2") and job.cls == "light" and job.daily_at == (21, 40)
    assert job.max_runtime_min == 5 and job.weight_mb == 190 and job.sla.kind == "hours" and job.sla.hours == 30 and job.gate is None   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert not (3 * 60 + 30 <= 21 * 60 + 40 < 7 * 60 + 30)            # outside the sector job's morning hours
    assert LIMIT_POLICY["world-gold"].startswith("deadline:")
    assert "| world-gold (`refresh-world-gold --max-minutes 2`, task #637) |" in (DOCS / "JOBS.md").read_text()
    worker = (Path(__file__).parents[1] / "finlit" / "worker.py").read_text()
    assert '"refresh-world-gold"' in worker and 'args.cmd == "refresh-world-gold"' in worker


@pytest.mark.asyncio
async def test_check_stores_a_run_and_the_bell_rings_only_under_a_floor(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_gold_runs")
    d, tg = offline()
    assert await gold.alerts(store.pool, NOW) == []
    res = await gold.check(store, now=NOW, started_by="test", dictionary=d, tagger=tg)
    assert res["status"] == "ok" and res["stories"] == 300 and res["below"] == []
    async with store.pool.acquire() as conn:
        last = await gold.latest(conn)
    assert last["goldVersion"] == gold.VERSION and last["rulesVersion"] == I.rules_version() and last["taxonomyVersion"] == gold.taxonomy_version()
    assert last["dictionary"] == len(d.entities) and last["floors"] == gold.FLOORS and last["startedBy"] == "test"
    assert last["metrics"]["drivers"]["precision"] == scored()["metrics"]["drivers"]["precision"] and len(last["misses"]) <= 60
    assert await gold.alerts(store.pool, NOW) == []
    # a floor above what the rules reach: the run still completes, and the bell names the part and the floor
    monkeypatch.setitem(gold.FLOORS, "drivers", {"precision": 0.999, "recall": 0.86})
    res = await gold.check(store, now=NOW.replace(minute=20), started_by="test", dictionary=d, tagger=tg)
    assert res["status"] == "ok" and res["below"] == ["drivers.precision"]
    al = await gold.alerts(store.pool, NOW)
    assert len(al) == 1 and al[0][0] == "world-gold" and "Driver labels precision" in al[0][2] and "(floor 1.00)" in al[0][2]
