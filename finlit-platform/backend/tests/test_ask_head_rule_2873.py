"""The coordinator's review of #2873 (28 Dec 2026, point 1): a pointed word asks back only when it is the head of its phrase (the end, a mark,
a verb, or 's and that one's own measure follow it); never when a noun of its own follows it, never "the deal with/between", never "the
merger of <names>", never a role, rule or definition question, never "the fund that suits me", never the bank or company of a "my/I"
situation. Both lists are the coordinator's own."""
import pytest

from finlit.ask import clarify as C

NEVER_ASKED = [
    "What is the IPO process in India?",
    "How is the IPO price band decided?",
    "Can the bank seize my house if I default on the loan?",
    "What is the scheme information document?",
    "What is the scheme of arrangement?",
    "What is the stock split ratio?",
    "How does the fund manager decide what to buy?",
    "Who regulates the bank deposits in India?",
    "What does the company secretary do?",
    "What is the company law board?",
    "How do I choose the fund that suits me?",
    "What is the auditor's role in fraud detection?",
    "What is the CEO pay ratio?",
    "What is the insurer's solvency ratio rule?",
    "What is the record date in a buyback?",
    "What is the bank nifty level today?",
    "What is the fund of funds structure?",
    "What's the deal with rising gold prices?",
    "What is the deal between India and the EU on trade?",
    "What is the merger of HDFC and HDFC Bank about?",
]
STILL_ASKED = [
    "Have FIIs or mutual funds been buying or selling this stock?",                               # COM-31
    "What does this company make?",
    "How has this fund done in market falls compared with its category?",                         # MFD-10
    "A news site says this company won a ₹5,000 crore order. Is it in the exchange filing?",      # NEW-17
    "How accurate have analyst target prices been for this stock in the past?",                   # EST-10
    "What is the company's capex plan for the next three years, and how will it be funded?",      # COM-17
    "What are the terms of this merger (swap ratio, valuation, approvals needed)?",               # DEA-10
    "What is the bank's credit cost trend, and what is management guiding?",                      # BNK-10
    "Is the IPO priced high compared with listed peers?",                                         # DEA-08
    "How much do these two funds' portfolios overlap?",
    "How does the buyback work, and what is the acceptance ratio likely to be?",                  # COM-39 (a page that asks it answers)
    "Is there an exit load, and when does it end?",                                               # MFD-17
]


@pytest.mark.parametrize("q", NEVER_ASKED)
def test_a_pointed_word_that_is_not_the_head_is_never_asked_back(q):
    assert C.unanchored(q, [], None) is None


@pytest.mark.parametrize("q", STILL_ASKED)
def test_a_pointed_word_that_is_the_head_is_still_asked_back(q):
    assert C.unanchored(q, [], None)
