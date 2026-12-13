"""Task #665 (search stage S5, part 9): a tracked investor's crawler text says what the list open to everyone holds about each name the investor files
under, not a few shared lines.

The 13 Dec 2026 audit found the tracked investor pages about 12 words short of their own text, and those whose key is not one of their filed names
(most of the investors who file under several names) said no figure at all. Now the page names each filed name on the All named holders list
(/api/superinvestors, every plan, signed in or not) as the filings write it, person or company, with the companies named, their value, the year's
changes and the largest stakes by value, plus the glossary entries of the words used. Never the Gold portfolio: no holdings list, sectors, moves or
grouped totals. All investors and companies here are made up."""
import html
import re
import time

import pytest

from finlit import seo
from finlit import superinvestors as si
from test_seo import BASE
from test_seo_values_662 import site  # noqa: F401  (the made-up site)

ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|top pick|undervalued|overvalued|multibagger|should|recommend\w*)\b", re.I)
OK = re.compile(r"not a recommendation[^.]*\.|not investment advice", re.I)
PRICES = "2026-12-11T10:29:59+00:00"
ROW_A = {"key": "example-person", "name": "Example Person", "kind": "person", "companies": 12, "valueCr": 4321.5, "valueNote": None,
         "top": [{"symbol": "EXAMPLECO", "name": "Example Company Ltd", "weightPct": 53.47}, {"symbol": "SAMPLEIND", "name": "Sample Industries Limited", "weightPct": 6.2},
                 {"symbol": "DEMO&CO", "name": "Demo & Co Ltd", "weightPct": None}],
         "changes": {"new": 1, "added": 0, "reduced": 9, "exited": 1}}
ROW_B = {"key": "example-holdings-pvt-ltd", "name": "Example Holdings Pvt Ltd", "kind": "firm", "companies": 2, "valueCr": 812.0,
         "valueNote": "1 holding without a market value today, left out of the total.", "top": [{"symbol": "MADEUP", "name": "Madeup Textiles Ltd", "weightPct": 100.0}],
         "changes": {"new": 0, "added": 0, "reduced": 0, "exited": 0}}
GOLD = {"holdings": [{"symbol": "GOLDONLYCO", "name": "Gold Only Holding Ltd", "valueCr": 10.0}], "sectors": [{"sector": "Gold Only Sector", "valueCr": 1.0}],
        "history": [{"symbol": "GOLDHISTCO", "name": "Gold History Ltd"}], "moveList": [{"symbol": "GOLDMOVECO"}]}


def text_of(html_text: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"</?(a|b|i|em|strong)\b[^>]*>", "", html_text))))


def test_each_filed_name_is_said_with_the_lists_own_figures_and_links():
    own, used = seo.superinvestor_names("Example Investor", [ROW_B, ROW_A], PRICES)
    t = text_of(own)
    assert "The list of named holders, open to everyone, marks 2 names as Example Investor's, as the filings write them:" in t
    assert t.index("“Example Person”") < t.index("“Example Holdings Pvt Ltd”")          # largest value first
    assert "“Example Person” (a person): named with 1% or more in 12 listed companies, worth ₹4,322 crore at the prices of 11 Dec 2026." in t
    assert "The year's changes under this name: 1 newly named, 9 stakes down and 1 no longer named." in t
    assert "The largest by value: Example Company (53% of the value), Sample Industries (6% of the value) and Demo & Co (no" not in t
    assert "The largest by value: Example Company (53% of the value), Sample Industries (6% of the value) and Demo & Co." in t
    assert "“Example Holdings Pvt Ltd” (a company or fund): named with 1% or more in 2 listed companies, worth ₹812 crore" in t
    assert "1 holding without a market value today, left out of the total." in t and "No changes in the year under this name." in t
    assert "The other 9 companies named under this name, with the stake in each, are in the full portfolio, part of Gold." in t
    assert "Madeup Textiles (100% of the value). The other company named under this name, with the stake in it, is in the full portfolio" in t
    for u in ("/stocks/EXAMPLECO", "/stocks/SAMPLEIND", "/stocks/DEMO&CO", "/stocks/MADEUP", "/glossary/shareholding-pattern", "/glossary/promoter"):
        assert u in used
    assert 'href="/stocks/DEMO&amp;CO"' in own
    assert "Terms on this page, explained in the FinLit glossary: Shareholding" in t


def test_one_name_no_row_and_no_stored_copy():
    one, _ = seo.superinvestor_names("Example Investor", [ROW_A], PRICES)
    assert "marks one name as Example Investor's, as the filings write it:" in text_of(one)
    none, used = seo.superinvestor_names("Example Investor", [], PRICES)
    assert "None of the names Example Investor files under is named in two or more companies" in text_of(none) and used == ()
    assert seo.superinvestor_names("Example Investor", None, PRICES) == ("", ())
    bad = {**ROW_A, "top": [{"symbol": "<script>", "name": "x"}], "valueCr": None, "changes": {"new": True, "added": 2}}
    t = text_of(seo.superinvestor_names("Example Investor", [bad], PRICES)[0])
    assert "<script>" not in t and "/stocks/<" not in t and "The largest by value" not in t
    assert "with no market value for the stakes today." in t and "2 stakes up." in t and "newly named" not in t


def test_the_page_carries_the_names_after_its_opening_and_says_no_advice():
    facts = {"companies": None, "valueCr": None, "asOf": "Sep 2026", "pricesAt": PRICES, "names": [ROW_A, ROW_B]}
    r = seo.render_superinvestor(BASE, "example-investor", "Example Investor", True, facts=facts)
    assert r.status == 200 and r.robots == "index"
    body = r.body
    assert body.index("is one of the investors FinLit") < body.index("marks 2 names as Example Investor") < body.index('aria-label="Main pages"')
    own = text_of(seo.superinvestor_names("Example Investor", [ROW_A, ROW_B], PRICES)[0])
    assert own.strip() in text_of(body) and not ADVICE.findall(OK.sub("", own))           # the page's own words carry no advice (the shared links are checked elsewhere)
    head = text_of(r.head)
    assert "Example Company" not in head and "EXAMPLECO" not in head                       # the head never names a holding
    plain = seo.render_superinvestor(BASE, "example-investor", "Example Investor", True, facts={k: v for k, v in facts.items() if k != "names"})
    assert len(text_of(body).split()) - len(text_of(plain.body).split()) >= 120


def test_each_name_has_its_place_on_the_list_by_value():
    d = {"investors": {"a-big-firm": {"key": "a-big-firm", "name": "A Big Firm", "kind": "firm", "valueCr": 9000.0},
                       "example-person": {**ROW_A, **GOLD}, "example-holdings-pvt-ltd": {**ROW_B, **GOLD},
                       "no-value-person": {"key": "no-value-person", "name": "No Value Person", "kind": "person", "valueCr": None}},
         "trackedNames": {"example-person": {"key": "example-investor"}, "example-holdings-pvt-ltd": {"key": "example-investor"},
                          "a-big-firm": {"key": "another-investor"}, "gone": {"key": "example-investor"}}}
    rows = seo.superinvestor_rows(d, "example-investor")
    assert [r["key"] for r in rows] == ["example-person", "example-holdings-pvt-ltd"]
    assert all(set(r) == set(seo.SI_FREE) | {"rank", "of", "kindRank", "kindOf"} for r in rows)          # never the Gold fields
    assert (rows[0]["rank"], rows[0]["of"], rows[0]["kindRank"], rows[0]["kindOf"]) == (2, 4, 1, 2)
    assert (rows[1]["rank"], rows[1]["kindRank"], rows[1]["kindOf"]) == (3, 2, 2)
    t = text_of(seo.superinvestor_names("Example Investor", rows, PRICES)[0])
    assert "By the value of its stakes today it is 2nd of the 4 names on the list, and 1st of the 2 people." in t
    assert "it is 3rd of the 4 names on the list, and 2nd of the 2 companies and funds." in t
    assert [seo._nth(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101, 111, 112)] == ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "101st", "111th", "112th"]
    assert seo.superinvestor_rows({"investors": {"x": {"valueCr": None, "kind": "person"}}, "trackedNames": {"x": {"key": "example-investor"}}}, "example-investor")[0]["rank"] is None


@pytest.fixture
def tracked_site(site, monkeypatch):  # noqa: F811
    inv = {"key": "example-investor", "name": "Example Investor", "filed_names": [{"key": "example-person"}, {"key": "example-holdings-pvt-ltd"}]}
    monkeypatch.setattr(seo, "tracked_investor", lambda k: inv if k == "example-investor" else None)
    data = {"investors": {"example-person": {**ROW_A, **GOLD}, "example-holdings-pvt-ltd": {**ROW_B, **GOLD}, "someone-else": {**ROW_A, "key": "someone-else", "name": "Someone Else"}},
            "trackedNames": {"example-person": {"key": "example-investor", "name": "Example Investor"},
                             "example-holdings-pvt-ltd": {"key": "example-investor", "name": "Example Investor"},
                             "not-on-the-list": {"key": "example-investor", "name": "Example Investor"}},
            "asOf": "Sep 2026", "pricesAt": PRICES}
    monkeypatch.setattr(si, "_mem", (time.time(), data))
    return site


async def test_the_live_route_says_only_the_free_fields_of_the_investors_own_names(tracked_site):
    r = await tracked_site.get("/superinvestors/example-investor", headers={"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"})
    assert r.status_code == 200
    t = text_of(r.text)
    assert "marks 2 names as Example Investor's" in t and "“Example Person” (a person)" in t and "“Example Holdings Pvt Ltd” (a company or fund)" in t
    assert "Someone Else" not in t                                                         # another investor's name is not this page's
    for gold in ("GOLDONLYCO", "Gold Only", "GOLDHISTCO", "Gold History", "GOLDMOVECO"):
        assert gold not in r.text
    assert 'href="/stocks/EXAMPLECO"' in r.text


async def test_without_a_stored_copy_the_page_still_answers_without_the_names(tracked_site, monkeypatch):
    monkeypatch.setattr(si, "_mem", (0.0, None))
    async def nothing(app):
        return None
    monkeypatch.setattr(si, "_cached", nothing)
    r = await tracked_site.get("/superinvestors/example-investor")
    assert r.status_code == 200 and "Example Investor" in r.text and "marks" not in text_of(r.text) and "None of the names" not in r.text
