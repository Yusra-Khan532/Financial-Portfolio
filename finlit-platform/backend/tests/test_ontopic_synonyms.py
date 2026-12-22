"""The market's own names joined (post-freeze follow-up to #2270): the three finance answers the word test refused share no word with their
question, so a line on the Nifty or the Sensex is on "the stock market", "worth" is value, a market cap is a company's value, and passenger
vehicles are cars. A joined name never lets an off-topic question through on its own."""
from finlit.ask import ontopic as O

I = "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n- "


def _shown(q, line):
    return O.on_topic(q, I + line) >= O.ON_TOPIC


def test_the_nifty_is_the_stock_market():
    assert _shown("How is the stock market doing today?", "The Nifty 50 closed at 25,123.45 on 22 Dec 2026, up 0.6% [FinLit market overview]")


def test_worth_is_value_and_market_cap_is_value():
    assert _shown("What is the value of the Indian stock market?", "Listed Indian companies are worth ₹4,62,00,000 Cr together on 19 Dec 2026 [FinLit]")
    assert _shown("What is the market cap of the Nifty 50?", "The Nifty 50 companies are worth ₹2,01,40,000 Cr together on 19 Dec 2026 [NSE]")
    assert _shown("What is market capitalisation?", "Market capitalisation is a company's share price times its number of shares [FinLit Glossary]")


def test_passenger_vehicles_are_cars():
    assert _shown("What is the market share of Maruti Suzuki in cars?", "Maruti Suzuki sold 41.2% of India's passenger vehicles in Jul–Sep 2026 [SIAM]")


def test_a_joined_name_lets_no_off_topic_question_through():
    assert not _shown("What is sold at a fish market?", "The Nifty 50 closed at 25,123.45 on 22 Dec 2026, up 0.6% [FinLit market overview]")
    assert not _shown("What is the value of pi?", "Listed Indian companies are worth ₹4,62,00,000 Cr together on 19 Dec 2026 [FinLit]")
    assert not _shown("Which car won the Formula 1 race?", "Maruti Suzuki sold 41.2% of India's passenger vehicles in Jul–Sep 2026 [SIAM]")
