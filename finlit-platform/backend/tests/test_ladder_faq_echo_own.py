"""OWN-AI, item (3) of the coordinator's 24 Dec 2026 list, behind ASK_EXPLAIN: a Learn FAQ answer led by its bold question ("**How often
does the market fall 10%?** In the Nifty 50's ...") repeats the member's own question when that is what they asked. The bold question is
dropped there, but only where the reply the member sees still reads as on their question (ontopic.on_topic on the visible text, against
the member's question: never a hidden heading, never a looser check). Where it would not, the question stays, visible. Switch off: as today."""
import pytest

from finlit.ask import explain, ladder, ontopic
from test_ladder_concept_faq_quoted import GW, SIX, _row


def _line(qid):
    r = _row(qid)
    return r["question"], ladder.piece_lines(ladder.relevant([r["piece"]], r["question"]), r["question"])[0]


def test_the_question_is_dropped_only_where_the_visible_reply_stays_on_topic():
    q, line = _line("BNK-17")                                                   # on topic without its question: dropped
    got = ladder.drop_asked(q, line)
    assert got != line and "**" not in got and ontopic.on_topic(q, got) >= ontopic.ON_TOPIC
    for qid in ("PRT-17", "MKT-24", "PEQ-17", "MAC-10", "CTY-EU-02", "PRT-03"):  # would read off the question without it: kept, visible
        q, line = _line(qid)
        assert ladder.drop_asked(q, line) == line, qid
    other = "- **What do inflation expectation surveys show?** They show ... (FinLit Learn)"
    assert ladder.drop_asked("What is WPI inflation now?", other) == other     # not the member's question: always kept


@pytest.mark.parametrize("qid", SIX + ["CUR-17", "PRT-03"])
async def test_switch_on_every_concept_faq_reply_still_reads_on_topic_as_shown(qid, monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    r = _row(qid)
    got = await ladder.no_model(GW(r["piece"]), r["question"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:300]
    assert ontopic.on_topic(r["question"], got["text"]) >= ontopic.ON_TOPIC    # what the member sees is judged, and passes


async def test_switch_off_the_bold_question_is_kept_as_today(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    r = _row("PRT-17")
    got = await ladder.no_model(GW(r["piece"]), r["question"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert f"**{r['piece']['heading']}**" in got["text"]
