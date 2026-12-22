"""Task #754 (18 Dec 2026): the deep sector reports pilot. Five industries' Full reports are rewritten to the deeper standard
(docs/learn-deep/STANDARD.md) and kept as finlit/learn/data/deep/<doc_id>.json; each replaces the pack's Full report of its industry while the Quick
view stays the pack's. Every report passes scripts/deep_report_audit.py: the site's own checks, the depth of each section, and every number traced to
its fact file (docs/learn-deep/facts/<doc_id>.json, FinLit's own data)."""

import importlib.util
import json
from pathlib import Path

import pytest

from finlit.learn import checks, content, loader, pack, sanitize


ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = ROOT / "backend" / "scripts" / "deep_report_audit.py"
PILOT = ("A-I-financial-services--banks", "A-I-construction-materials--cement-cement-products", "A-I-information-technology--it-software",
         "A-I-healthcare--pharmaceuticals-biotechnology", "A-I-automobile-and-auto-components--automobiles")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _audit():
    return _load(AUDIT_PATH, "deep_report_audit")


def _lenses():
    return _load(AUDIT_PATH.with_name("deep_report_lenses.py"), "deep_report_lenses")


def test_the_five_pilot_industries_have_a_deep_report_and_nothing_else_does():
    # task #778 (A3): the deep reports are the pilots plus the A3 batches, each a doc of the A3 ranking (docs/learn-deep/A3-RANKING.md), none else
    ranked = {line.split("`")[1] for line in (Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "A3-RANKING.md").read_text("utf-8").splitlines()
              if line.startswith("| ") and "`" in line}
    deep = set(pack.deep_ids())
    assert set(PILOT) <= deep and deep <= ranked
    marked = {line.split("`")[1] for line in (Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "A3-RANKING.md").read_text("utf-8").splitlines()
              if line.startswith("| ") and line.rstrip().endswith("| deep |")}
    assert marked == deep            # the ranking marks exactly the docs that have a deep report


@pytest.mark.parametrize("doc_id", PILOT)
def test_a_deep_report_replaces_the_full_report_only(doc_id):
    full = pack.doc(doc_id, "full")
    assert pack.has(doc_id, "full") and full["doc_id"] == doc_id and full["eb"] == "Industry · Deep report"
    assert [s["key"] for s in full["sections"]] == list(_audit().REQUIRED)
    quick = pack.doc(doc_id, "quick")                      # the Quick view stays the pack's own
    assert quick and quick.get("eb") != "Industry · Deep report"
    assert (ROOT / full["facts"]).is_file()
    lenses = _lenses().LENSES                              # the "Read as" row stays: every section carries its readers
    assert all(s["lenses"] == lenses[s["key"]] for s in full["sections"])


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_deep_report_passes_the_audit(doc_id):
    errors, _warns, stats = _audit().run(pack.DEEP / f"{doc_id}.json")
    assert errors == [], (doc_id, errors[:10])
    assert stats["prose_words"] >= 5000 and stats["tables"] >= 8 and stats["sections"] == 17


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_published_deep_report_holds_no_section_and_keeps_the_access_of_each(doc_id):
    d, issues = loader.checked(content.stored(doc_id, "full"))
    assert [i for i in issues if i.level == "error"] == []
    assert not any(s.get("held") for s in d["sections"])
    access = {s["key"]: s["access"] for s in d["sections"]}
    assert {k for k, a in access.items() if a == "free"} == {"key", "overview", "faq", "gloss", "meth"}
    for s in d["sections"]:                                # the site's own sanitizer leaves the text as written
        assert s["body_html"] and sanitize.plain(s["body_html"])
    assert content.head(doc_id, "full")["eb"] == "Industry · Deep report"


def test_the_audit_fails_a_thin_report_and_a_number_not_in_the_facts(tmp_path):
    audit = _audit()
    doc = json.loads((pack.DEEP / f"{PILOT[0]}.json").read_text(encoding="utf-8"))
    facts = ROOT / doc["facts"]
    for s in doc["sections"]:
        if s["key"] == "drivers":
            s["body_html"] = "<p>Credit grew 99,999.9% in the quarter.</p>"
    p = tmp_path / "r.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    errors, _w, _s = audit.run(p, facts)
    assert any(e.startswith("drivers:") and "words" in e for e in errors)
    assert any("99,999.9%" in e for e in errors)
    doc["sections"][1]["body_html"] += "<p>As MultiBagg says.</p>"
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert any("another site" in e for e in audit.run(p, facts)[0])


def test_a_call_word_in_a_deep_report_is_an_error_of_the_site_checks():
    assert checks.check_words("x", "Investors should buy the bank before results.")
