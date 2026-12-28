"""The coordinator's A1 (27 Dec 2026, 12:33): a question about "the company / the bank / the fund / the stock / this ETF / this deal" with none
given asks which one, never "not held"; general questions about "a company" or "a bank" are answered as general."""
import pytest

from finlit.ask import clarify as C

ASKS = [
    ("Is the company's growth coming from volume, price or acquisitions?", "company"),          # COM-10
    ("What is the company's ROCE trend over 10 years?", "company"),                              # COM-13
    ("What are the contingent liabilities, and are any of them material?", "company"),          # COM-19
    ("How much is the CEO paid compared with the median employee?", "company"),                  # COM-26
    ("Are there related-party transactions worth knowing about?", "company"),                    # COM-27
    ("Have insiders bought or sold shares recently?", "company"),                                # COM-32
    ("When are the next results, and what is the record date for the dividend?", "company"),     # COM-37
    ("What is the bank's credit cost trend, and what is management guiding?", "bank"),           # BNK-10
    ("Why did the stock fall even though results beat estimates?", "company"),                     # EST-14
    ("What are the fund's 1, 3, 5 and 10-year returns?", "fund"),                                # MFD-11
    ("Why is this ETF trading at a 5% premium to its NAV?", "ETF"),                              # ETF-07
    ("What is in this sector or thematic ETF, and how concentrated is it?", "ETF"),              # ETF-12
    ("Is the IPO priced high compared with listed peers?", "IPO"),                               # DEA-08
    ("Does the Competition Commission need to approve this deal?", "deal"),                      # DEA-13
    ("What are the terms of this merger (swap ratio, valuation, approvals needed)?", "deal"),    # DEA-10
]
GENERAL = [
    "What should a company's debt-to-equity be, and how do CFOs decide?",                        # DEA-19
    "What must a listed company disclose to the exchange, and how fast (LODR)?",                 # REG-07
    "How should you value a bank (P/B against ROE) compared with other companies?",              # BNK-11
    "What can a company do at GIFT City that it cannot do onshore?",
    "Is an index fund better than an active large-cap fund over 10 years?",
    "What happens to my shares if the company delists?",                                         # DEA-15: a what-if, general
    "Why did the stock market fall today?",
    "What is the share of exports in GDP?",
    "What did the central bank say about liquidity?",
    "What is the dividend yield of the Nifty 50?",                                               # a name given
    # the coordinator's near misses (27 Dec 2026, 12:40)
    "What is the bank rate?",
    "How did the IPO market do this year?",
    "What does company law say about dividends?",
    "How big is the fund industry?",
    "What is the stock exchange's role?",
    "What does the CEO of a listed company have to disclose?",
    "What is a dividend yield?",
    "When is the next results season?",
]


@pytest.mark.parametrize("q,noun", ASKS)
def test_one_never_named_is_asked_which(q, noun):
    phrase = C.unanchored(q, [], None)
    assert phrase
    assert f"Which {noun} do you mean?" in C.which_one(phrase, q)["text"]


@pytest.mark.parametrize("q", GENERAL)
def test_a_general_question_is_never_asked_which(q):
    assert C.unanchored(q, [], None) is None


def test_named_or_asked_from_a_page_is_never_asked():
    assert C.unanchored("What is the company's ROCE trend?", ["TCS"], None) is None
    assert C.unanchored("What is the company's ROCE trend?", [], "TCS") is None


def test_a_definition_part_leads_with_the_glossary_meaning(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    import finlit.ask.nearest as N
    monkeypatch.setattr(N, "have_opener", lambda q: "- CASA ratio: Current-account and savings-account deposits as a share of a bank's total deposits.")
    got = C.which_one("the bank's", "What is the bank's CASA ratio, and why does it matter?")["text"]       # BNK-08
    assert got.startswith("- CASA ratio:") and "Which bank do you mean?" in got
    assert C.which_one("the fund's", "What are the fund's 1, 3, 5 and 10-year returns?")["text"].startswith("Which fund")   # no definition asked
    assert C.which_one("this ETF", "Why is this ETF trading at a premium?")["pages"] == [{"to": "/etfs", "label": "Find it on FinLit"}]


def test_management_of_named_companies_is_never_asked_which():
    assert C.unanchored("What did management say about demand on the last earnings call?", [], None) == "management"      # COM-29
    assert C.unanchored("What did management of the top three FMCG companies say about rural demand?", [], None) is None  # M6-24


def test_the_grader_takes_a_clarify_only_when_it_asks_which_one_and_states_no_figure():
    # the coordinator (27 Dec 2026, 12:40, condition 1)
    from finlit.ask import irischeck
    q, fixed = "What is the company's ROCE trend over 10 years?", {"score": 100.0, "notes": [], "advice": False}
    asks = C.which_one(C.unanchored(q, [], None), q)["text"]
    assert irischeck.verdict(40.0, fixed, True, asks, q, engine=irischeck.CLARIFY_ENGINE) == "pass"
    told = asks + " Reliance's ROCE was 9.8% in FY26."
    assert irischeck.verdict(40.0, fixed, True, told, q, engine=irischeck.CLARIFY_ENGINE) == "fail"          # a figure stated: never a pass
    assert irischeck.verdict(40.0, fixed, True, "ROCE is EBIT over capital employed.", q, engine=irischeck.CLARIFY_ENGINE) == "fail"  # asks nothing
    assert irischeck.clarify_text_ok(C.which_one("this ETF", "Why is this ETF trading at a premium?")["text"])


# The page's company and the conversation's company win before the clarify (condition 3), through the real /api/ask
from test_ask import ask, pg  # noqa: E402
from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pg
async def test_the_pages_company_and_the_conversations_company_win_before_asking_which(app, ingested):  # noqa: F811
    m = await signed_in(app, "a1page@example.com", plan="gold")
    q = "What is the company's ROCE trend?"
    _, ev = await ask(m, q)
    assert ev[-1][1].get("fallback") == "clarify"                                          # asked from nowhere: which company
    _, ev = await ask(m, q, symbol="RELIANCE")
    assert ev[-1][1].get("fallback") != "clarify"                                          # on Reliance's page: Reliance's
    _, ev = await ask(m, q, history=[{"role": "user", "content": "Tell me about Reliance"}, {"role": "assistant", "content": "Reliance ..."}])
    assert ev[-1][1].get("fallback") != "clarify"                                          # after "Tell me about Reliance": Reliance's
