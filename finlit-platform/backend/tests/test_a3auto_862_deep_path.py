"""For #862 (A3-auto, 24 Dec 2026): every deep report the generator writes carries its Learn address (tree slug) as "path".

Report 235 (Railway Wagons, #2499) went to main with "path": null, as 237 had before it: the hand build called the skeleton without a path, the
fact file's "path" was read from a key the tree node does not have, and the assembler copied whatever it was given. data-even's guard
(test_a3_deep_report_paths, #2507) caught it. Now the tree address always wins, in the skeleton, the assembler and the fact builder, and a
report with no address at all is refused instead of written."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DOC = "A-I-capital-goods--industrial-manufacturing"


def _facts(doc_id=DOC):
    return json.loads((FACTS / f"{doc_id}.json").read_text("utf-8"))


def _assemble(facts, **kw):
    from finlit.learn.autowrite import handles, sections
    reg = handles.Registry(facts)
    doc, _ = sections.assemble(sections.skeleton(facts, reg, **kw), reg, {})
    return doc


def _slug(doc_id):
    from finlit.learn import tree
    return tree.by_id()[doc_id]["slug"]


@pytest.mark.parametrize("facts_path", [None, "", "/learn/sectors/somewhere/else"])
def test_the_report_carries_its_tree_address_whatever_the_fact_file_says(facts_path):
    facts = _facts()
    facts["path"] = facts_path
    doc = _assemble(facts, doc_id=DOC)
    assert doc["path"] == _slug(DOC) and doc["path"].startswith("/learn/")


def test_a_hand_build_that_gives_no_path_still_gets_the_tree_address():
    facts = _facts()
    facts.pop("path", None)
    assert _assemble(facts, doc_id=DOC)["path"] == _slug(DOC)          # the call report 235's build made


def test_the_doc_id_from_the_fact_file_is_enough():
    facts = _facts()
    facts["path"] = None
    assert _assemble(facts)["path"] == _slug(DOC)


def test_a_skeleton_given_a_wrong_path_is_corrected_at_assembly():
    from finlit.learn.autowrite import handles, sections
    facts = _facts()
    reg = handles.Registry(facts)
    rep = sections.skeleton(facts, reg, doc_id=DOC)
    rep.path = None
    doc, _ = sections.assemble(rep, reg, {})
    assert doc["path"] == _slug(DOC)


def test_a_report_with_no_address_at_all_is_refused_not_written_with_a_null_path():
    from finlit.learn.autowrite import handles, sections
    facts = _facts()
    facts["doc_id"], facts["path"] = "not-a-learn-doc", None
    reg = handles.Registry(facts)
    with pytest.raises(ValueError, match="no path"):
        sections.assemble(sections.skeleton(facts, reg, doc_id="not-a-learn-doc"), reg, {})


def test_a_doc_outside_the_tree_keeps_the_path_it_was_given():
    facts = _facts()
    facts["doc_id"] = "not-a-learn-doc"
    assert _assemble(facts, doc_id="not-a-learn-doc", path="/learn/x")["path"] == "/learn/x"


def test_the_pipeline_build_writes_the_tree_address():
    from finlit.learn.autowrite import store
    facts = _facts()
    facts["path"] = None
    assert store.build(DOC, facts, {})["report"]["path"] == _slug(DOC)


def test_the_fact_builder_takes_the_address_from_the_tree_nodes_slug():
    """The fact builder (network-bound, so read, not run) sets "path" from the tree node's "slug"; nodes have no "path" key."""
    from finlit.learn import tree
    assert all("path" not in n for n in tree.by_id().values())
    src = (ROOT / "backend" / "scripts" / "deep_report_facts.py").read_text("utf-8")
    assert re.search(r'"path": d\.get\("slug"\)', src) and not re.search(r'"path": d\.get\("path"\)', src)
