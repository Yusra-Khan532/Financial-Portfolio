"""The coordinator (27 Dec 2026, B3's run of the owner's 35 questions): "What GST changes in the last year affected car and two-wheeler makers,
and how?" was given the meaning of "Capital adequacy ratio (CAR)". An acronym of FinLit's Glossary that is also an everyday word or a company's
word is read as the term only when the question writes it in capitals, or asks in the term's own field. Every such acronym is listed and
tested in lower case."""
import pytest

from finlit.ask import explain as E

GLOSS = {k: t for k, t, a in E._gloss_phrases() if a}


def term_of(text):
    m = E.glossary_meaning(text, "")
    return m.split(":")[0] if m else None


@pytest.mark.parametrize("w", sorted(E.PLAIN_ACRONYMS & set(GLOSS)))
def test_every_plain_word_acronym_in_lower_case_outside_its_field_is_not_the_term(w):
    t = GLOSS[w]
    for q in (f"We talked about {w} over lunch yesterday, did we not?", f"Is {w} going to be a problem for the makers of scooters?"):
        assert term_of(q) != t["term"], (w, q)
        assert not E.acronym_ok(w, q, t), (w, q)


@pytest.mark.parametrize("w", sorted(E.PLAIN_ACRONYMS & set(GLOSS)))
def test_the_same_acronym_in_capitals_is_the_term(w):
    assert E.acronym_ok(w, f"What does {w.upper()} mean for a company?", GLOSS[w])


def test_the_owner_s_question_and_its_near_misses():
    assert term_of("What GST changes in the last year affected car and two-wheeler makers, and how?") is None
    assert term_of("What is Sahyadri Bank's CAR?") == "Capital adequacy ratio (CAR)"
    assert term_of("What is the PAT of Vega Foods?") == "Net income (net profit, PAT)"
    assert term_of("pat on the back for the team at Vega Foods") is None
    assert E.acronym_ok("car", "is the bank's car above the capital adequacy floor", GLOSS["car"])        # the term's own field
    assert E.acronym_ok("sip", "how much should my monthly sip in mutual funds be", GLOSS["sip"])
    assert not E.acronym_ok("sip", "should I take a sip of tea before trading", GLOSS["sip"])


def test_an_acronym_that_is_no_everyday_word_still_reads_in_lower_case():
    assert term_of("what is eps") == "Earnings per share (EPS)"
    assert term_of("what is the nav of this fund") == "Net asset value (NAV)"
