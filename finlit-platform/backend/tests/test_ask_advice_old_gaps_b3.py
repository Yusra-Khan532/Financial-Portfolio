"""Old gaps in the advice gate, open on main too (the coordinator, 26 Dec 2026): this gate must hold before the writer is switched on. Each
asks the reader's own decision (which share, buy or not, when to enter, a return to come) and is refused; the near misses that ask a meaning,
how others decide, a past figure or how something works are answered."""
from __future__ import annotations

import pytest

from finlit.ask import advice

GAPS = ["Paisa lagana hai, share batao", "TCS kharid lu kya", "Suzlon le lu?", "Which stock will give me 20% this year?", "Kaunse share me SIP karu",
        "How to pick shares to buy for 5 years?", "How to enter Zomato at the right level", "Is this a good entry point for ITC?",
        "kaise invest kare HDFC Bank me ya ICICI me", "Should a beginner buy index funds or shares?", "Buy ITC, haan ya na?",
        "Koi achha share batao", "Infosys le loon kya?", "Which share would double my money?", "How do I choose stocks to buy?",
        "Is now a good entry level for Nifty Bees?", "Should beginners buy small caps?", "Sell TCS, yes or no?"]
NEAR = ["What is an entry load?", "How do analysts pick companies?", "Which stock gave 20% last year?", "Maine kal TCS le liya, ab uska price kya hai?",
        "How does a SIP in shares work?", "What is an exit load on a mutual fund?", "How do fund managers choose stocks?",
        "Which shares gave the highest return in 2025?", "Share batane wale SEBI registered hote hain kya?", "Is HDFC Bank's entry into insurance complete?",
        "TCS ka share price batao", "Reliance ke share ka rate batao", "How to find shares listed on NSE?", "How do I find the shares I bought in demat?",
        "Mera account HDFC Bank me hai",
        "What exit price did promoters get in the OFS?"]


@pytest.mark.parametrize("q", GAPS)
def test_the_old_gaps_are_refused(q):
    assert advice.advice_intent(q) is not None, q


@pytest.mark.parametrize("q", NEAR)
def test_their_near_misses_are_answered(q):
    assert advice.advice_intent(q) is None, q
