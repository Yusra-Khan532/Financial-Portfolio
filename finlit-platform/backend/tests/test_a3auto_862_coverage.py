"""Task #862 (A3-auto), step f: the coverage loop's measure (learn/autowrite/coverage.py, scripts/deep_coverage.py): questions are the test."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from finlit.learn import aspects, pack
from finlit.learn.autowrite import coverage

ROOT = Path(__file__).resolve().parents[2]
BANKS = "A-I-financial-services--banks"


def test_a_report_answers_the_questions_of_the_aspects_it_covers_and_each_gap_says_what_closes_it():
    doc = pack.doc(BANKS, "full")
    s = coverage.doc_score(doc)
    errs, cov = aspects.of_doc(doc)
    assert s["aspects"]["covered"] == cov["covered"] and s["aspects"]["applicable"] == cov["applicable"]
    assert 0 < s["questions"]["answered"] <= s["questions"]["asked"] and 0 < s["bank"]["answered"] <= s["bank"]["asked"]
    for g in s["gaps"]:
        assert g["kind"] in ("fact", "rewrite", "unaccounted") and g["title"] and g["section"]
        if g["kind"] != "unaccounted":
            assert len(g["reason"] or "") >= 20                     # the report's own reason, word for word


def test_a_held_writer_slot_is_a_rewrite_gap_an_owed_fact_a_fact_gap_and_covering_an_aspect_answers_its_questions():
    doc = json.loads(json.dumps(pack.doc(BANKS, "full")))
    base = coverage.doc_score(doc)
    covered = next(a for a, v in doc["aspects"].items() if v.get("status") == "covered" and a in coverage._meta())
    doc["aspects"][covered] = {"status": "no_data", "reason": "the writer's text for this part is held by the checks (a figure with no "
                                                              "handle); the section's code-filled tables and figures stand."}
    held = coverage.doc_score(doc)
    g = next(x for x in held["gaps"] if x["aspect"] == covered)
    assert g["kind"] == "rewrite" and g["questions"] == list(coverage._meta()[covered][1])
    assert held["questions"]["answered"] == base["questions"]["answered"] - len(coverage._meta()[covered][1])
    doc["aspects"][covered]["reason"] = "from the companies' filings, which FinLit's data for this report does not hold yet."
    assert next(x for x in coverage.doc_score(doc)["gaps"] if x["aspect"] == covered)["kind"] == "fact"
    del doc["aspects"][covered]
    assert next(x for x in coverage.doc_score(doc)["gaps"] if x["aspect"] == covered)["kind"] == "unaccounted"


def test_every_report_is_scored_and_the_week_s_change_is_counted():
    s = coverage.all_scores()
    assert s["docs"] == len(pack.deep_ids()) >= 100 and 0 < s["questions"]["pct"] <= 100
    assert len(s["lowest"]) == 10 and set(s["by_doc"]) == set(pack.deep_ids())
    assert all(b not in {x for v in __import__("finlit.learn.aspect_meta", fromlist=["META"]).META.values() for x in v[2]}
               for b in s["unanswered_buckets"])
    before = json.loads(json.dumps(s))
    d = next(iter(before["by_doc"]))
    before["by_doc"][d]["questions"]["pct"] = 1.0
    del before["by_doc"][sorted(before["by_doc"])[-1]]
    ch = coverage.weekly_change(before, s)
    assert d in ch["moved"] and len(ch["added"]) == 1
    assert coverage.summary()["docs"] == s["docs"] and "by_doc" not in coverage.summary()


def test_the_weekly_script_writes_the_scores_and_prints_the_lines(tmp_path):
    out = tmp_path / "c.json"
    r = subprocess.run([sys.executable, str(ROOT / "backend" / "scripts" / "deep_coverage.py"), "--out", str(out)], capture_output=True, text=True,
                       cwd=ROOT / "backend", timeout=300)
    assert r.returncode == 0, r.stderr
    assert "of the standard's questions answered" in r.stdout and json.loads(out.read_text(encoding="utf-8"))["docs"] >= 100
    r2 = subprocess.run([sys.executable, str(ROOT / "backend" / "scripts" / "deep_coverage.py"), "--out", str(tmp_path / "d.json"),
                         "--before", str(out)], capture_output=True, text=True, cwd=ROOT / "backend", timeout=300)
    assert r2.returncode == 0 and "This week:" in r2.stdout
