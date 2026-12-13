"""Task #665 (search stage S5, part 7): an ETF page's crawler text says what FinLit stores about the ETF, not two lines and the site's shared links.

The 13 Dec 2026 audit found 6 ETF pages under 120 words of their own: the page said the name, the last price and up to three returns. Now it also says
the symbol and ISIN, AMFI's scheme name, the asset class, the move from the close before, price changes over 1 month to 5 years (dividends not
included, as the page says), the 52-week range, volatility, the largest falls with their dates, AMFI's NAV and the premium or discount (held back past
the team's limit, as on the page), the expense ratio or why there is none, the average value traded, where the price history starts, and the glossary
entries of the words used. A negative figure carries the minus sign. Never a rank, a score or a verdict. All data here is made up."""
import asyncio
import html
import json
import re
from collections import Counter
from datetime import date

from finlit import etf, seo
from test_seo import BASE
from test_seo_values_662 import site  # noqa: F401  (the made-up site: etf._load answers two ETFs)

D = date
ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|top pick|undervalued|overvalued|multibagger|cheap|expensive|should|recommend\w*)\b", re.I)
OK = re.compile(r"not a recommendation[^.]*\.|not investment advice", re.I)
A = {"symbol": "EXAMPLEBEES", "isin": "INF000X01012", "display_name": "Example Nifty 50 ETF", "scheme_name": "Example Nifty Fifty Exchange Traded Fund - Growth",
     "fund_house": "Example Fund House", "category": "nifty50", "asset_class": "equity", "price": 295.96, "prev_close": 294.1, "price_date": D(2026, 12, 11),
     "ret_1m": -0.84, "ret_6m": 3.2, "ret_1y": 1.03, "ret_3y": 27.7, "ret_5y": 56.5, "cagr_3y": 8.49, "cagr_5y": 9.37, "vol_1y": 11.8, "mdd_1y": -9.4, "mdd_3y": -15.2,
     "mdd_5y": -17.9, "high52": 301.2, "low52": 262.4, "range_from": D(2025, 12, 11), "first_date": D(2016, 12, 12), "points": 2480, "avg_turnover": 4.62e9,
     "nav": 296.1021, "nav_date": D(2026, 12, 11), "nav_premium": -0.05, "extra": json.dumps({"mdd_1y": {"peak": "2026-06-30", "trough": "2026-09-26"}}),
     "reasons": "{}", "active": True, "category_label": "Nifty 50", "ter": 0.04, "ter_date": "2026-11-05"}
GOLD = {**A, "symbol": "EXAMPLEGOLD", "isin": "INF000X01020", "display_name": "Example Gold ETF", "scheme_name": "Example Gold ETF", "category": "gold", "asset_class": "gold",
        "category_label": "Gold", "price": 112.5, "prev_close": 112.5, "ret_1y": 41.2, "cagr_3y": 22.0, "cagr_5y": None, "ret_5y": None, "mdd_5y": None, "nav": 112.0331,
        "nav_premium": 0.42, "ter": None, "ter_why": "Not published yet. Not found in AMFI's list of schemes.", "avg_turnover": 4.6e6, "extra": "{}"}
# an ETF priced for a few months only: no yearly figures, a premium beyond the team's limit (held back)
NEW = {"symbol": "EXAMPLENEW", "isin": "INF000X01038", "display_name": "Example Defence ETF", "fund_house": "Example Fund House", "category": "defence",
       "asset_class": "equity", "category_label": "Defence", "price": 10.42, "prev_close": 10.61, "price_date": D(2026, 12, 11), "ret_1m": 2.1, "first_date": D(2026, 8, 3),
       "high52": 11.2, "low52": 9.8, "range_from": D(2026, 8, 3), "avg_turnover": 2.4e7, "nav": 9.01, "nav_date": D(2026, 12, 11), "nav_premium": 15.6, "reasons": "{}",
       "extra": "{}", "active": True, "ter": 0.25, "ter_date": "2026-11-05"}


def _own(r: dict) -> str:
    body = seo.render_etf(BASE, r).body
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body.split('<nav aria-label="Main pages">')[0]))).strip()


def test_the_page_says_every_stored_figure_with_its_date():
    t = _own(A)
    for want in ("It trades on the NSE under the symbol EXAMPLEBEES; its ISIN is INF000X01012.", "AMFI's name for the scheme is Example Nifty Fifty Exchange Traded Fund.",
                 "Asset class: equity.", "The NSE close of 11 Dec 2026 was up 0.63% from the close before it, ₹294.10.",
                 "Price change to 11 Dec 2026, dividends not included: 1 month −0.84%; 6 months 3.20%; 1 year 1.03%; 3 years a year 8.49%; 5 years a year 9.37%.",
                 "52-week range of the closing price: ₹262.40 to ₹301.20, from 11 Dec 2025. The last close is 1.74% below the 52-week high.",
                 "Volatility over 1 year, the yearly spread of daily price changes: 11.80%.",
                 "Largest fall from a closing high to a later low over the last year: −9.40%, from 30 Jun 2026 to 26 Sep 2026.",
                 "Largest fall from a closing high to a later low over the last 5 years: −17.90%.",
                 "AMFI's NAV was ₹296.1021 on 11 Dec 2026. The NSE close of the same day was 0.05% below it (a discount).",
                 "Expense ratio 0.04% a year as of 5 Nov 2026.", "Average value traded a day over the last 20 sessions: ₹462 crore.",
                 "FinLit's price history for it starts on 12 Dec 2016; that is not the launch date", seo.FUND_NOTE):
        assert want in t, want
    assert not ADVICE.search(OK.sub(" ", t)), ADVICE.search(OK.sub(" ", t))
    assert not re.search(r"(?<![\w-])-\d", t), "a negative figure carries the minus sign"


def test_a_gold_etf_without_an_expense_ratio_says_why():
    t = _own(GOLD)
    assert "Expense ratio: not published yet. Not found in AMFI's list of schemes." in t and "Asset class: gold." in t
    assert "was unchanged from the close before it" in t and "0.42% above it (a premium)" in t and "₹46.0 lakh" in t
    body = seo.render_etf(BASE, GOLD).body
    assert 'href="/glossary/gold-etf-and-silver-etf"' in body and 'href="/glossary/index-tracking"' not in body


def test_a_premium_beyond_the_limit_is_held_back_as_on_the_page():
    t = _own(NEW)
    assert "15.6" not in t and "AMFI's NAV was ₹9.0100 on 11 Dec 2026." in t
    assert ("The exchange price and the NAV are more than " + "%g" % etf.PREMIUM_GATE["limit"] + "% apart") in t
    assert "down 1.79% from the close before it" in t and 'href="/glossary/sector-and-thematic-etf"' in seo.render_etf(BASE, NEW).body


def test_a_held_back_or_flat_price_change_is_left_out_with_the_page_reason():
    held = {**A, "ret_hold": {"date": "2026-12-11", "keys": ["ret_3y", "cagr_3y"]}}
    t = _own(held)
    assert "3 years a year 8.49%" not in t and "The 3 year price change is not shown" in t
    flat = _own({**A, "ret_1m": 0.001})
    assert "1 month" not in flat.split("dividends not included:")[1].split(".")[0] and etf.FLAT_WHY in flat


def test_glossary_terms_are_links_the_shared_blocks_do_not_repeat():
    body = seo.render_etf(BASE, A).body
    for slug in ("etf-exchange-traded-fund", "index-tracking", "isin", "net-asset-value-nav", "premium-and-discount-to-nav", "volatility", "drawdown", "expense-ratio"):
        assert f'href="/glossary/{slug}"' in body, slug
    assert 'href="/glossary/net-asset-value-nav"' not in body.split('<nav aria-label="Main pages">')[1]


def test_each_kind_of_etf_page_has_at_least_120_words_of_its_own():
    rows = [A, GOLD, NEW, {**A, "symbol": "EXAMPLEJR", "display_name": "Example Nifty Next 50 ETF", "price": 71.2, "ret_1y": -4.1, "mdd_3y": -21.4},
            {**GOLD, "symbol": "EXAMPLESILV", "display_name": "Example Silver ETF", "category": "silver", "asset_class": "silver", "price": 98.4, "ret_1y": 33.0},
            {**NEW, "symbol": "EXAMPLEPSU", "display_name": "Example PSU Bank ETF", "category": "psu_bank", "price": 72.8, "nav_premium": 0.3}]
    sentences = {r["symbol"]: set(x for x in re.split(r"(?<=[.!?:])\s+", _own(r)) if x) for r in rows}
    common = Counter(x for s in sentences.values() for x in s)
    for sym, s in sentences.items():
        own = sum(len(x.split()) for x in s if common[x] <= max(2, len(rows) // 3))
        assert own >= 120, (sym, own)


async def test_the_page_reads_the_expense_ratio_the_list_shows(site, monkeypatch):
    """The route asks etf._ters for every listed ETF at once (the bulk read the list keeps half an hour), never for one ETF, which would leave the list's
    copy with one ETF in it; an ETF with none says why."""
    asked = []

    async def ters(app, rows):
        asked.append(sorted(r["symbol"] for r in rows))
        return {"INF000X01012": {"value": 0.04, "asOf": "2026-11-05", "source": "AMFI"}, "INF000X01020": {"unavailable": "Not published yet. Not in AMFI's TER file."}}
    monkeypatch.setattr(etf, "_ters", ters)
    a = await site.get("/etfs/EXAMPLEBEES")
    b = await site.get("/etfs/EXAMPLEGOLD")
    assert a.status_code == 200 and "Expense ratio 0.04% a year as of 5 Nov 2026." in a.text
    assert "Expense ratio: not published yet. Not in AMFI&#x27;s TER file." in b.text or "Expense ratio: not published yet. Not in AMFI's TER file." in b.text
    assert asked == [["EXAMPLEBEES", "EXAMPLEGOLD"]] * 2
