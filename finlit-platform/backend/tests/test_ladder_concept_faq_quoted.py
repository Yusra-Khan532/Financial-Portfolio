"""AI-CONTENT's finding on main 4dab3de8 (23 Dec 2026, the coordinator's train-25 ask): six questions whose concept docs exist got the link-only
"not held" reply although the Learn search returns each doc's FAQ, the question word for word, as its top piece: BNK-17, PRT-17, MKT-24,
PEQ-17, MAC-10, CTY-EU-02. The FAQ's answer was pasted without its question (piece_text led with the question only when the answer opened on a
pronoun or a few words), so the on-topic guard read an answer that never says "how often", "fail" or "cheaper" and scored it 0.00. A FAQ whose
question IS the member's (the Learn search's own rule: alike by FAQ_LEAD, three shared words at least) is now led by it, as the signed-in answer
writes it; a FAQ that only shares words with the question still is not, so it lends no topic it does not have."""
import json
from pathlib import Path

import pytest

from finlit.ask import ladder, ontopic

ROWS = json.loads((Path(__file__).parent / "fixtures" / "concept_faq_pieces.json").read_text(encoding="utf-8"))["rows"]
SIX = ["BNK-17", "PRT-17", "MKT-24", "PEQ-17", "MAC-10", "CTY-EU-02"]


def _row(i):
    return next(r for r in ROWS if r["id"] == i)


@pytest.mark.parametrize("qid", SIX + ["CUR-17", "PRT-03"])
def test_the_faq_written_for_the_question_is_quoted_on_topic(qid):
    r = _row(qid)
    lines = ladder.piece_lines(ladder.relevant([r["piece"]], r["question"]), r["question"])
    assert lines and lines[0].startswith(f"- **{r['piece']['heading']}** "), lines
    assert ontopic.on_topic(r["question"], "Answer\n" + "\n".join(lines)) >= ontopic.ON_TOPIC, lines[0][:200]


class GW:
    def __init__(self, piece):
        self.piece = piece

    async def json(self, path, params=None, **k):
        if path == "/api/learn/pieces":
            return {"pieces": [self.piece]}
        return {}


@pytest.mark.parametrize("qid", SIX)
async def test_with_no_model_the_six_are_answered_from_their_faq_never_not_held(qid):
    r = _row(qid)
    got = await ladder.no_model(GW(r["piece"]), r["question"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:300]
    shown = ladder.piece_text(r["piece"], r["question"])
    from finlit.ask import explain
    lead = f"**{r['piece']['heading']}** "
    if explain.on() and lead not in got["text"]:      # #2619: a bold question repeating the member's is dropped where the reply reads on topic without it; the answer's own words are still required
        shown = shown.replace(lead, "", 1)
    words = shown.split()
    assert " ".join(words[:12]) in got["text"]


def test_a_faq_that_only_shares_words_is_not_led_by_its_question():
    piece = dict(_row("MKT-24")["piece"], heading="How often do levels update?")
    q = "How often does the market fall 10% or more in a year?"
    assert not ladder.piece_text(piece, q).startswith("**How often do levels update?**")
    piece2 = dict(_row("CUR-17")["piece"], heading="What do inflation expectation surveys show?")
    assert not ladder.piece_text(piece2, "What is WPI inflation now?").startswith("**")


def test_without_a_question_the_old_rule_stands():
    p = _row("MKT-24")["piece"]
    assert not ladder.piece_text(p).startswith("**")


def test_a_question_led_line_still_passes_the_advice_check():
    # OWN-AI's check (23 Dec 2026): a FAQ heading with "should" in it must not trip describe_only and drop the line
    p = {"doc": "Investing outside India", "heading": "Should I worry about the rupee falling when I invest abroad?",
         "section": "Questions people ask", "text": "Short answers on investing abroad. A falling rupee raises the rupee value of money held "
         "abroad; FinLit shows the rupee rate since 2016.", "cite": "FinLit Learn: Investing outside India › Questions people ask · 23 Dec 2026",
         "link": "/learn/economy/investing-outside-india#faq"}
    q = "Should I worry about the rupee falling when I invest abroad?"
    lines = ladder.piece_lines(ladder.relevant([p], q), q)
    assert lines[0].startswith("- **Should I worry about the rupee falling when I invest abroad?** A falling rupee")
    assert ladder.describe_only(["From FinLit Learn:"] + lines) == ["From FinLit Learn:"] + lines
