"""For #862 (A3-auto, 24 Dec 2026): the generator never writes the group's count of listed companies bare (task #834's rule; the audit's
bare_counts, which A3-odd turns from a warning into an error).

Found on report 235 (Railway Wagons): three bare "3 companies". Causes:
- every count's live mark was dropped: a count's key took one decimal (a:companies:1 writes "3.0"), which never matched the printed "3";
- the company cards' opening sentence printed the number of cards, which is the group's count when the cards cover the whole group;
- the key-highlights spread and the margin fallback printed counts of a part that equal the group's count when every company reported.

Now counts carry their live mark, those sentences are dated or say which part they count, and a written sentence that still prints the group's
count bare is dated at render ("(FinLit's data of <day>)")."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
ALL = sorted(p.stem for p in FACTS.glob("*.json"))
WAGONS = "A-B-capital-goods--industrial-manufacturing--railway-wagons"
SMALL = "A-B-financial-services--banks--public-sector-bank"        # every one of its 12 banks reported: the part counts equal the group's


def _facts(doc_id):
    return json.loads((FACTS / f"{doc_id}.json").read_text("utf-8"))


def _doc(facts, prose=None):
    from finlit.learn.autowrite import handles, sections
    reg = handles.Registry(facts)
    rep = sections.skeleton(facts, reg, doc_id=facts["doc_id"])
    if prose is None:
        return sections.assemble(rep, reg, {})[0], reg
    return sections.assemble(rep, reg, prose(rep), check=lambda *a: [])[0], reg


def test_a_count_keeps_its_live_mark():
    from finlit.learn.autowrite import handles
    reg = handles.Registry(_facts(WAGONS))
    assert reg.handles["g.companies"].mark == "a:companies:0"
    assert '<span class="lv" data-lv="a:companies:0">3</span>' in reg.fill("g.companies")
    assert all(reg.handles[h].mark.endswith(":0") for h in ("g.companies_100cr", "g.rose_1y", "g.fell_1y") if reg.handles[h].mark)


@pytest.mark.parametrize("doc_id", ALL)
def test_no_report_the_generator_writes_has_a_bare_group_count(doc_id):
    """Every fact file, with the writer's slots both held (the fallbacks) and written (a writer-like text from every handle)."""
    import deep_report_audit as audit
    from test_a3auto_862_every_fact_file import _writerlike
    facts = _facts(doc_id)
    for prose in (None, _writerlike):
        doc, _ = _doc(facts, prose)
        assert audit.bare_counts(doc, facts) == [], doc_id


def test_a_writer_sentence_with_the_group_count_bare_is_dated_at_render():
    from finlit.learn.autowrite import handles
    reg = handles.Registry(_facts(SMALL))
    out = reg.render_text("Net profit grew at {{g.q_grew}} banks in {{q.label}}.")
    assert f"(FinLit's data of {reg.day})" in out, out


def test_a_live_or_dated_count_is_left_as_written():
    from finlit.learn.autowrite import handles
    reg = handles.Registry(_facts(SMALL))
    live = reg.render_text("The industry has {{g.companies}} listed companies.")
    assert 'data-lv="a:companies:0"' in live and "FinLit's data of" not in live
    dated = reg.render_text("Net profit grew at {{g.q_grew}} banks on {{g.date}}.")
    assert dated.count(reg.day) == 1


def test_a_count_of_a_part_that_differs_from_the_group_is_not_touched():
    from finlit.learn.autowrite import handles
    reg = handles.Registry(_facts(WAGONS))
    out = reg.render_text("Two companies make wagons.")
    assert out == "Two companies make wagons."


def test_report_235_on_file_has_no_bare_count():
    import deep_report_audit as audit
    doc = json.loads((DEEP / f"{WAGONS}.json").read_text("utf-8"))
    assert audit.bare_counts(doc, _facts(WAGONS)) == []
