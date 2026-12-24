"""OWN-AI (the coordinator, 24 Dec 2026, AI-CONTENT's finding, h2h M6-28): with no model, a question whose topic names report sections showed
only those sections' leads, and a Learn FAQ written for that very question (its heading is the question, word for word: written_for), returned
first by the open search, never reached the reply; above the leads stood "FinLit's data read for this holds nothing on market share". Now a
written-for piece leads, the sections follow it, and no "holds nothing" or "does not keep" line is said above an answer written for the
question. Without a written-for piece, the sections answer alone, as before (steel's risks, IT margins, the EV share)."""
from __future__ import annotations

from finlit.ask import ladder
from test_ladder_sections_own import EV, FERROUS, GENERIC, GW, IT, STEEL, STEEL_DOC, _doc

M628 = "Which companies in the paints industry gained or lost market share over the last two years, judged from their revenues?"
PAINTS = "/learn/sectors/consumer-durables/consumer-durables/paints"
PAINTS_DOC = _doc("Paints", PAINTS,
                  ("peer", "Scale and peers", "Asian Paints is the largest of the listed paint makers by market value.", False),
                  ("cos", "Companies", "Seven listed paint companies are covered.", False))
B89 = {"doc": "Paint makers' revenue shares", "heading": M628,
       "text": "From FinLit's own results, Asian Paints' share of the listed paint makers' revenue went from 52.1% in FY24 to 49.8% in FY26; "
               "Berger Paints' from 17.0% to 17.6%; Kansai Nerolac's from 12.4% to 11.9%.",
       "cite": f"FinLit Learn: Paint makers' revenue shares › Questions people ask › {M628} · 24 Dec 2026",
       "link": "/learn/concepts/b89#faq"}
OTHER = {"doc": "Paints", "heading": "The industry today", "text": "Decorative paints are most of the industry's sales.",
         "cite": "FinLit Learn: Paints › The industry today · 18 Dec 2026", "link": PAINTS + "#overview"}


def test_the_case_reads_the_paints_sections_and_the_faq_is_written_for_the_question():
    assert ladder.industry_doc(M628) is None and ladder.section_topics(M628) == ["peer", "cos"]
    assert ladder.written_for(B89, M628) and not ladder.written_for(OTHER, M628)


async def test_m628_a_piece_written_for_the_question_leads_the_sections_and_no_holds_nothing_line_is_said():
    got = await ladder.no_model(GW({PAINTS: PAINTS_DOC}, [B89, OTHER]), M628, intro=ladder.DATA_INTRO_NO_MODEL)
    text = got["text"]
    assert got["rung"] == "data" and "offTopic" not in got, text[:1500]
    assert "Asian Paints' share of the listed paint makers' revenue went from 52.1% in FY24 to 49.8% in FY26" in text, text[:1500]
    assert text.index("52.1% in FY24") < text.index("largest of the listed paint makers by market value")     # the answer first
    assert "holds nothing on market share" not in text and "does not keep" not in text, text[:800]
    assert "Decorative paints are most of the industry's sales" not in text      # only the written-for piece joins the sections


async def test_without_a_written_for_piece_the_sections_answer_alone_and_the_gap_is_still_said():
    got = await ladder.no_model(GW({PAINTS: PAINTS_DOC}, [OTHER]), M628, intro=ladder.DATA_INTRO_NO_MODEL)
    text = got["text"]
    assert "largest of the listed paint makers by market value" in text and "Decorative paints" not in text
    assert "holds nothing on market share" in text                                 # the honest line stays when nothing answers


async def test_non_regression_section_questions_read_as_before():
    steel = (await ladder.no_model(GW({FERROUS: STEEL_DOC}), STEEL, intro=ladder.DATA_INTRO_NO_MODEL))["text"]
    assert steel.index("Imports (+65.8% in October 2026)") < steel.index("JSW Steel and Tata Steel") and "blast furnaces" not in steel
    near = dict(B89, heading="Which paint companies grew fastest?")              # a FAQ on another question is not written for this one
    paints = (await ladder.no_model(GW({PAINTS: PAINTS_DOC}, [near]), M628, intro=ladder.DATA_INTRO_NO_MODEL))["text"]
    assert "52.1% in FY24" not in paints and "holds nothing on market share" in paints
    for q in (IT, EV):                                                            # their sections' reads are unchanged by the fix
        gw = GW({}, GENERIC)
        await ladder.no_model(gw, q, intro=ladder.DATA_INTRO_NO_MODEL)
        assert [p for path, p in gw.calls if path == "/api/learn/ai"] == [{"id": d, "q": ""} for d in ladder.sub_docs(q, ladder.industry_doc(q))]
