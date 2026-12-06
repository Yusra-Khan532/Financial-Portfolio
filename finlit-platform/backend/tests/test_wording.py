# Global Desk Part 0 (docs/WORLD.md): the one describe-never-advise check (finlit/wording.py). Its two halves: FinLit's own words (problems) and
# third-party headlines that are tips or brokerage calls (tip_reason). The corpus mixes real headline shapes from the founder's TradingView News Flow
# screenshots of 6 Dec 2026, the reference site's tip-story list, and central-bank / company language that must NOT be flagged.
import pytest

from finlit import wording

# --- FinLit's own voice -------------------------------------------------------------------------------------------------------------------------
ADVICE_OWN = [
    "Investors should buy IT exporters before the Fed meeting.",
    "You should consider adding pharma names on dips.",
    "This is a buying opportunity for metal stocks.",
    "Keep a stop-loss at 21,800.",
    "The brokerage has a target of Rs 2100 on the stock.",
    "Our target price for Infosys is higher.",
    "Oil marketing companies are likely to rally after the crude fall.",
    "Shipping stocks are set to crash if the Red Sea closes.",
    "Five stocks to buy as the rupee weakens.",
    "Three stocks to watch this week.",
    "Top 5 stocks for the Fed cut.",
    "The best funds for 2027.",
    "This could be a multibagger.",
    "Our top picks for the budget.",
    "Accumulate HDFC Bank.",
    "Avoid the stock until results.",
    "It is a strong buy.",
    "Upgraded to buy by two brokers.",
    "Now is the time to buy.",
    "The sector looks bullish after the deal.",
]

DESCRIBES_OWN = [
    "RBI kept its inflation target of 4% with a band of 2% to 6%.",
    "The Fed held rates at 4.25% to 4.5% and the ECB cut its deposit rate.",
    "The government met its fiscal deficit target of 4.4% of GDP.",
    "OPEC+ agreed to reduce output by 1 million barrels a day.",
    "The talks aim to avoid a recession in Germany.",
    "A global sell-off took the Nikkei down 3.1%.",
    "Infosys announced a share buyback of Rs 18,000 crore.",
    "It was the rupee's best week since March.",
    "Its best quarter since 2019 came on export orders.",
    "The S&P 500 is the best-known US index.",
    "Foreign investors were net sellers of Rs 2,140 crore on Friday.",
    "Brent rose 2.4% to $78.10 after the Strait of Hormuz transits fell.",
    "Japan's central bank lowered its growth target to 1.0%.",
    "The company cut its workforce and reduced costs by 8%.",
    "Exporters of IT services earn in dollars, so a weaker rupee raises their rupee revenue.",
    "US tariffs on steel affect Indian exporters through lower volumes.",
    "Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.",
]


@pytest.mark.parametrize("text", ADVICE_OWN)
def test_own_advice_is_flagged(text):
    assert wording.reads_like_advice(text), text
    assert wording.problems(text)


@pytest.mark.parametrize("text", DESCRIBES_OWN)
def test_own_description_passes(text):
    assert wording.problems(text) == [], (text, wording.problems(text))


def test_problems_names_each_phrase_once_in_order():
    got = wording.problems("Stocks to buy now: our top picks, and top picks again, with a stop-loss.")
    assert got[0].startswith("stocks to buy") or got[0] == "buy now"
    assert len(got) == len(set(got))
    assert "top picks" in got and "stop-loss" in got


def test_allowed_phrase_does_not_hide_advice_elsewhere():
    text = "RBI kept its inflation target of 4%; investors should buy banks."
    assert wording.reads_like_advice(text)


def test_built_from_the_two_site_lists():
    # the brief's single-word list and FinLit AI's final check both still apply through this module
    assert wording.reads_like_advice("Accumulate the stock")                    # company_brief.core.ADVICE
    assert wording.reads_like_advice("Analysts' consensus target is higher")   # ask.service.ADVICE
    assert wording.reads_like_advice("You could add more shares on dips")       # ask.service.ADVICE (position advice)


# --- Third-party headlines ----------------------------------------------------------------------------------------------------------------------
TIPS = [
    "Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal",
    "Accumulate Syrma SGS Technology; target of Rs 1788",
    "Sell Zomato; target Rs 180: Brokerage",
    "Stocks to buy today: 3 picks from analysts",
    "Shares to buy for the next week",
    "5 stocks to watch on Monday",
    "This multibagger turned Rs 1 lakh into Rs 1 crore",
    "Buy or sell: Sumeet Bagadia recommends three stocks",
    "Stock picks for Diwali 2026",
    "Top picks for the budget",
    "Should you buy LIC shares after results?",
    "Trading ideas for Tuesday",
    "Buy, sell or hold? What analysts say on Tata Motors",
    "Intraday picks: two stocks for today",
    "Jefferies upgrades HDFC Bank to buy",
    "Morgan Stanley maintains overweight on Reliance",
    "Price target raised on TCS",
    "Stop loss and targets for Nifty today",
    "Nifty prediction for tomorrow",
    "Top 10 stocks for 2027",
    "Best stocks under Rs 100",
]

NEWS = [
    "BASF and Aether sign a supply agreement for crop-protection chemicals",
    "Fed holds rates steady, signals two cuts next year",
    "RBI keeps repo rate at 5.5%, retains inflation target",
    "Nifty hits intraday high as banks gain",
    "Brent crude jumps 3% after Houthi attack in Red Sea",
    "US imposes 25% tariff on Indian steel imports",
    "Global sell-off deepens as Treasury yields climb",
    "Infosys board approves share buyback",
    "OPEC+ agrees to reduce output from January",
    "Rupee posts best week since March on FPI inflows",
    "SEBI issues circular on research analyst rules",
    "Accenture results beat estimates; shares rise 4%",
    "Buyback tax changes: what the new rules say",
]


@pytest.mark.parametrize("headline", TIPS)
def test_tip_headlines_are_caught(headline):
    assert wording.is_tip(headline), headline
    assert wording.tip_reason(headline)


@pytest.mark.parametrize("headline", NEWS)
def test_news_headlines_pass(headline):
    assert wording.tip_reason(headline) is None, (headline, wording.tip_reason(headline))


def test_tip_reason_is_the_phrase():
    assert wording.tip_reason("Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal") == "buy syrma sgs technology"
    assert wording.tip_reason("Five stocks to watch on Monday") == "stocks to watch"


def test_empty_and_none():
    assert wording.problems("") == [] and wording.problems(None) == []   # type: ignore[arg-type]
    assert wording.tip_reason("") is None and wording.tip_reason(None) is None   # type: ignore[arg-type]


def test_the_desk_own_notes_pass():
    from finlit.world import api as wapi
    for text in (wapi.DISCLAIMER, wapi.AI_NOTE):
        assert wording.problems(text) == [], (text, wording.problems(text))


def test_a_recommendation_in_finlits_voice_is_still_flagged():
    assert wording.reads_like_advice("We recommend this fund.")
