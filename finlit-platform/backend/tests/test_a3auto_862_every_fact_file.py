"""For #862 (A3-auto, 22 Dec 2026): the pipeline builds a report from every stored fact file without stopping. Found while measuring every fixed
note against the 75-word paragraph cap: two fact files built before yearly results were stored (pig iron, insurance distributors: their results
items carry no "years") stopped the balance sheets section with a StopIteration, so their whole report could not be written."""
from __future__ import annotations

import copy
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


def _build_facts(f: dict, doc_id: str):
    from finlit.learn.autowrite import handles, sections
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=doc_id)
    doc, _held = sections.assemble(rep, reg, _writerlike(rep), check=lambda *a: [])
    return doc


@pytest.mark.parametrize("doc_id", ["A-B-metals-mining--ferrous-metals--pig-iron",
                                    "A-B-utilities--other-utilities--multi-utilities",
                                    "A-I-capital-goods--industrial-manufacturing"])
def test_a_fact_file_without_yearly_results_names_no_year_and_says_last_year(doc_id):
    # 23 Dec 2026: the case is made here (results items with their yearly periods taken away), not found in a stored file, because stored
    # files fill in: Insurance Distributors gained yearly results the day this test was written, and Pig Iron and Multi Utilities will too.
    f = copy.deepcopy(json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text(encoding="utf-8")))
    for r in f["results_top"]:
        r.pop("years", None)
    doc = _build_facts(f, doc_id)
    bs = next(s["body_html"] for s in doc["sections"] if s["key"] == "bs")
    assert "Net profit last year ₹ Cr" in re.sub(r"\s+", " ", bs)
