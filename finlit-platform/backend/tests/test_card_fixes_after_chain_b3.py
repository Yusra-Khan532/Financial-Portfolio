"""Two of B3's fixes from the local run of the owner's 35 (the coordinator, 27 Dec 2026), stacked after the chain:
1. Row 05: the switch-on form of a Glossary card dropped the worked example ("Share price ₹600 ... P/E = ₹600 ÷ ₹40 = 15"), the most useful line
   for a beginner, because it filled the context only "when a place is left empty". The example always goes in; "On FinLit" is the line that
   gives way when there are more than three.
2. Row 17: when one company is named but FinLit does not hold one of its two bases, the basis card gives the Glossary's own entry for the two
   bases instead of no card (the chain fell through to an unrelated answer)."""
from __future__ import annotations

import pytest

from finlit.ask import basiscard as B, cards, shapedcards as SH
from test_basis_card_m9q17 import _gw


def test_the_worked_example_is_always_kept_and_on_finlit_gives_way():
    idx = cards.glossary_index()
    pe = cards.term_of("P/E")
    assert pe and pe.get("example") and pe.get("how") and pe.get("formula") and pe.get("finlit")      # all four held: the case row 05 met
    parts = SH.define_parts(pe, idx, cards.GLOSSARY_SOURCE)
    ctx = " ".join(parts.context)
    assert "Example:" in ctx and "₹600" in ctx and "15" in ctx
    assert len(parts.context) <= 3 and not any(c.startswith("On FinLit:") for c in parts.context)
    assert [c.split(":")[0] for c in parts.context] == ["How it is read", "Formula", "Example"]


def test_with_no_example_on_finlit_keeps_its_place():
    t = dict(cards.term_of("P/E"))
    t.pop("example", None)
    parts = SH.define_parts(t, cards.glossary_index(), cards.GLOSSARY_SOURCE)
    assert [c.split(":")[0] for c in parts.context] == ["How it is read", "Formula", "On FinLit"]


@pytest.mark.parametrize("held", [{"std": False, "con": True}, {"std": True, "con": False}])
async def test_a_basis_not_held_for_the_named_company_gives_the_glossarys_card(held):
    card = await B.basis_card(_gw(**held), "Explain the difference between standalone and consolidated results, using Tata Steel as the example.")
    assert card and card["kind"] == "define"
    assert card["text"].startswith("Consolidated and standalone results: Standalone results cover only the listed company itself.")


async def test_the_value_card_survives_a_company_summary_that_cannot_be_read():
    # the local run of the 35 on the live data pack (row 03): the summary is read only for the company's display name, and a read that fails
    # must never sink the card while the P/E is held; the symbol stands in for the name
    from finlit.ask import companies, valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    companies._cache.update(at=0.0, names=[], symbols=set())
    g = full_gw()
    real_json = g.json

    async def no_summary(path, params=None, **kw):
        if path == "/api/stocks/ASIANPAINT":
            from finlit.ask.tools import ToolError
            raise ToolError("not stored")
        return await real_json(path, params, **kw)
    g.json = no_summary
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    assert c and c["text"].splitlines()[0].startswith("ASIANPAINT (ASIANPAINT): its P/E against its own past and its peers")
    assert any(l.startswith("- P/E now: 70.00× (TTM)") for l in c["text"].splitlines())
    companies._cache.update(at=0.0, names=[], symbols=set())
