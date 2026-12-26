"""Task #919, second part (26 Dec 2026): ETF, IPO and tracked investors' pages name a share picture of their own too. Only what the page itself says, each figure
with its date; never a price, a return, a NAV, the grey market premium, the times subscribed, a holding or its value. Every fund, issue and person is made up."""
import re
from datetime import date

import pytest

from finlit import seo, share_pictures as sp
from test_seo import BASE
from test_seo_etf_665 import A, GOLD, NEW
from test_seo_ipo_665 import LISTED, UPCOMING
from test_seo_values_662 import site  # noqa: F401  (the made-up site: two ETFs, the IPO record of 1913)
from test_share_pictures_919 import GENERAL, named, pixels

WHO = {"companies": 7, "valueCr": 4321.5, "asOf": "Sep 2026", "pricesAt": "2026-12-11T10:00:00+05:30"}
investor = lambda facts=WHO, name="Example Investor": seo.render_superinvestor(BASE, "example-investor", name, True, facts=facts)   # noqa: E731
PAGES = {"etf": lambda: seo.render_etf(BASE, A), "ipo": lambda: seo.render_ipo(BASE, 2386, LISTED), "investor": investor}
NEVER = re.compile(r"\b(price|band|nav|return|gain|premium|gmp|subscribed|times|worth|value|rank|score|rating|buy|sell|apply|recommend\w*)\b|above|below", re.I)


def said(card: sp.Card) -> str:
    return " | ".join([card.kicker, card.title, card.line, *(x for f in card.facts for x in f)])


@pytest.mark.parametrize("kind", sorted(PAGES))
def test_the_page_names_its_own_picture_and_it_can_be_drawn(kind):
    r = PAGES[kind]()
    assert re.fullmatch(re.escape(f"{BASE}/share/{r.card.path}.png?v=") + "[0-9a-f]{10}", named(r.head))
    assert f'<link rel="canonical" href="{BASE}/{r.card.path}">' in r.head
    png = sp.draw(r.card)
    pixels(png)
    assert len(png) < 60_000


def test_what_each_picture_says():
    assert seo.render_etf(BASE, A).card == sp.Card("etfs/EXAMPLEBEES", "Exchange-traded fund · Nifty 50", "Example Nifty 50 ETF",
                                                    "Example Fund House · NSE: EXAMPLEBEES · ISIN INF000X01012", (("Expense ratio", "0.04% a year", "as of 5 Nov 2026"),))
    assert seo.render_ipo(BASE, 2386, LISTED).card == sp.Card("ipo/2386", "SME IPO", "Example Tapes IPO", "Other Industrial Products · NSE SME", (
        ("Bidding", "4 to 8 Dec 2026", "closed"), ("Issue size", "₹16.54 crore", "offer of Dec 2026"), ("Listed", "11 Dec 2026", "on NSE SME")))
    assert seo.render_ipo(BASE, 1913, UPCOMING).card.facts == (("Bidding", "17 to 21 Dec 2026", "dates as announced"), ("Issue size", "₹307 crore", "offer of Dec 2026"))
    assert investor().card == sp.Card("superinvestors/example-investor", "Superinvestor portfolio", "Example Investor",
                                      "From listed companies' quarterly shareholding filings", (("Named with 1% or more in", "7 listed companies", "filings to Sep 2026"),))


def test_every_figure_is_on_the_page():
    for make in PAGES.values():
        r = make()
        text = re.sub(r"<[^>]+>", " ", r.head + r.body)
        for _, value, period in r.card.facts:
            for bit in re.findall(r"₹[\d,.]+ crore|[\d.]+%|\d+ listed companies|\d+ [A-Z][a-z]{2} \d{4}", value) + re.findall(r"(?:\d+ )?[A-Z][a-z]{2} \d{4}", period):
                assert bit in text, bit
            assert re.search(r"\d{4}", value + period)      # each has its date


def test_no_price_return_demand_or_advice_is_on_a_picture():
    rows = [seo.render_etf(BASE, x) for x in (A, GOLD, NEW)] + [investor()]
    rows += [seo.render_ipo(BASE, 1, {**x, "status": s}) for x in (LISTED, UPCOMING) for s in ("upcoming", "open", "closed", "not_listed", "listed", "withdrawn")]
    for r in rows:
        assert not NEVER.search(said(r.card)), said(r.card)
        for stale in ("295.96", "296.10", "112.5", "10.42", "819", "774", "114", "119.7", "2.61", "4,322", "4,321"):
            assert stale not in said(r.card)


def test_what_is_missing_is_left_out():
    assert seo.render_etf(BASE, GOLD).card.facts == ()                                         # no expense ratio published
    assert seo.render_etf(BASE, {**A, "ter_date": None}).card.facts == ()                      # and none without its date
    assert investor({}).card.facts == () and investor({**WHO, "asOf": None}).card.facts == ()
    assert investor({**WHO, "valueCr": None}).card.facts == ()                                  # the page does not say the count then, nor does the picture
    assert investor({**WHO, "companies": 1}).card.facts[0][1] == "1 listed company"
    bare = seo.render_ipo(BASE, 9, {"name": "Example Ltd", "board": "mainboard"}).card
    assert (bare.kicker, bare.title, bare.line, bare.facts) == ("Mainboard IPO", "Example Ltd IPO", "", ())
    gone = seo.render_ipo(BASE, 9, {**LISTED, "status": "withdrawn"}).card
    assert gone.kicker == "SME IPO · withdrawn" and gone.facts == ()
    assert len(seo.render_ipo(BASE, 9, {**LISTED, "status": "not_listed"}).card.facts) == 2     # a listing that never came is not shown
    other = seo.render_superinvestor(BASE, "example-holder-ltd", "Example Holder Ltd", False, by_name=True)
    assert other.card is None and other.robots == "noindex" and "/share/" not in other.head      # a filed name nobody tracks stays out of search


@pytest.mark.parametrize("a, b, words", [((2026, 11, 3), (2026, 11, 5), "3 to 5 Nov 2026"), ((2019, 9, 30), (2019, 10, 3), "30 Sep to 3 Oct 2019"),
                                         ((2026, 12, 30), (2027, 1, 1), "30 Dec 2026 to 1 Jan 2027"), ((2026, 11, 3), (2026, 11, 3), "3 Nov 2026")])
def test_a_span_of_days(a, b, words):
    assert sp._span(date(*a), date(*b)) == words


def test_every_tracked_investor_can_be_drawn():
    for key in seo.tracked_keys():
        assert sp.address(seo.render_superinvestor(BASE, key, seo.tracked_investor(key)["name"], True).card), key


def test_the_address_stays_while_only_prices_move():
    for make, row, moved in ((lambda x: seo.render_etf(BASE, x), A, {"price": 301.0, "nav": 301.1, "ret_1y": 9.0, "avg_turnover": 1e9}),
                             (lambda x: seo.render_ipo(BASE, 2386, x), LISTED, {"lastClose": 200.0, "sinceIpoPct": 75.4, "gmp": 99.0}),
                             (investor, WHO, {"valueCr": 9999.0, "pricesAt": "2026-12-24T10:00:00+05:30"})):
        assert named(make(row).head) == named(make({**row, **moved}).head)
    assert named(seo.render_etf(BASE, {**A, "ter": 0.05}).head) != named(seo.render_etf(BASE, A).head)


async def test_the_addresses_answer_with_the_pictures(site):  # noqa: F811
    seo._cache.clear()
    for path in ("/etfs/EXAMPLEBEES", "/ipo/1913", f"/superinvestors/{seo.tracked_keys()[0]}"):
        url = named((await site.get(path)).text)
        r = await site.get(url.replace(BASE, ""))
        assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content != GENERAL, path
        assert r.headers["cache-control"] == "public, max-age=604800"
        pixels(r.content)
    for path in ("etfs/NOSUCHETF", "ipo/999999", "superinvestors/name/example-holder-ltd", "superinvestors/nobody", "ipo", "etfs"):
        assert (await site.get(f"/share/{path}.png")).status_code == 404, path
    seo._cache.clear()
