"""For #862 (A3-auto, 24 Dec 2026): a count of one takes the singular, and report 235 (Railway Wagons) reads every company's shareholding.

Report 235's free Key highlights, FAQ and Method read "the 1 companies with five quarters of results" and "grew at 1 companies": the skeleton
printed every count with "companies", and only one of the three wagon makers has five quarters of results. Nine published one-company
sub-industries would read "1 listed companies" on their next write. Now the assembler writes the singular; a live count of one is written
fixed (the night's fill can never print "2 company"), except the group's own count, which keeps its live mark (task #834).

On 24 Dec 2026 FinLit's ownership route began listing Jupiter Wagons and Titagarh Rail Systems (A12b's #2498 fallback and C2's capture), so
235's ownership paragraph now reads their Sep 2026 patterns, and names Oriental Rail's latest (Jun 2026) as left out."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"
WAGONS = "A-B-capital-goods--industrial-manufacturing--railway-wagons"
ONE = re.compile(r"(?<![\d,.₹])1(?:</span>)? (?:listed |other )?companies")
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.mark.parametrize("text, want", [
    ("the 1 companies with five quarters", "the 1 company with five quarters"),
    ('grew at <span class="lv" data-lv="a:with_pe_ttm:0">1</span> companies and', "grew at 1 company and"),
    ('<span class="lv" data-lv="a:companies:0">1</span> listed companies worth', '<span class="lv" data-lv="a:companies:0">1</span> listed company worth'),
    ("the 1 companies' revenue", "the 1 company’s revenue"),
    ("the 11 companies", "the 11 companies"),
    ("₹1 companies", "₹1 companies"),
    ("2,1 companies", "2,1 companies"),
])
def test_a_count_of_one_takes_the_singular(text, want):
    from finlit.learn.autowrite.sections import _agree
    assert _agree(text) == want


@pytest.mark.parametrize("doc_id", sorted(p.stem for p in FACTS.glob("*.json")))
def test_no_report_the_generator_writes_says_1_companies(doc_id):
    from test_a3auto_862_every_fact_file import _writerlike

    from finlit.learn.autowrite import handles, sections
    facts = json.loads((FACTS / f"{doc_id}.json").read_text("utf-8"))
    reg = handles.Registry(facts)
    rep = sections.skeleton(facts, reg, doc_id=doc_id)
    for doc in (sections.assemble(rep, reg, {})[0], sections.assemble(rep, reg, _writerlike(rep), check=lambda *a: [])[0]):
        assert not ONE.search(json.dumps(doc, ensure_ascii=False)), doc_id


def test_report_235_on_file_says_1_company_and_reads_every_shareholding():
    doc = json.loads((DEEP / f"{WAGONS}.json").read_text("utf-8"))
    assert not ONE.search(json.dumps(doc, ensure_ascii=False))
    val = next(s["body_html"] for s in doc["sections"] if s["key"] == "val")
    assert "40.46% of Titagarh Rail Systems and 68.31% of Jupiter Wagons" in val
    assert "to 11.38% from 10.87%" in val and "to 3.02% from 3.47%" in val and "0.06%" in val
    assert "not yet in FinLit's data" in val and "Jun 2026" in val                  # Oriental Rail's own latest quarter, named
    assert "the two larger companies' patterns are not yet in FinLit's data" not in val


def test_report_235s_facts_hold_the_figures_its_ownership_paragraph_quotes():
    o = json.loads((FACTS / f"{WAGONS}.json").read_text("utf-8"))["ownership"]
    by = {c["symbol"]: c["holders"] for c in o["companies"]}
    assert (o["from"], o["to"]) == ("Jun 2026", "Sep 2026")
    assert by["TITAGARH"]["promoter"]["to"] == 40.46 and by["JWL"]["promoter"]["to"] == 68.31
    assert (by["TITAGARH"]["fii"]["from"], by["TITAGARH"]["fii"]["to"]) == (10.87, 11.38)
    assert (by["JWL"]["fii"]["from"], by["JWL"]["fii"]["to"]) == (3.47, 3.02)
    assert by["ORIRAIL"]["promoter"]["to"] is None
