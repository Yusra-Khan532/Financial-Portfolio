"""Task #631 DC1 (UI/UX audit, 9 Dec 2026): "Reliance market cap shows three values: ₹17.83 L Cr (page header), ₹17.90 L Cr (screener), ₹18,08,624 crore
(page meta description)". On live on 10 Dec the stored summary for RELIANCE carried 17,30,541 (the quote and the header) beside 17,63,290 (the key metric
marked "Today", from the morning build), and the company page's description read the second. The price refresh now moves both, and the page's figures
are dated by the quote's own day."""
import copy
import re

from finlit import seo, worker
from tests.test_seo_company import BASE, GROUP, sections, visible


def summary(cap_quote, cap_metric=100.0, period="Today"):
    return {"quote": {"price": 1278.8, "marketCapCr": cap_quote, "asOf": "2026-12-10T15:39:35+05:30"},
            "profile": {"name": "Reliance Industries Ltd", "marketCapCr": cap_metric, "marketCapSource": "profile"},
            "keyMetrics": [{"key": "market_cap", "value": cap_metric, "unit": "Cr", "label": "Market cap", "period": period},
                           {"key": "pe", "value": 21.77, "unit": "x", "period": "As of 9 Dec 2026"}]}


def test_the_today_market_cap_follows_the_quote_with_the_profile():
    s = summary(1730541.08, 1763289.8)
    worker.one_market_cap(s)
    assert s["profile"]["marketCapCr"] == s["quote"]["marketCapCr"] == 1730541.08 and s["profile"]["marketCapSource"] == "quote"
    assert s["keyMetrics"][0]["value"] == 1730541.08      # before the fix it kept the build's 1763289.8 ("Today")
    assert s["keyMetrics"][1]["value"] == 21.77            # a dated figure is left as it is


def test_a_market_cap_of_another_period_and_a_quote_without_one_are_left_alone():
    s = summary(1730541.08, 1763289.8, period="Company profile")
    worker.one_market_cap(s)
    assert s["keyMetrics"][0]["value"] == 1763289.8
    s2 = summary(None, 1763289.8)
    before = copy.deepcopy(s2)
    worker.one_market_cap(s2)
    assert s2 == before
    worker.one_market_cap({"quote": {"marketCapCr": 5.0}})   # no profile, no key metrics: nothing to do, no error


def test_the_price_refresh_uses_it():
    src = open(worker.__file__, encoding="utf-8").read()
    body = src[src.index("async def refresh_quotes"):]
    assert "one_market_cap(summary)" in body[:body.index("await store.save_snapshot(symbol, statement, {\"summary\": summary})")]


def page(quote_day="2026-12-10T15:39:35+05:30", built_day="2026-12-09"):
    sec = sections()
    sec["summary"]["quote"]["asOf"] = quote_day
    sec["summary"]["dataQuality"]["priceAsOf"] = built_day
    return seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", seo.company_facts(sec), GROUP)


def test_the_page_dates_its_market_cap_by_the_quote_it_comes_from():
    r = page()
    desc = re.search(r'<meta name="description" content="([^"]*)"', r.head).group(1)
    assert "(10 Dec 2026)" in desc and "9 Dec 2026" not in desc         # the quote's day, not the build's
    text = visible(r.body)
    assert "Market capitalisation ₹1,23,457 crore 10 Dec 2026" in text
    assert "Example Industries' market capitalisation was ₹1,23,457 crore on 10 Dec 2026, the share price times the number of shares." in text
