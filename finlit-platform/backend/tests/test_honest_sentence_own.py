"""The honest not-held sentence (the coordinator, 27 Dec 2026, 12:12 and 12:22): "FinLit does not hold a figure that answers this directly
...; nothing is guessed." never stands in a member's answer, from any path; it is "FinLit doesn't hold an answer to this question." or,
with the subject read, "FinLit doesn't hold <subject>.". Stored conversations still hold the old line, and it still reads as a gap."""
from finlit.ask import ladder, nearest
from finlit.ask.ontopic import honest_gap


def test_the_old_sentence_is_gone_from_every_constant():
    for text in (ladder.HAVE_INTRO, ladder.HAVE_SUBJECT, nearest.GAP):
        assert "answers this directly" not in text and "nothing is guessed" not in text.lower()
    assert nearest.GAP == "FinLit doesn't hold an answer to this question."


def test_both_new_lines_and_the_old_one_read_as_an_honest_gap():
    assert honest_gap("FinLit doesn't hold an answer to this question.\n- Pages: finlitventures.com/learn")
    assert honest_gap("FinLit doesn't hold the implied volatility of Infosys options. It may not be in the filings.")
    assert honest_gap('FinLit does not hold a figure that answers this directly on "X?": it may not be held. Nothing is guessed.')
    assert not honest_gap("Gross NPA at public sector banks was 1.69% in Sep 2026.")


def test_a_glossary_term_is_never_said_not_held(monkeypatch):
    monkeypatch.setattr(nearest, "glossary_term", lambda q: {"term": "Implied volatility (IV)"} if "volatility" in q else None)
    assert ladder._have_line("What is the implied volatility of Infosys options before results?") == \
        "FinLit doesn't hold the implied volatility of Infosys options."              # what was asked, beyond the held meaning
    assert ladder._have_line("What is implied volatility?") == "FinLit doesn't hold an answer to this question."   # its meaning is held
    assert ladder._have_line("What is the global growth outlook for 2027?") == "FinLit doesn't hold the global growth outlook."
    text, _ = ladder.have_text("Is the stock market open on this holiday?", [])
    assert text.startswith("FinLit doesn't hold an answer to this question.") and "answers this directly" not in text


def test_a_held_subject_said_not_held_is_no_honest_gap_and_still_fails(monkeypatch):
    # the coordinator (27 Dec 2026, 12:33, D): the grader learns the new opening only as the old one's equal, never wider
    from finlit.ask import irischeck
    monkeypatch.setattr(nearest, "glossary_term", lambda q: {"term": "Inflation"} if "Inflation" in q else
                        ({"term": "Put-call ratio (PCR)"} if "put-call" in q.lower() or "PCR" in q else None))
    ok = {"own": {"ok": True}}
    for held in ("FinLit doesn't hold Inflation.", "FinLit doesn't hold the put-call ratio (PCR).", "FinLit doesn't hold PCR."):
        assert not honest_gap(held), held
        assert irischeck.verdict(40, ok, True, held) == "fail", held                    # graded as any other answer
    for gap in ("FinLit doesn't hold an answer to this question.", "FinLit doesn't hold the implied volatility of Infosys options.",
                'FinLit does not hold a figure that answers this directly on "X?". Nothing is guessed.'):
        assert honest_gap(gap) and irischeck.verdict(40, ok, True, gap) == irischeck.GAP, gap
