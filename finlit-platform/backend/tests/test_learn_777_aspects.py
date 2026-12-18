"""Task #777 (FinLit AI plan A11, the team's suggestion of 18 Dec 2026: "Try to inbuilt every aspect for each sector, industry, sub industry etc").

One aspect map (finlit/learn/aspects.py) for every deep document at every level: each applicable aspect is covered with its evidence, or says
"no data yet" / "not applicable" with the reason, never silently missing; the audit refuses a report that leaves one out, and the scorecard
shows each document's coverage.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from finlit.ask import scorecard
from finlit.learn import aspects, pack, tree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEEP = sorted(pack.deep_ids())


def test_the_map_has_nine_groups_and_every_industry_a_family():
    assert len(aspects.ASPECTS) >= 40 and {v[0] for v in aspects.ASPECTS.values()} == set(aspects.GROUPS)
    industries = {d["industry"] for d in tree.by_id().values() if d.get("level") == "industry"}
    assert all(aspects.family_of(i) for i in industries), [i for i in industries if not aspects.family_of(i)]
    for fam, f in aspects.FAMILIES.items():
        assert f["kpis"], fam
        for aid, why in f["na"].items():
            assert aid in aspects.ASPECTS and len(why) >= 20, (fam, aid)


def test_a_bank_is_never_asked_for_capacity_and_cement_never_for_casa():
    bank = aspects.applicable("industry", "Banks")
    cement = aspects.applicable("industry", "Cement & Cement Products")
    assert "capacity" not in bank and "inputs" not in bank and "capacity" in cement
    assert "CASA" in bank["kpis"]["what"] and "CASA" not in cement["kpis"]["what"] and "EBITDA per tonne" in cement["kpis"]["what"]


def test_each_level_has_its_own_aspect():
    assert "sector_standing" in aspects.applicable("macro", None) and "kpis" not in aspects.applicable("macro", None)
    assert "industry_compare" in aspects.applicable("sector", None)
    sub = aspects.applicable("sub", "Banks")
    assert "links_up" in sub and "kpis" in sub and "capacity" not in sub


def _doc(body, extra=None, level="industry", industry="Cement & Cement Products"):
    """A report with the method's "Not covered here, and why" list written from its own aspects (the reasons in the report itself)."""
    extra = extra or {}
    titles = {**{k: v[1] for k, v in aspects.ASPECTS.items()}, **{k: v[1] for k, v in aspects.LEVEL_ASPECTS[level].items()}}
    owed = {k: v.get("reason") for k, v in extra.items() if v.get("status") != "covered"}
    owed.update(aspects.not_applicable(level, industry))
    meth = "<h4>Not covered here, and why</h4><ul>" + "".join(f"<li><b>{titles[k]}</b>: {r}</li>" for k, r in owed.items() if r) + "</ul>"
    return {"doc_id": "x", "aspects": extra, "sections": [{"key": "overview", "lead": "", "body_html": body},
                                                          {"key": "meth", "lead": "", "body_html": meth}]}


def test_the_check_refuses_a_missing_aspect_a_wrong_evidence_and_a_reason_left_out():
    want = aspects.applicable("industry", "Cement & Cement Products")
    body = "<p>The five largest hold 71.2% of the value (as of 18 Dec 2026).</p>"
    marks = {a: {"status": "no_data", "reason": "FinLit does not hold this yet (plan step A9)"} for a in want}
    marks["concentration"] = {"status": "covered", "section": "overview", "evidence": "The five largest hold 71.2%"}
    errors, cov = aspects.check(_doc(body, marks), "industry", "Cement & Cement Products")
    assert errors == [] and cov["covered"] == 1 and cov["accounted"] == len(want)
    del marks["risks"]
    assert any("risks" in e and "not accounted" in e for e in aspects.check(_doc(body, marks), "industry", "Cement & Cement Products")[0])
    marks["risks"] = {"status": "covered", "section": "overview", "evidence": "a phrase that is not there"}
    assert any("risks: its evidence" in e for e in aspects.check(_doc(body, marks), "industry", "Cement & Cement Products")[0])
    marks["risks"] = {"status": "no_data", "reason": "none"}
    assert any("risks is no_data without its reason" in e for e in aspects.check(_doc(body, marks), "industry", "Cement & Cement Products")[0])
    marks["risks"] = {"status": "covered", "section": "money", "evidence": "The five largest hold"}
    assert any("which the report does not have" in e for e in aspects.check(_doc(body, marks), "industry", "Cement & Cement Products")[0])


def test_a_covered_aspect_needs_a_figure_in_its_sentence():
    marks = {"concentration": {"status": "covered", "section": "overview", "evidence": "a few large companies lead"}}
    errors, _ = aspects.check(_doc("<p>Here a few large companies lead the market.</p>", marks), "industry", "Cement & Cement Products")
    assert any("concentration: the sentence holding its evidence has no figure" in e for e in errors)


@pytest.mark.parametrize("doc_id", DEEP)
def test_every_published_deep_report_accounts_for_every_aspect(doc_id):
    errors, cov = aspects.of_doc(json.loads((ROOT / "backend" / "finlit" / "learn" / "data" / "deep" / f"{doc_id}.json").read_text("utf-8")))
    assert errors == [], errors[:5]
    assert cov["accounted"] == cov["applicable"] and cov["covered"] >= cov["applicable"] * 0.6      # no data is allowed, but not as the rule


@pytest.mark.parametrize("doc_id", DEEP)
def test_the_audit_passes_with_the_aspect_check(doc_id):
    errors, _, stats = deep_report_audit.run(ROOT / "backend" / "finlit" / "learn" / "data" / "deep" / f"{doc_id}.json")
    assert errors == [] and "covered" in stats["aspects"]


def test_the_scorecard_shows_each_documents_coverage():
    rows = scorecard.deep_aspects()
    assert {r["doc_id"] for r in rows} == set(DEEP) and all(r["coverage_pct"] is not None for r in rows)
    out = scorecard.coverage_row(len(rows), 227, 0, 5000, 100, rows)
    assert any(line.startswith("Aspect coverage") for line in out["lines"]) and out["numbers"]["aspects"] == rows


def test_the_standard_lists_every_aspect_and_family():
    text = (ROOT / "docs" / "learn-deep" / "STANDARD.md").read_text("utf-8")
    for aid in list(aspects.ASPECTS) + [a for lv in aspects.LEVEL_ASPECTS.values() for a in lv]:
        assert f"`{aid}`" in text, aid
    for fam in aspects.FAMILIES:
        assert re.search(rf"^\| {re.escape(fam)} \|", text, re.M), fam


def test_a_reason_left_out_of_the_report_itself_fails():
    want = aspects.applicable("industry", "Banks")
    marks = {a: {"status": "no_data", "reason": "FinLit does not hold this yet (plan step A9)"} for a in want}
    doc = _doc("<p>x</p>", marks, industry="Banks")
    assert aspects.check(doc, "industry", "Banks")[0] == []
    doc["sections"][1]["body_html"] = doc["sections"][1]["body_html"].replace("<li><b>Capacity and its use</b>", "<li><b>Capacity</b>")
    assert any("'Capacity and its use'" in e for e in aspects.check(doc, "industry", "Banks")[0])       # a bank's family reason must be there too


def test_an_industry_report_lists_its_own_kpi_title():
    want = aspects.applicable("industry", "Banks")
    marks = {a: {"status": "no_data", "reason": "FinLit does not hold this yet (plan step A9)"} for a in want}
    doc = _doc("<p>x</p>", marks, industry="Banks")
    assert "The industry's own measures" in doc["sections"][1]["body_html"] and aspects.check(doc, "industry", "Banks")[0] == []


def test_a_long_not_covered_list_is_cut_between_its_items_for_finlit_ai():
    from finlit.learn import chunker
    items = "".join(f"<li><b>Aspect {i}</b>: " + "reason word " * 30 + "</li>" for i in range(20))
    doc = {"doc_id": "x", "title": "X", "sections": [{"key": "meth", "title": "Method", "access": "free", "layer": "quarterly", "lead": "", "body_html": "<h4>Not covered here, and why</h4><ul>" + items + "</ul>"}]}
    ps = chunker.pieces(doc, "d")
    assert len(ps) > 1 and all(len(p["text"].split()) <= 480 for p in ps)
    assert sum(" ".join(p["text"] for p in ps).count("Aspect ") for _ in [0]) == 20          # every item kept, none cut inside


def test_a_fact_file_holds_the_teams_text_never_the_deep_report_itself():
    """A deep report replaces its doc's Full report on the site (pack.doc); the fact builder must read the team's own text (pack.team_doc), or a
    rebuilt fact file holds the report's own words and its figures trace to themselves (found by the A3 batch 1 writers, 18 Dec 2026)."""
    for doc_id in DEEP:
        assert pack.doc(doc_id, "full")["eb"].endswith("Deep report")
        team = pack.team_doc(doc_id, "full")
        assert team is None or not team.get("eb", "").endswith("Deep report")
        facts = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text("utf-8"))
        assert deep_report_audit.circular({}, facts) == [], doc_id
    bad = {"pack": {"full": {"sections": [{"key": k} for k in deep_report_audit.DEEP_KEYS]}}}
    assert deep_report_audit.circular({}, bad)
