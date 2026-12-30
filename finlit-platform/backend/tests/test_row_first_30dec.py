"""The coordinator's ruling (30 Dec 2026), with the explained answers on (ladder.branch_rules): when a held row's own question, or a wording
the asked-as file lists under it, is what was asked, the reply is that row, composed first as the designed document, before the Glossary's
designed answer, two meanings side by side and a calculator's made-up example. Not before a held figure when a figure or "now" is asked,
a company's own answer, the advice reply or a "which ...?" question; a plain "What is X?" with a Glossary term keeps the term's meaning
unless the row's own question is that very question."""
import pytest

from finlit.ask import answerdoc, answergeneral, answersend, askedas, ladder


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)


@pytest.mark.parametrize("q", [
    "What is face value, and why does it differ from the share price?",          # BCO-311: own question, more than the term
    "What is the difference between an ETF and a mutual fund?",                  # BHB-019: two meanings before
    "What is an earnings call and why does it matter?",                          # BCP-070: a listed wording
    "How do I plan for a goal like retirement or a child's education?",          # BHB-032: the calculator's example before
    "Why are small company shares on the SME platform riskier?",                 # BHB-005: no figure asked
    "What is market capitalisation, and how is it different from enterprise value?",
])
def test_the_row_asked_comes_first(on, q):
    assert askedas.row_first(q)
    assert answersend._row_first(q)


@pytest.mark.parametrize("q", [
    "What is EBITDA?",                                       # a plain "What is X?": the Glossary's meaning
    "What is face value of a share?",                        # the same, with "of a share"
    "What is the repo rate now?",                            # "now": the held level
    "How much SIP for 1 crore in 15 years?",                 # figures given: the calculator
    "Should I buy Infosys?",                                 # the advice reply
    "Which sector depends most on the monsoon?",             # "which ...?"
    "What is the difference between an ETF and an index fund?",   # no row asks just that
])
def test_the_near_misses_keep_their_answer(on, q):
    assert not askedas.row_first(q)


def test_off_as_before(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert not answersend._row_first("What is the difference between an ETF and a mutual fund?")


LEAD = {"role": "lead", "kind": "faq", "date": "26 Dec 2026",
        "text": "**What is an earnings call, and why does management's commentary move shares?** An earnings call is a meeting, by phone or video, "
                "where a company's managers explain its results to analysts and investors and answer their questions; what they say about demand, "
                "margins, orders and plans can move the share as much as the figures.",
        "source": "FinLit Learn: Company statements for beginners: ROE and ROCE, book value and P/B, profit and cash, equity and debt › Questions "
                  "people ask › What is an earnings call, and why does management's commentary move shares?",
        "link": "finlitventures.com/learn/economy/company-statements-for-beginners#faq"}
MEANING = {"role": "meaning", "kind": "definition", "text": "Earnings call (concall) and transcript: A call where management presents results and "
           "answers questions from analysts and investors.", "source": "FinLit Glossary: Earnings call (concall) and transcript",
           "link": "finlitventures.com/glossary#earnings-call"}


def test_a_listed_wording_gets_the_rows_designed_document(on):
    q = "What is an earnings call and why does it matter?"
    doc = answergeneral.general(q, [LEAD, MEANING])
    assert doc is not None
    text = answerdoc.to_text(doc)
    assert text.startswith("An earnings call is a meeting, by phone or video")
    assert "**" not in text and "(FinLit Learn:" not in text.split("\n")[0]


def test_off_the_listed_wording_leaves_the_text(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert not answergeneral._row_first_lead("What is an earnings call and why does it matter?", LEAD)


def test_the_row_asked_comes_before_two_meanings_side_by_side(on):
    q = "What is market capitalisation, and how is it different from enterprise value?"
    lead = {"role": "lead", "kind": "faq", "date": "23 Dec 2026",
            "text": f"**{q}** Market capitalisation is the value the share market puts on a company's shares: the share price times the number of shares.",
            "source": f"FinLit Learn: Market capitalisation and enterprise value: what each measures, with worked examples › Questions people ask › {q}",
            "link": "finlitventures.com/learn/economy/market-cap-vs-enterprise-value#faq"}
    doc = answergeneral.general(q, [lead])
    assert doc is not None and answerdoc.to_text(doc).startswith("Market capitalisation is the value the share market puts")


def test_how_much_keeps_the_figure_or_the_calculator(on):
    assert not askedas.row_first("How much term life cover do I need?")
