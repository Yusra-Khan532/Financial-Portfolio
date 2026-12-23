"""For #862 (A3-auto, 23 Dec 2026): a report the pipeline writes cites only official sources. A3-even-2's audit of main 4dab3de8 found
a company's own site cited as a source in hand-written reports (ranks 264-278: "not an official source", fine for a reported statement,
never for a number). The pipeline must never do that on its own: its sources list is the exchanges, the regulator and FinLit; a KPI's
filing is linked only when its host is official; and the writer's prose carries no links (the registry refuses markup). These tests hold
that for every stored fact file, so a new report written by the pipeline cannot repeat the warning."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FACTS = sorted((ROOT / "docs" / "learn-deep" / "facts").glob("*.json"))


def _writerlike(rep):
    return {s.id: " ".join(("word " * 14 + "end.").capitalize() for _ in range(int(max(s.words)) // 15)) for s in rep.slots()}


def test_every_link_in_a_pipeline_report_is_an_official_source_or_a_finlit_page():
    from finlit.learn import checks
    from finlit.learn.autowrite import handles, sections
    bad = []
    for p in FACTS:
        f = json.loads(p.read_text(encoding="utf-8"))
        reg = handles.Registry(f)
        rep = sections.skeleton(f, reg, doc_id=p.stem)
        doc, _held = sections.assemble(rep, reg, _writerlike(rep), check=lambda *a: [])
        for s in doc["sections"]:
            bad += [f"{p.stem}›{s['key']}: {i.what}" for i in checks.check_links(s["key"], s["body_html"]) if i.rule == "official_source"]
    assert bad == []


def test_the_sources_list_names_the_exchanges_the_regulator_and_finlit_only():
    from finlit.learn import checks
    from finlit.learn.autowrite import sections
    hosts = {re.sub(r"^https?://(www\.)?", "", u).split("/")[0] for _t, u in sections.SOURCES}
    assert hosts and all(any(h == o or h.endswith("." + o) for o in checks.OFFICIAL) for h in hosts), hosts


@pytest.mark.parametrize("prose", ['See <a href="https://www.ludlowjute.com/">the company</a>.', "See https://www.ludlowjute.com for more."])
def test_the_writer_cannot_put_a_company_site_into_the_prose(prose):
    from finlit.learn.autowrite import handles, sections
    p = ROOT / "docs" / "learn-deep" / "facts" / "A-B-capital-goods--industrial-manufacturing--railway-wagons.json"
    f = json.loads(p.read_text(encoding="utf-8"))
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=p.stem)
    slot = next(s for s in rep.slots() if s.id == "overview.lead") if any(s.id == "overview.lead" for s in rep.slots()) else rep.slots()[0]
    prose_all = _writerlike(rep)
    prose_all[slot.id] = prose
    doc, held = sections.assemble(rep, reg, prose_all, check=None)
    html_all = " ".join(s["body_html"] for s in doc["sections"])
    assert "ludlowjute" not in html_all, held
