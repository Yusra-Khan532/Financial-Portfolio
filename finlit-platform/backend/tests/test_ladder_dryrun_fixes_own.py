"""B7's dry run of the answer check on OWN-AI's chain (23 Dec 2026, the coordinator's (A)): a Learn section's lead opens with its subject in the
cited section's own words (M6-26, M6-23, M6-29, M6-08 were on-subject but did not say so first); the GST doc's "how to read it" is not served for
"what do high-frequency indicators say about demand" (ECO-17); a question about one company's own figures that names none gets the honest reply,
never the industry's lines (BNK-10)."""
from __future__ import annotations

from finlit.ask import ladder

M6_26 = "How does the power demand trend in India look this year, and which listed power companies benefit?"
ECO_17 = "What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?"
BNK_10 = "What is the bank's credit cost trend, and what is management guiding?"


def test_a_section_lead_opens_with_its_subject_from_the_cited_section():
    assert ladder.subject_first("Power use rose 21.9% to 159.8 billion units in October 2026.", "Power", "Demand and market size") == (
        "Power, demand and market size: Power use rose 21.9% to 159.8 billion units in October 2026.")
    assert ladder.subject_first("The RBI raised the repo rate by 0.5 points.", "Banks", "Policy and regulation").startswith("Banks, policy and regulation: ")
    assert ladder.subject_first("Power, demand and market size: x.", "Power", "Demand and market size") == "Power, demand and market size: x."
    assert ladder.subject_first("x", "Banks", "NPA and capital") == "Banks, NPA and capital: x"            # an acronym keeps its capitals
    doc = {"found": True, "doc": "Power", "as_of": "2026-12-18", "sections": [
        {"key": "demand", "section": "Demand and market size", "answer_line": "Power use rose 21.9% in October 2026.", "link": "/learn/p#demand"}]}
    got = ladder.section_pieces([doc], ["demand"], M6_26)
    assert got[0]["text"] == "Power, demand and market size: Power use rose 21.9% in October 2026."


def test_eco_17_does_not_read_how_to_read_the_gst_figure_and_collections_still_do():
    assert ladder.economy_docs(ECO_17) == []
    assert ladder.economy_docs("What were GST collections in November 2026?") == [("/learn/economy/gst-rates-and-council", ("read",))]


class GW:
    async def json(self, path, params=None, **k):
        return {"pieces": [{"doc": "Banks", "heading": "The industry today", "text": "The operating setting at the end of 2026 has four parts: "
                            "bank credit rose 19.3%, and credit costs stayed low.", "cite": "FinLit Learn: Banks", "link": "/learn/b"}]}


async def test_bnk_10_one_unnamed_banks_figures_get_the_honest_reply_never_the_industrys_lines():
    assert ladder.one_unnamed(BNK_10, []) and not ladder.one_unnamed(BNK_10, ["HDFCBANK"])
    assert not ladder.one_unnamed("Which banks have the lowest credit cost?", [])
    got = await ladder.no_model(GW(), BNK_10, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and "operating setting" not in got["text"], got["text"]
