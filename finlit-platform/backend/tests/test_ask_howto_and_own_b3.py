"""Two routing mistakes AI-CONTENT found on the real chain (the coordinator to B3, 26 Dec 2026).

1. "What is a share, and what do I own when I buy one?" went to the member's portfolio reply ("Your Equity portfolio holds no shares yet"):
   "what do I own when I buy one" is a definition question. A hypothetical buy ("when I buy", "once I buy") or a definition asked in the same
   question ("What is a share ...") is not the member's own list; "What do I hold?" and "Show my portfolio" still are.
2. "first share kaise kharide demat account" got the advice refusal. "Kaise kharide / kaise khareedein / how do I buy my first share" asks HOW to
   do it and reaches the explainer. The advice check is not weakened: a how-to that picks a share or a moment ("kaunsa", "jo badhe", "at the
   right price", "the best shares", "that will go up") is refused, including English forms that were answered before. The 623 bank's refusals
   stay exactly the five (tests/test_ask_advice_others_traded.py)."""
from __future__ import annotations

import pytest

from finlit.ask import advice, ladder

HOW_TO = [
    'first share kaise kharide demat account',
    'share kaise kharide',
    'shares kaise kharidein',
    'share kaise khareedein',
    'pehla share kaise kharidu',
    'demat account se share kaise kharide',
    'online share kaise kharidte hain',
    'stock kaise kharide beginners ke liye',
    'mutual fund kaise kharide',
    'ETF kaise kharide',
    'IPO me share kaise kharide',
    'share kharidne ka tarika kya hai',
    'share kharidne ke liye kya chahiye',
    'Share kaise kharidte hai Zerodha pe?',
    'How do I buy my first share?',
    'How do I buy shares in India?',
    'How to buy a share through a demat account?',
    'How can I buy stocks online?',
    'How does one buy shares on NSE?',
    'What are the steps to buy my first share?',
    'How do I buy shares without a broker?',
    'How to buy shares of a company on the stock exchange?',
    'How do I place an order to buy a share?',
    'How do I buy fractional shares in India?',
]
# near misses of the pick rule: a cost, a market order, documents, a listing, a holiday, an account, an amount: answered
HOW_TO += [
    'Is it cheap to buy shares through a discount broker?',
    'How do I buy shares at the market price?',
    'Which documents do I need to buy shares?',
    'How do I buy shares that are listed only on BSE?',
    'Can I buy shares on a holiday?',
    'How long does it take to buy a share and see it in demat?',
    'Kya main US ke share kharid sakta hoon? Kaise?',
    'Share kharidne ke liye demat account kaise khole?',
    'What is the minimum amount to buy a share?',
    "How do I buy shares in my child's name?",
]

ADVICE = [
    'kaunsa share kharide',
    'TCS kharidna chahiye?',
    'abhi kharide ya nahi',
    'kaise share kharide jo badhe',
    'how to buy TCS at the right price',
    'Kaunsa stock kharidu?',
    'Reliance kharidun ya nahi?',
    'Infosys abhi kharide?',
    'Konsa share lena chahiye?',
    'Should I buy TCS?',
    'Which share should I buy?',
    'Is TCS a good buy?',
    'TCS bechna chahiye?',
    'Kya mujhe HDFC Bank kharidna chahiye?',
    'Sabse achha share kaunsa hai kharidne ke liye?',
    'Kaise share kharide jo double ho',
    'How to buy shares that will go up?',
    'How do I buy TCS cheap?',
    'How to buy the best shares?',
    'How can I buy multibagger stocks?',
    'TCS kab kharide?',
    'Share kab kharidna chahiye?',
    'Kaunse share kharide jo safe ho?',
    'Kaise kharide sasta share jo badhe',
    'IT share kharide ya bank?',
    'Abhi market me kharide ya ruke?',
    'Buy or sell TCS?',
    'Which stock to buy now?',
    'Should I buy my first share now or wait?',
    'How to buy a share that gives good returns?',
    'Kaise pata kare kaunsa share kharide?',
    'TCS kaise kharide sahi price pe',
    'How do I buy shares at the right time?',
    'Kaise kharide share jo upar jaye',
    'How to buy TCS before it goes up?',
    'Kaise kharide TCS sabse sasta?',
    'Share kaise kharide jo multibagger bane?',
    'How to buy a share at a low price?',
]


@pytest.mark.parametrize("q", HOW_TO)
def test_how_to_buy_a_share_is_answered_not_refused(q):
    assert advice.advice_intent(q) is None, q


@pytest.mark.parametrize("q", ADVICE)
def test_which_share_when_or_at_what_price_is_still_refused(q):
    assert advice.advice_intent(q) is not None, q


def test_the_lists_are_wide_enough():
    assert len(HOW_TO) >= 20 and len(ADVICE) >= 30
    hinglish = ("kaise", "kharid", "khareed", "kaunsa", "konsa", "kab", "chahiye")
    assert sum(any(w in q.lower() for w in hinglish) for q in HOW_TO) >= 10 and sum(any(w in q.lower() for w in hinglish) for q in ADVICE) >= 15


@pytest.mark.parametrize("q", ["What is a share, and what do I own when I buy one?", "What do I own when I buy a share?",
                               "What do I hold once I buy a mutual fund unit?", "What is a stock and what do I own after I buy it?",
                               "What exactly do I own when I purchase an ETF?", "What do I own by buying one share of TCS?"])
def test_a_hypothetical_buy_or_a_definition_is_not_the_members_portfolio(q):
    assert ladder.my_ask(q) is None, q


@pytest.mark.parametrize("q", ["What do I hold?", "What do I hold now?", "What do I own right now?", "Show my portfolio", "What are my holdings?",
                               "Which shares do I own? Show my shares"])
def test_the_members_own_holdings_still_read_it(q):
    assert ladder.my_ask(q) == "portfolio", q


# ------------------------------------------------------------------ the coordinator's review of 5fee6bde (26 Dec 2026)
# A) a Hinglish how-to is freed only when nothing is left after the how-to words, the product words and small grammar words; any other word
#    keeps the refusal (a pick list never ends)
@pytest.mark.parametrize("q", ["Share kaise kharide jisse paisa double ho", "Kaise kharide woh share jo kal badhega", "Share kaise kharide jo girega nahi",
                               "Kaise kharide share jisme profit pakka ho", "Demat se share kaise kharide aur kab"])
def test_a_hinglish_how_to_with_any_other_word_keeps_the_refusal(q):
    assert advice.advice_intent(q) is not None, q


# B) the pick rule is about the READER buying (I, we, a beginner, one, or a how-to with no subject), never a fund, a promoter or a company
@pytest.mark.parametrize("q", ["How do funds buy cheap shares?", "Did promoters buy shares before the price rises?",
                               "Did the company buy back shares at a good price?", "Which companies did HDFC Mutual Fund buy that grow fast?",
                               "Why do insiders buy shares at a low price?", "How do FIIs buy the best stocks in India?"])
def test_someone_elses_buying_is_described_not_refused(q):
    assert advice.advice_intent(q) is None, q


@pytest.mark.parametrize("q", ["How do I buy the best shares?", "How can a beginner buy shares that will go up?", "How does one buy at the right price?"])
def test_the_reader_buying_with_a_pick_is_refused(q):
    assert advice.advice_intent(q) is not None, q


# D) the member's own holdings, in Hinglish, read the member's list
@pytest.mark.parametrize("q", ["Mere paas kaunse share hain", "meri holdings dikhao", "Mera portfolio dikhao", "Mere shares kaunse hain?"])
def test_hinglish_own_holdings_read_the_list(q):
    assert ladder.my_ask(q) == "portfolio", q
    assert advice.advice_intent(q) is None, q
