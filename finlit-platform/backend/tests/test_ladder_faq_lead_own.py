"""OWN-AI (run 6 of the answer check, 23 Dec 2026): a Learn "questions people ask" piece is stored as its section's intro, then an answer that
often opens on a pronoun. Pasted as it was, its line read as about nothing (both the on-topic guard and the grader read a line by its first
sentence): MKT-17's exact answer scored 0 and the member got "not held". The intro is dropped, and an answer that cannot stand without its
question is led by it; one that names its own subject keeps its own lead."""
from __future__ import annotations

from finlit.ask import ladder, ontopic

FPI = {"doc": "FPI and DII flows", "section": "Questions people ask", "heading": "Did foreign investors buy or sell in November 2026?",
       "text": "Short answers to what investors ask most about foreign and domestic flows. They bought a net ₹1,35,912 Cr on the exchanges.",
       "cite": "FinLit Learn: FPI and DII flows › Questions people ask · 22 Dec 2026", "link": "/learn/economy/fpi-dii-flows#faq"}
WPI = {"doc": "WPI and producer prices", "section": "Questions people ask", "heading": "What is WPI inflation now?",
       "text": "Short answers about the WPI. 12.29% in October 2026, up from 2.1% a year earlier.",
       "cite": "FinLit Learn: WPI and producer prices › Questions people ask", "link": "/learn/economy/wpi#faq"}
TRADER = {"doc": "Metals & Minerals Trading", "section": "Questions people ask", "heading": "Is a trader's revenue a sign of its size?",
          "text": "Not directly. Its FY26 revenue of ₹13,813 Cr is mostly traded metal passed through.", "cite": "FinLit Learn: Metals & Minerals Trading"}
MKT_17 = "How much did foreign investors (FIIs) buy or sell this month?"


def test_the_section_intro_is_dropped_and_an_answer_needing_its_question_is_led_by_it():
    assert ladder.piece_text(FPI) == "**Did foreign investors buy or sell in November 2026?** They bought a net ₹1,35,912 Cr on the exchanges."
    assert ladder.piece_text(TRADER).startswith("**Is a trader's revenue a sign of its size?** Not directly.")
    assert ladder.piece_text(WPI) == "12.29% in October 2026, up from 2.1% a year earlier."           # names its own figure: its own lead
    plain = {"heading": "What this business is", "section": "Overview", "text": "Banks take deposits and lend."}
    assert ladder.piece_text(plain) == "Banks take deposits and lend."
    assert not [x for x in ladder.piece_lines([FPI, WPI], MKT_17) + ladder.piece_lines_all([FPI, WPI]) if "Short answers" in x]


def test_mkt_17_the_exact_answer_reads_as_on_topic_and_a_question_only_sharing_words_lends_none():
    line = "\n".join(["Intro.", ""] + ladder.piece_lines_all([FPI]))
    assert ontopic.on_topic(MKT_17, line) >= 0.5
    was = f"Intro.\n\n- {' '.join(FPI['text'].split())} ({FPI['cite']})"
    assert ontopic.on_topic(MKT_17, was) < 0.1                                                    # as it was pasted: read as about nothing
    wpi = "\n".join(["Intro.", ""] + ladder.piece_lines_all([WPI]))
    assert ontopic.on_topic("What do inflation expectation surveys show?", wpi) < 0.1


class GW:
    def __init__(self, pieces):
        self.pieces = pieces

    async def json(self, path, params=None, **k):
        if path == "/api/learn/pieces":
            return {"pieces": self.pieces}
        return {"found": False}

    async def call(self, name, args=None, **k):
        if name == "search_documents":
            return {"tool": name, "data": {"learn": self.pieces}}
        raise RuntimeError("not read here")


async def test_mkt_17_is_answered_from_the_flows_faq_and_an_off_topic_short_answer_is_still_hidden():
    got = await ladder.no_model(GW([FPI]), MKT_17, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "They bought a net ₹1,35,912 Cr" in got["text"], got
    got = await ladder.no_model(GW([TRADER]), "What is market capitalisation, and how is it different from enterprise value?",
                                intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and "13,813" not in got["text"]
