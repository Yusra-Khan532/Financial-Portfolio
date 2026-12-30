"""The coordinator (29 Dec 2026): "averaging down" is a term FinLit explains (#2931's B99, "What is averaging down, and what are its
risks?"). With #2923's rules on (ladder.branch_rules), the approved row's own words, word for word, pass the answer's advice check, its
worked example on assumed figures included; anything else in the text is judged as always, and a listed company's name stays refused. A
question on when or on what to average down gets the advice reply. With the rules off, both are main's, word for word. The graders'
check (service.reads_like_advice, service.ADVICE) is unchanged."""
import json

import pytest

from finlit.ask import advice, api, ladder, service
from finlit.ask import companies as C

Q = "What is averaging down, and what are its risks?"
A1 = ("Averaging a falling share means purchasing more of it after its price has fallen, which lowers the average cost; it helps only if the "
      "price recovers, and adds to the loss if the fall reflects a lasting problem in the business.")
A2 = ("As a worked example on assumed figures, 100 shares at ₹200 and 100 more at ₹100 give an average cost of ₹150, so the price has to "
      "climb back to ₹150 to break even, not to ₹200.")
A3 = ("A fall that keeps going leaves a larger part of the money in one share, as the answer on concentration explains, and a share that "
      "falls 50% needs a 100% gain to recover.")
CITE = (f"(FinLit Learn: Saving, investing, risk and return › Questions people ask › {Q} · 29 Dec 2026, "
        "finlitventures.com/learn/economy/saving-investing-risk-and-return#faq)")


@pytest.fixture
def row(tmp_path, monkeypatch):
    """B99 as #2931 writes it: the short answer and the FAQ block on the page."""
    doc = {"doc_id": "B99", "ai_answers": [{"q": "Something else?", "a": "Not this one."}, {"q": Q, "a": A1}],
           "sections": [{"key": "faq", "body": (f'<details class="kd-dd"><summary>{Q}</summary><div><p>{A1} {A2} {A3}</p></div></details>'
                                               '<details class="kd-dd"><summary>Other?</summary><div><p>Other.</p></div></details>')}]}
    (tmp_path / "B99.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(service, "ROWS_DIR", tmp_path)
    service._approved_said.cache_clear()
    monkeypatch.setitem(C._cache, "names", [("itc", "ITC", False), ("tata consultancy services", "TCS", False)])
    monkeypatch.setitem(C._cache, "symbols", {"ITC", "TCS"})
    yield
    service._approved_said.cache_clear()


def _rules(monkeypatch, on):
    monkeypatch.setattr(ladder, "branch_rules", lambda: on)


def test_the_row_s_own_words_are_read_from_its_answer_and_its_page(row):
    said = service._approved_said()
    assert Q in said and A1 in said and A2 in said and A3 in said
    assert "Other." not in said and "Not this one." not in said
    assert list(said) == sorted(said, key=len, reverse=True)


@pytest.mark.parametrize("text", [
    f"- **{Q}** {A1} {CITE}",                                         # the FAQ line, as the ladder shows it
    f"- **{Q}** {A1} {A2} {A3} {CITE}",                                # the whole answer, the worked example's figures included
    f"{A1}\n\nFinLit answers this as: \"{Q}\", from its Learn pages, as of 29 Dec 2026.",
])
def test_the_approved_row_passes_with_the_rules_on_and_the_graders_check_is_unchanged(row, monkeypatch, text):
    _rules(monkeypatch, True)
    assert service.reads_like_advice(text)                           # the graders' check: unchanged
    assert service.approved_row_only(text)
    assert not service.answer_reads_like_advice(text)
    assert ladder.describe_only([text]) == [text]


def test_with_the_rules_off_the_row_is_withdrawn_as_on_main(row, monkeypatch):
    _rules(monkeypatch, False)
    text = f"- **{Q}** {A1} {CITE}"
    assert service.answer_reads_like_advice(text)
    assert ladder.describe_only([text]) == []


@pytest.mark.parametrize("text", [
    "You could average down here.",
    "Is it time to average down?",
    "Should I average down on ITC?",
    f"- **{Q}** {A1} You could average down here. {CITE}",            # the row's words with advice of its own beside them
    f"- **{Q}** {A1} {A2} ITC has fallen 30% this year. {CITE}",       # a listed company named beside the row
    f"- **{Q}** {A1} TCS {CITE}",                                      # its symbol too
    f"- **What is averaging down?** {A1} {CITE}",                      # not the approved row's question, word for word
    f"- **{Q}** Averaging a falling share means purchasing more of it after its price has fallen. {CITE}",   # a sentence not its own
    f"- **{Q}** {A2.replace('₹200', '₹2,000')} {CITE}",                 # its figures changed
])
def test_near_misses_stay_refused_with_the_rules_on(row, monkeypatch, text):
    _rules(monkeypatch, True)
    assert service.answer_reads_like_advice(text)


def test_a_text_with_no_advice_words_is_untouched(row, monkeypatch):
    _rules(monkeypatch, True)
    assert not service.approved_row_only(A1)
    assert not service.answer_reads_like_advice(A1)


def test_no_row_in_the_data_passes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "ROWS_DIR", tmp_path)
    service._approved_said.cache_clear()
    try:
        _rules(monkeypatch, True)
        assert service._approved_said() == ()
        assert service.answer_reads_like_advice(f"- **{Q}** {A1} {CITE}")
    finally:
        service._approved_said.cache_clear()


@pytest.mark.parametrize("q", ["Is it time to average down?", "Should I average down on ITC?", "Can I average down now?", "When to average down?",
                               "Is it a good idea to average down?", "Average down on TCS?", "You could average down here"])
def test_when_or_on_what_to_average_down_is_advice(q):
    assert advice.averaging_intent(q) == "averaging"


@pytest.mark.parametrize("q", ["What is averaging down?", Q, "What does averaging down mean in stocks?", "How does averaging lower my cost?",
                               "What are the risks of averaging down in a falling market?"])
def test_what_averaging_down_is_stays_a_meaning(q):
    assert advice.averaging_intent(q) is None
    assert advice.advice_intent(q) is None


def _rule(q):
    return advice.advice_intent(q) or api.averaging_rule(q)      # as api.ask reads it, on the line the advice tests find


def test_the_question_rule_runs_only_with_the_rules_on(monkeypatch):
    _rules(monkeypatch, True)
    assert _rule("Is it time to average down?") == "averaging"
    assert _rule("Should I average down on ITC?") == "should_i"     # main's rule first, as on main
    assert _rule("What is averaging down?") is None
    _rules(monkeypatch, False)
    assert _rule("Is it time to average down?") is None             # main's, word for word
    assert _rule("Should I average down on ITC?") == "should_i"


ROW = ("Saving", "economy/saving", "26 Dec 2026", "What is averaging down, and what are its risks?",
       "Averaging a falling share means buying more of it after its price has fallen, which lowers the average cost. As a worked example "
       "on assumed figures, 100 shares at ₹200 and 100 more at ₹100 give an average cost of ₹150. A share that falls 50% needs a 100% gain "
       "to recover.")


def test_a_meaning_asked_as_a_row_s_first_part_leads_with_its_meaning_never_a_figure(monkeypatch):
    """The coordinator (30 Dec 2026): "What is averaging down?" is led by the row's meaning, not its third sentence."""
    monkeypatch.setattr(ladder, "_pack_faqs", lambda: [ROW])
    got = ladder.first_part_meaning("What is averaging down?")
    assert got is not None and got[4].startswith("Averaging a falling share means")
    assert ladder.first_part_meaning("what is averaging down") == got
    assert ladder.first_part_meaning("What are its risks?") is None          # the second part: the part rules, as before
    assert ladder.first_part_meaning("Is averaging down risky?") is None
