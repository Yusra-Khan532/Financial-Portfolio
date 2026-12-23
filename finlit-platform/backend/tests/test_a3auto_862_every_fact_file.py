"""For #862 (A3-auto, 22 Dec 2026): the pipeline builds a report from every stored fact file without stopping. Found while measuring every fixed
note against the 75-word paragraph cap: two fact files built before yearly results were stored (pig iron, insurance distributors: their results
items carry no "years") stopped the balance sheets section with a StopIteration, so their whole report could not be written."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = sorted((ROOT / "docs" / "learn-deep" / "facts").glob("*.json"))


def _writerlike(rep):
    """Prose shaped like the writer's (tests/test_a3auto_862_server.py): sentences of fifteen words, each slot's most words."""
    return {s.id: " ".join(("word " * 14 + "end.").capitalize() for _ in range(int(max(s.words)) // 15)) for s in rep.slots()}


def _build(path: Path):
    from finlit.learn.autowrite import handles, sections
    f = json.loads(path.read_text(encoding="utf-8"))
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=path.stem)
    doc, _held = sections.assemble(rep, reg, _writerlike(rep), check=lambda *a: [])
    return f, doc


def test_there_are_stored_fact_files():
    assert len(FACTS) > 200


def test_every_stored_fact_file_builds_a_report_with_every_section():
    stopped = []
    for p in FACTS:
        try:
            _f, doc = _build(p)
        except Exception as exc:          # noqa: BLE001 - the test names every file that stops, with why
            stopped.append(f"{p.stem}: {type(exc).__name__} {exc}")
            continue
        assert doc["sections"], p.stem
    assert stopped == []


@pytest.mark.parametrize("doc_id", ["A-B-metals-mining--ferrous-metals--pig-iron",   # 23 Dec 2026: Insurance Distributors' company is stored now
                                    "A-B-utilities--other-utilities--multi-utilities"])   # (yearly results), so another real file without years
def test_a_fact_file_without_yearly_results_names_no_year_and_says_last_year(doc_id):
    p = ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json"
    f, doc = _build(p)
    assert not any(r.get("years") for r in f["results_top"])          # the case: results items without yearly periods
    bs = next(s["body_html"] for s in doc["sections"] if s["key"] == "bs")
    assert "Net profit last year ₹ Cr" in re.sub(r"\s+", " ", bs)
