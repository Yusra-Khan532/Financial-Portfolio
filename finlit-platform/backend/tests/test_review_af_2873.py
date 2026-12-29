"""The coordinator's second #2873 review (28 Dec 2026, 50 new questions), points A to F, on the REAL Learn pack and Glossary, each with the
coordinator's wording and two of our own.

A. a held row is never lost behind a line that holds less of what was asked (held_over; the FAQ waiver with no head noun);
B. "FinLit doesn't hold X" only after the Glossary (terms and aliases) and every Learn FAQ question find nothing on X (found_on_pages);
   "What is <term> in/of <context>?" is "What is <term>?" (cards.define_term); "What did the RBI say about X?" reads the RBI's own FAQ;
C. a subject never replaces "Both" or "They" inside a sentence: the two things are named ("NBFCs and banks both lend");
D. a shared verb, number or currency word is no subject (subject_gate);
E. "What is X?" never leads with how many X (count_not_lead; pack_answer and held_answer skip a "How many" FAQ);
F. "What is X now?" leads with the newest held level of X (level_now_leads)."""
from __future__ import annotations

import re

import pytest

from finlit.ask import answergeneral as G
from finlit.ask import cards, ladder
from finlit.ask.faqlead import answer_line


def _faq(q: str) -> str:
    """The pack's own FAQ pair for a question, as an FAQ line."""
    for title, path, _as_of, asked, answer in ladder._pack_faqs():
        if asked == q:
            return f"- **{asked}** {answer} (FinLit Learn: {title} › Questions people ask › {asked} · 28 Dec 2026, finlitventures.com{path}#faq)"
    raise AssertionError(f"the Learn pack holds no FAQ {q!r}")


def _faq_with(rx: str) -> str:
    """The pack's first FAQ pair whose answer matches rx, as an FAQ line."""
    for title, path, _as_of, asked, answer in ladder._pack_faqs():
        if re.search(rx, answer):
            return f"- **{asked}** {answer} (FinLit Learn: {title} › Questions people ask › {asked} · 28 Dec 2026, finlitventures.com{path}#faq)"
    raise AssertionError(f"the Learn pack holds no FAQ answer for {rx!r}")


# ---- A

REPO_CUTS = "How quickly do repo rate cuts reach home-loan and deposit rates?"
FLOATING = "How does a floating home-loan rate change when the repo rate moves?"
FORMULA = ("- Money earning r a year for n years is multiplied by (1 + r)^n; CAGR, EMI, present value and real return each rearrange that one "
           "formula. (FinLit Learn: Money arithmetic: compounding, CAGR, EMI, present value and real return › The formulas · 28 Dec 2026, "
           "finlitventures.com/learn/economy/money-arithmetic#what)")


@pytest.mark.parametrize("q", ["What does a rate cut do to my home loan EMI?",                       # the coordinator's
                               "What happens to my home loan EMI when the RBI cuts rates?",           # ours
                               "How does a repo rate cut change a home loan EMI?"])                  # ours
def test_a_the_repo_cut_row_leads_never_the_formula(q):
    searched = ["From FinLit Learn:", _faq(REPO_CUTS), _faq(FLOATING), FORMULA]
    got = ladder.held_over(["From FinLit Learn:", FORMULA], searched, q)
    assert got and "repo" in got[1] and "Money earning r" not in got[1], got


def test_a_an_faq_explains_a_question_with_no_head_noun():
    assert ladder.held_answer(["From FinLit Learn:", _faq(REPO_CUTS)], "What does a rate cut do to my home loan EMI?")
    assert G._faq_names_it("What does a rate cut do to my home loan EMI?", REPO_CUTS)


# ---- B

@pytest.mark.parametrize("q", ["What is the STT on option selling?",                                  # the coordinator's
                               "What is the STT on options?",                                         # ours
                               "What is a circuit filter?"])                                          # the coordinator's
def test_b_a_thing_the_glossary_names_is_never_said_not_held(q):
    assert ladder._have_reply_line(q) == "FinLit doesn't hold an answer to this question."
    doc = G.honest(q, [])
    assert doc is not None and "doesn't hold an answer to this question." in G.D.to_text(doc).split("\n")[0]
    assert "Glossary" in G.D.to_text(doc)                                                             # that page linked


@pytest.mark.parametrize("x, term", [("the STT", "STT"), ("a circuit filter", "Circuit"),
                                     ("the record date and the ex-date", "Record date"), ("EMI (equated monthly instalment)", "EMI")])
def test_b_the_search_reads_glossary_terms_and_aliases(x, term):
    got = ladder.found_on_pages("q", x)
    assert got and term in got["label"], got


@pytest.mark.parametrize("x", ["the term premium", "an ESOP pool"])
def test_b_a_shared_word_alone_is_no_find(x):
    got = ladder.found_on_pages("q", x)
    assert got is None or "Grey market" not in got["label"] and "Fixed deposit" not in got["label"]


def test_b_one_companys_figure_is_not_looked_for():
    assert ladder.found_on_pages("q", "the implied volatility of Infosys options") is None


@pytest.mark.parametrize("q", ["What is GMP in an IPO?", "What does GMP mean for an IPO?", "What is GMP in IPOs?"])
def test_b_a_term_asked_in_a_context_is_the_term(q):
    t = cards.define_term(q)
    assert t and t["term"] == "Grey market premium (GMP)"


def test_b_a_place_or_a_time_asks_the_level_never_the_meaning():
    assert cards.define_term("What is the repo rate in India?") is None
    assert cards.define_term("What is NAV in mutual funds?")["term"] == "Net asset value (NAV)"


@pytest.mark.parametrize("q", ["What did the RBI say about growth?", "What has the RBI said on growth?",
                               "What does the RBI think about growth this year?"])
def test_b_what_the_rbi_said_is_its_own_faq(q):
    got = ladder.pack_answer(q)
    assert got and "7.5%" in got[1] and "RBI expect for growth" in got[1], got


# ---- C

BOTH = _faq("What is the difference between an NBFC and a bank?")


@pytest.mark.parametrize("q", ["What is the difference between NBFC and bank?", "What is the difference between a bank and an NBFC?",
                               "Difference between NBFC and bank?"])
def test_c_both_names_the_two_never_the_difference(q):
    answer = re.sub(r"^- \*\*[^*]+\*\*\s", "", BOTH[:ladder._cite_at(BOTH)]).strip()
    got = answer_line(answer, "What is the difference between an NBFC and a bank?", q)
    assert not got.startswith("Both the difference") and "difference between" not in got.split(",")[0]
    assert re.match(r"(?:NBFCs and banks|Banks and NBFCs) both lend|Both lend", got), got


def test_c_they_takes_no_subject_that_is_no_thing():
    assert answer_line("They borrow from banks.", "What is the gap between X and Y?", "What is the gap between X and Y?") in (
        "Xs and Ys borrow from banks.", "They borrow from banks.")


# ---- D

RUPEE = ("- Why the Federal Reserve: FBIL's reference rates for the rupee start only in July 2018, and RBI's archive of earlier rates is closed "
         "to FinLit's reader, so ten years come from the Fed's H.10. (FinLit Learn: The rupee against the dollar › Sources · 28 Dec 2026, "
         "finlitventures.com/learn/economy/rupee-dollar#sources)")
SME = ("- Once notified, listing on the SME platform would follow market value after the issue, the profit test would average ₹3 crore over "
       "three years, and applications would start at ₹1 lakh. (FinLit Learn: SEBI's board meeting of 22 December 2026 › What changed · "
       "28 Dec 2026, finlitventures.com/learn/economy/sebi-board-22-dec-2026#changed)")


@pytest.mark.parametrize("q, line", [("How do I start investing with 5000 rupees?", RUPEE), ("Can I start investing with 1000 rupees a month?", RUPEE),
                                     ("How should I begin investing with ₹5,000?", RUPEE), ("Tell me about the IPO market this year", SME),
                                     ("How is the IPO market this year?", SME), ("What is happening in the IPO market?", SME)])
def test_d_a_shared_verb_number_or_currency_is_no_subject(q, line):
    kept, gone = ladder.subject_gate(["From FinLit Learn:", line], q)
    assert not any(x.startswith("- ") for x in kept) and gone == [line]


def test_d_a_line_that_names_the_subject_stays():
    fewer = ("- Fewer IPOs, SEBI action and market falls would show first. (FinLit Learn: Other Capital Market related Services › Risks and "
             "shocks · 28 Dec 2026, finlitventures.com/learn/x#risks)")
    kept, gone = ladder.subject_gate(["From FinLit Learn:", SME, fewer], "How is the IPO market doing in 2026?")
    assert kept[1] == fewer and not gone


# ---- E

DEMATS = "How many demat accounts does India have?"


@pytest.mark.parametrize("q", ["What is a demat account and why do I need it?", "What is a demat account and why would I need one?",
                               "What is a demat account?"])
def test_e_what_is_x_never_leads_with_how_many_x(q):
    assert not any("crore" in x for x in ladder.pack_answer(q))
    assert not ladder.held_answer(["From FinLit Learn:", _faq(DEMATS)], q)


def test_e_a_count_goes_after_a_line_that_explains():
    explains = ("- To buy a share in India, a person needs a trading account with a SEBI-registered stockbroker and a demat account. (FinLit "
                "Learn: x › y · 28 Dec 2026, finlitventures.com/learn/x#y)")
    got = ladder.count_not_lead(["From FinLit Learn:", _faq(DEMATS), explains], "What is a demat account and why do I need it?")
    assert got[1] == explains


@pytest.mark.parametrize("q", ["What is a demat account and why do I need it?", "What is a demat account and why would I need one?"])
def test_e_the_meaning_answers_what_it_is_and_why_it_is_needed(q):
    assert cards.define_term(q)["term"] == "Demat account"


# ---- F

STRENGTHS = _faq_with(r"CPI inflation of 6\.17% in November 2026")


@pytest.mark.parametrize("q", ["What is the inflation rate in India right now?", "What is India's current inflation?", "What is CPI inflation now?"])
def test_f_what_is_x_now_leads_with_the_newest_held_level(q):
    got = ladder.level_now_leads(["From FinLit Learn:", STRENGTHS], ["From FinLit Learn:", STRENGTHS], q)
    assert got[1].startswith("- India's CPI inflation was 6.17% in November 2026."), got[1]
    assert "(FinLit Learn:" in got[1]                                              # with the row's own cite


def test_f_a_level_abroad_is_never_india_s():
    got = ladder.level_now_leads(["From FinLit Learn:", STRENGTHS], [], "What is US inflation now?")
    assert got == ["From FinLit Learn:", STRENGTHS]


def test_f_line_one_with_no_figure_gives_way_to_the_held_level():
    meaning = {"role": "lead", "kind": "faq", "source": "FinLit Learn: CPI inflation (retail) › Questions people ask › What is CPI inflation?",
               "text": "**What is CPI inflation?** The yearly change in prices households pay for a fixed basket of goods and services."}
    level = {"role": "fact", "kind": "fact", "source": "FinLit Learn: x",
             "text": "India's CPI inflation was 6.17% in November 2026."}
    assert G.general("What is CPI inflation now?", [meaning, level], []) is None          # the composed text leads with the level


# ---- CodeQL (#2873): the sentence splitter never walks a run of blanks

def test_fifty_thousand_tabs_split_in_milliseconds():
    import time

    from finlit.ask.sentsplit import sentences
    G.held_score("What is the repo rate?", "x", "")                       # the Glossary and the pack read once, outside the clock
    for text in ("A." + "\t" * 50000 + "x", ("Rate. " + "\t" * 20) * 2500, "a. " * 20000):
        t = time.perf_counter()
        sentences(text)
        sentences(text, lines=True, bars=True)
        G.held_score("What is the repo rate?", text, "")
        G._whole(text + "...")
        assert time.perf_counter() - t < 0.5


def test_the_splitter_keeps_the_old_sentences():
    from finlit.ask.sentsplit import sentences
    assert sentences("One. Two!  Three\n4 x | five", lines=True, bars=True) == ["One.", "Two!", "Three", "4 x", "five"]
    assert sentences("6.17% in Nov. Prices rose.", "A-Z₹0-9", ".!?") == ["6.17% in Nov.", "Prices rose."]


# The coordinator's third #2873 review (28 Dec 2026, 40 new questions): three replies worse.

@pytest.mark.parametrize("asked,held,same", [
    ("What is a demat account?", "How many demat accounts are there?", False),       # what X is never how many X
    ("What is an IPO refund?", "How long does an IPO refund take?", False),
    ("What is a promoter?", "Who are the promoters?", False),
    ("What is a buyback?", "Why do companies buy back shares?", False),
    ("What is the STT on F&O?", "How much is the STT on F&O?", True),                 # a rate or an amount, asked both ways
    ("What is the CRR now?", "How much is the CRR?", True),
])
def test_the_shape_of_the_asking_must_agree_for_a_straight_faq(asked, held, same):
    from finlit.ask import faqlead
    assert faqlead.straight(asked, held) is same


@pytest.mark.parametrize("q,thing", [
    ("How are silver prices doing?", False), ("How is the steel sector doing?", False), ("What are the rules for F&O?", False),
    ("How is the economy doing?", False), ("Who are the promoters?", True), ("What is the dividend?", True),
    ("What is the share price?", True), ("How much debt does it carry?", True), ("What is its operating margin?", True),
])
def test_only_a_company_s_thing_is_asked_back(q, thing):
    assert ladder.company_thing_asked(q) is thing


@pytest.mark.parametrize("q,plain", [
    ("How long does an IPO refund take?", True), ("When is the next Budget?", True), ("Why did the rupee fall?", True),
    ("How do I know if a share is overvalued?", True), ("What is an IPO refund?", False), ("How much is the IPO refund fee?", False),
    ("How many demat accounts are there?", False), ("How long is the ELSS lock-in?", False),
])
def test_a_how_when_or_why_question_gets_the_plain_honest_sentence(q, plain):
    assert G.plain_gap_asked(q) is plain
    line = G.plain_gap(q, "FinLit doesn't hold an IPO refund.")
    assert (line == "FinLit doesn't hold an answer to this question.") is plain
    assert G.plain_gap(q, "Demat account: an account.") == "Demat account: an account."       # an answer is never touched


def test_how_long_an_ipo_refund_takes_is_never_said_as_an_ipo_refund_not_held(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder._have_line("How long does an IPO refund take?") == "FinLit doesn't hold an answer to this question."
