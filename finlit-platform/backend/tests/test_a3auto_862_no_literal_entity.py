"""For #862 (24 Dec 2026, the coordinator; AI-CONTENT's v6 test): the refineries deep report showed "Mangalore Refinery &amp;amp;
Petrochemicals" — its HTML held the name escaped twice. No page text may carry a literal entity: in every report the generator writes (every
fact file, the writer's slots held and written) and in every deep report on file. The generator's escaping is now idempotent (sections.esc,
handles._esc): a name or a writer's text that arrives already escaped is read back first."""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"
sys.path.insert(0, str(Path(__file__).resolve().parent))
ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|nbsp|#x?[0-9a-fA-F]+);")


def literal_entities(doc):
    """Each entity a reader would see as text: the page text after the browser reads the HTML once."""
    out = []
    for s in doc.get("sections") or []:
        for part in ("title", "lead", "body_html"):
            shown = html.unescape(re.sub(r"<[^>]+>", " ", s.get(part) or ""))
            out += [f"{s.get('key')} {part}: {shown[max(0, m.start() - 40):m.end() + 20]!r}" for m in ENTITY.finditer(shown)]
    for k in ("title", "sub"):
        out += [f"{k}: {doc.get(k)!r}" for _ in ENTITY.finditer(html.unescape(str(doc.get(k) or "")))]
    return out


@pytest.mark.parametrize("doc_id", sorted(p.stem for p in FACTS.glob("*.json")))
def test_no_report_the_generator_writes_shows_a_literal_entity(doc_id):
    from test_a3auto_862_every_fact_file import _writerlike

    from finlit.learn.autowrite import handles, sections
    facts = json.loads((FACTS / f"{doc_id}.json").read_text("utf-8"))
    reg = handles.Registry(facts)
    rep = sections.skeleton(facts, reg, doc_id=doc_id)
    for doc in (sections.assemble(rep, reg, {})[0], sections.assemble(rep, reg, _writerlike(rep), check=lambda *a: [])[0]):
        assert literal_entities(doc) == [], doc_id


def test_a_name_that_arrives_already_escaped_is_shown_once():
    from finlit.learn.autowrite import handles, sections
    facts = json.loads((FACTS / "A-B-oil-gas-consumable-fuels--petroleum-products--refineries-marketing.json").read_text("utf-8"))
    for c in facts["companies"]:
        c["name"] = c["name"].replace("&", "&amp;")              # as if the source had escaped it
    reg = handles.Registry(facts)
    doc, _ = sections.assemble(sections.skeleton(facts, reg, doc_id=facts["doc_id"]), reg, {})
    assert literal_entities(doc) == []
    assert "Mangalore Refinery &amp; Petrochemicals" in json.dumps(doc, ensure_ascii=False)
    assert sections.esc("A &amp; B") == sections.esc("A & B") == "A &amp; B"


def test_a_writers_text_with_an_entity_is_shown_once():
    from finlit.learn.autowrite import handles
    facts = json.loads((FACTS / "A-B-oil-gas-consumable-fuels--petroleum-products--refineries-marketing.json").read_text("utf-8"))
    reg = handles.Registry(facts)
    assert reg.render_text("Oil &amp; gas refiners.") == reg.render_text("Oil & gas refiners.") == "Oil &amp; gas refiners."


@pytest.mark.parametrize("path", sorted(DEEP.glob("*.json")), ids=lambda p: p.stem)
def test_no_deep_report_on_file_shows_a_literal_entity(path):
    assert literal_entities(json.loads(path.read_text("utf-8"))) == []
