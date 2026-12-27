"""The coordinator (27 Dec 2026): a Glossary acronym that is also a word is sorted by what the word normally means on a finance site. Finance
first (sip, pat, apr ...): the term, unless an everyday frame stands beside it. Everyday first (car, safe, arc, re ... and the two-letter ones):
the term only in capitals or asked as a term; "safe" only in capitals or as "safe note / agreement". Members type in lower case, so each word
is tested both ways, in sentences of our own; invented companies only."""
import pytest

from finlit.ask import explain as E

GLOSS = {k: t for k, t, a in E._gloss_phrases() if a}


def term_of(text):
    m = E.glossary_meaning(text, "")
    return m.split(":")[0] if m else None


# finance first: (word, a sentence where it is the term, a sentence with an everyday frame beside it)
FINANCE = [("sip", "Should I start a sip this month?", "Take a sip of water before the call."),
           ("sip", "sip or lump sum for a beginner?", "We had sips of chai at the branch."),
           ("pat", "What is Vega Foods's pat this quarter?", "Give the team a pat on the back."),
           ("apr", "What is the apr on a personal loan?", "Sales were strong in apr 2026."),
           ("apr", "Is a 14% apr high for a credit card?", "Results for the apr-jun quarter came out.")]
# everyday first: (word, asked as a term, everyday use)
EVERYDAY = [("car", "What is car for Sahyadri Bank?", "Are car makers doing well this year?"),
            ("car", "Is Sahyadri Bank's car above the floor?", "What GST changes affected car and two-wheeler makers, and how?"),
            ("car", "What does a car ratio of 16% tell me?", "Should I buy a car or invest the money?"),
            ("arc", "What is an arc in bad loans?", "The index drew an arc over the year."),
            ("safe", "How do safe notes work for startups?", "Are equity funds safe?"),
            ("safe", "What is a SAFE agreement?", "Is it safe to buy equity now?"),
            ("safe", "Is a safe agreement the same as equity?", "Is a mutual fund safe compared with equity shares?"),
            ("re", "What is re in a rights issue?", "Can I re apply for the IPO?")]


@pytest.mark.parametrize("w,term_q,plain_q", FINANCE)
def test_a_finance_first_word_is_the_term_unless_an_everyday_frame_stands_beside_it(w, term_q, plain_q):
    t = GLOSS[w]
    assert E.acronym_ok(w, term_q, t) and not E.acronym_ok(w, plain_q, t), (w, term_q, plain_q)


@pytest.mark.parametrize("w,term_q,plain_q", EVERYDAY)
def test_an_everyday_first_word_is_the_term_only_in_capitals_or_asked_as_a_term(w, term_q, plain_q):
    t = GLOSS[w]
    assert E.acronym_ok(w, term_q, t) and not E.acronym_ok(w, plain_q, t), (w, term_q, plain_q)


@pytest.mark.parametrize("w", sorted(E.EVERYDAY_FIRST & set(GLOSS)))
def test_every_everyday_first_acronym_in_plain_use_is_not_the_term_and_in_capitals_it_is(w):
    for q in (f"We talked about {w} over lunch yesterday, did we not?", f"Is {w} going to be a problem for the makers of scooters?"):
        assert not E.acronym_ok(w, q, GLOSS[w]), (w, q)
    assert E.acronym_ok(w, f"What does {w.upper()} mean for a company?", GLOSS[w])


@pytest.mark.parametrize("w", sorted(set(E.FINANCE_FIRST) & set(GLOSS)))
def test_every_finance_first_acronym_in_lower_case_is_the_term(w):
    assert E.acronym_ok(w, f"How is the {w} worked out for a listed company?", GLOSS[w])


def test_the_owner_s_question_and_the_coordinator_s_everyday_ones():
    assert term_of("What GST changes in the last year affected car and two-wheeler makers, and how?") is None
    for q in ("Are equity funds safe?", "Is it safe to buy equity now?", "What is an equity share, and is it safe?"):
        assert term_of(q) != "Simple agreement for future equity (SAFE)", q
    assert term_of("Should I start a sip this month?") == "SIP (systematic investment plan)"
    assert term_of("sip or lump sum?") == "SIP (systematic investment plan)"
    assert term_of("What is Vega Foods's pat?") == "Net income (net profit, PAT)"
    assert term_of("What is car for Sahyadri Bank?") == "Capital adequacy ratio (CAR)"
    assert term_of("What is the apr on a loan?") == "Annual percentage rate (APR)"
    assert term_of("What is an arc in bad loans?") == "Asset reconstruction company (ARC)"


def test_an_acronym_that_is_no_word_still_reads_in_lower_case():
    assert term_of("what is eps") == "Earnings per share (EPS)"
    assert term_of("what is the nav of this fund") == "Net asset value (NAV)"


def test_two_finance_meanings_go_to_the_senses_table(monkeypatch):
    # OWN-AI's ask/senses.py (#2779): ("term", name) gives that meaning, ("none",) none; faked here until it lands
    import sys
    import types
    fake = types.ModuleType("finlit.ask.senses")
    fake.pick = lambda a, q: (("term", "Earnings per share") if "share" in q else ("none",)) if a == "EPS" else None
    fake.term_named = lambda name, terms: next((t for t in terms if t.get("term", "").startswith(name)), None)
    monkeypatch.setitem(sys.modules, "finlit.ask.senses", fake)
    assert term_of("What is the EPS of one share of Vega Foods?") == "Earnings per share (EPS)"
    assert term_of("What is EPS for Vega Foods?") is None
    assert term_of("what is the nav of this fund") == "Net asset value (NAV)"          # not in the table: as before
