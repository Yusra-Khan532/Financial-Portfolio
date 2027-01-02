"""Search titles say the whole name (26 Dec 2026). A fund's was cut at 46 characters: some ended in "(erstwhile" or "Fund of", and 53 funds of the sitemap
shared 23 titles, because the cut took away the part that tells them apart. A long glossary term was cut inside a word ("blocked a")."""
import re
from collections import Counter
from datetime import date

import pytest

from finlit import seo, web
from test_integration import store  # noqa: F401  (fixture)
from test_seo import BASE


def row(name, **more):
    return {"name": name, "amc": "A", "category": "Equity Scheme - Large Cap Fund", "plan": "Direct", "option_class": "Growth", "nav": 1.0, "nav_date": date(2026, 12, 24), "active": True, **more}


def title(name, code=1, **more):
    return seo.fund_title(code, row(name, **more))


@pytest.mark.parametrize("name, short", [
    ("ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)", "ICICI Prudential Large Cap Fund"),
    ("Sundaram Arbitrage Fund(Formerly Known as Prinicpal Arbitrage Fund)", "Sundaram Arbitrage Fund"),
    ("Sundaram Large Cap Fund ( Formerly Know as Sundaram Blue Chip Fund)", "Sundaram Large Cap Fund"),
    ("Union ELSS Tax Saver Fund (Formerly Union Tax Saver (ELSS) Fund", "Union ELSS Tax Saver Fund"),          # AMFI never closes the first bracket
    ("Nippon India Credit Risk Fund (Existing Number of Segregated Portfolios - 1)", "Nippon India Credit Risk Fund"),
    ("ICICI Prudential Liquid Fund -", "ICICI Prudential Liquid Fund"),
    ("SBI Fixed Maturity Plan (FMP) - Series 34 (3682 Days)", "SBI Fixed Maturity Plan (FMP) - Series 34 (3682 Days)"),   # part of the name
    ("HSBC Asia Pacific (Ex Japan) Dividend Yield Fund", "HSBC Asia Pacific (Ex Japan) Dividend Yield Fund"),
    ("(Formerly X)", "(Formerly X)"),                                                                                    # never an empty name
])
def test_the_former_name_leaves_the_title_only(name, short):
    assert seo.fund_short_name(name) == short
    assert title(name).startswith(short + " Direct")            # task #922: the plan follows the name


def test_the_page_and_its_description_keep_the_former_name():
    name = "ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)"
    r = seo.render_fund(BASE, 120586, row(name))
    assert r.title == "ICICI Prudential Large Cap Fund Direct Growth NAV | FinLit"
    whole = "ICICI Prudential Large Cap Fund Direct Growth (erstwhile Bluechip Fund)"
    assert f"<h1>{whole}</h1>" in r.body and f'<meta name="description" content="{whole}' in r.head and name in r.body


def test_a_title_is_never_cut_and_funds_that_differ_at_the_end_keep_their_own():
    names = [f"Aditya Birla Sun Life Crisil-IBX Financial Services {x} Debt Index Fund" for x in ("3 to 6 months", "9-12 Months")] + \
            [f"ICICI Prudential Life Cycle Fund {y}" for y in (2031, 2036, 2041)] + \
            [f"ICICI Prudential Dynamic Asset Allocation {x} FOF" for x in ("Active", "Passive")] + ["Mirae Asset Nifty200 Alpha 30 ETF Fund of Fund"]
    titles = [title(n) for n in names]
    assert len(set(titles)) == len(names)
    for n, t in zip(names, titles):
        assert t.startswith(n) or t.startswith(n.replace("Fund of Fund", "FoF").replace("FOF", "FoF")), t
    assert title("ICICI Prudential Life Cycle Fund 2031") == "ICICI Prudential Life Cycle Fund 2031 Direct Growth NAV | FinLit"
    assert len(title("Baroda BNP Paribas Income Plus Arbitrage Active Fund of Funds")) <= 70


def test_two_schemes_of_one_name_are_told_apart_by_their_code():
    assert title("Kotak Gilt Fund", 119757, twins=1) == "Kotak Gilt Fund Direct Growth (119757) NAV | FinLit"
    assert title("Kotak Gilt Fund", 119757, twins=0) == title("Kotak Gilt Fund", 119757) == "Kotak Gilt Fund Direct Growth NAV and Returns | FinLit"


async def test_the_stored_row_counts_the_live_schemes_of_the_same_name_plan_and_option(store):  # noqa: F811
    async with store.pool.acquire() as c:
        for code, plan, option, active in ((900101, "Direct", "Growth", True), (900102, "Direct", "Growth", True), (900103, "Direct", "Growth", False), (900104, "Regular", "Growth", True),
                                           (900105, "Direct", "IDCW", True)):
            await c.execute("INSERT INTO mf_schemes (code, name, amc, scheme_type, category, plan, option_class, family, nav, nav_date, active) "
                            "VALUES ($1, 'Example Gilt Fund', 'Example', 'Open Ended', 'Debt - Gilt', $2, $3, 'example|gilt', 10, $4, $5)", code, plan, option, date(2026, 12, 24), active)
    assert [(await web.fund_row(store.pool, code))["twins"] for code in (900101, 900104, 900105)] == [1, 0, 0]


def test_no_glossary_title_is_cut_or_shared():
    titles = {k: seo.term_title(t["term"]) for k, t in seo.TERMS.items()}
    assert [t for t, n in Counter(titles.values()).items() if n > 1] == []
    for k, t in titles.items():
        said = re.split(r": Meaning", t)[0]
        term = seo.TERMS[k]["term"]
        assert len(t) <= 70 and (said == term or (term.startswith(said + " (") and term.endswith(")"))), t
    assert seo.render_term(BASE, next(k for k, t in seo.TERMS.items() if t["term"].startswith("ASBA ("))).title == "ASBA (application supported by blocked amount): Meaning | FinLit"
