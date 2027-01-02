"""Task #922: a fund page says which plan it is. All four pages of a fund (Direct and Regular, Growth and IDCW) had one title and one heading: 5,659 of the 8,024
open fund pages shared their title with another plan. What AMFI does not state is left out, and only the scheme code tells such schemes apart."""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit import fundnames as fn, seo
from finlit.display_name import ABBREV, display_name
from test_seo import BASE

ROOT = Path(__file__).resolve().parents[2]
DAY = date(2026, 12, 24)


def row(name="HSBC Midcap Fund", plan="Regular", option="Growth", label=None, **more):
    return {"name": name, "amc": "HSBC Mutual Fund", "category": "Equity Schemes - Mid Cap Fund", "plan": plan, "option_class": option,
            "option_label": label if label is not None else option, "nav": 475.3823, "nav_date": DAY, "active": True, **more}


def test_the_four_plans_of_a_fund_have_a_title_heading_and_description_each():
    pages = [seo.render_fund(BASE, i, row(plan=p, option=o)) for i, (p, o) in enumerate([("Direct", "Growth"), ("Direct", "IDCW"), ("Regular", "Growth"), ("Regular", "IDCW")], 1)]
    assert [p.title for p in pages] == [f"HSBC Midcap Fund {w} NAV and Returns | FinLit" for w in ("Direct Growth", "Direct IDCW", "Regular Growth", "Regular IDCW")]
    assert "<h1>HSBC Midcap Fund Regular Growth</h1>" in pages[2].body
    assert ('content="HSBC Midcap Fund Regular Growth: NAV Rs 475.3823 on 24 Dec 2026. Mid Cap Fund from HSBC Mutual Fund. Returns, risk and costs from public data. '
            'Information only."') in pages[2].head


@pytest.mark.parametrize("option, label, words", [
    ("Growth", "GROWTH OPTION", "Growth"), ("Growth", "Cumulative", "Growth"), ("Growth", "Super Institutional Growth", "Super Institutional Growth"),
    ("IDCW", "Income Distribution cum capital withdrawal", "IDCW"), ("IDCW", "Monthly Payout of Income Distribution cum capital withdrawal option", "Monthly IDCW Payout"),
    ("IDCW", "Quaterly IDCW", "Quarterly IDCW"), ("IDCW", "HALF YEARLY - IDCW Option", "Half-Yearly IDCW"), ("IDCW", "Bi-Monthly IDCW", "Bi-Monthly IDCW"),
    ("IDCW", "IDCW-Re-investment", "IDCW Reinvestment"), ("IDCW", "IDCW (Payout/Reinvestment)", "IDCW"), ("IDCW", "Dividend", "IDCW"),
    ("IDCW", "Discontinued Quarterly IDCW", "Discontinued Quarterly IDCW"), ("Other", "Bonus Option - Principal Units", "Bonus"),
    ("Other", "Unclaimed Redemption Less than 3 years", "Unclaimed Amounts"), ("Other", "Not stated", ""), ("Other", "", ""), (None, None, ""),
])
def test_the_option_is_said_in_the_same_few_words(option, label, words):
    assert fn.option_words(option, label) == words


def test_what_amfi_does_not_state_is_left_out():
    r = seo.render_fund(BASE, 151130, row(plan="Unspecified", option="Other", label="Not stated", twins=1))
    assert r.title == "HSBC Midcap Fund (151130) NAV and Returns | FinLit" and "<h1>HSBC Midcap Fund (151130)</h1>" in r.body
    top = r.body.split("</h1>")[1].split("<h2>")[0]
    assert "Direct" not in top and "Regular" not in top and "Growth" not in top and "Not stated" not in r.body


def test_a_plan_the_name_already_says_is_not_said_twice():
    assert fn.title(1, row("Example Fund - Direct Plan - Growth", "Direct")) == "Example Fund - Direct Plan - Growth NAV and Returns | FinLit"
    assert fn.plan_words(row("Example Growth Opportunities Fund")) == fn.plan_words(row("Example Regular Savings Fund")) == "Regular Growth"      # part of the fund's name


def test_the_option_words_give_way_before_the_name_does():
    name = "Mirae Asset Nifty MidSmallcap400 Momentum Quality 100 ETF Fund of Fund"
    short = name.replace("Fund of Fund", "FoF")
    assert fn.title(1, row(name, "Direct")) == f"{short} Direct | FinLit"
    assert fn.title(1, row(name, "Direct", "IDCW")) == f"{short} Direct IDCW | FinLit", "the payout option stays: it tells the pages apart"
    for n in (name, "Aditya Birla Sun Life Quant Fund", "ICICI Prudential Nifty200 Quality 30 Index Fund"):
        assert fn.title(1, row(n)).startswith(n.replace("Fund of Fund", "FoF") + " Regular")


def test_a_former_name_stays_in_the_heading_after_the_plan():
    r = row("ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)", "Direct")
    assert fn.heading(1, r) == "ICICI Prudential Large Cap Fund Direct Growth (erstwhile Bluechip Fund)"
    assert fn.title(1, r) == "ICICI Prudential Large Cap Fund Direct Growth NAV | FinLit"


def test_the_description_says_the_nav_whole_and_the_category_once():
    name = "Mirae Asset Nifty MidSmallcap400 Momentum Quality 100 ETF Fund of Fund"
    d = fn.described(152645, row(name, "Direct", category="Fund of Funds Scheme (Domestic) - Fund of Funds Scheme (Domestic)"), "NAV Rs 10.5470 on 24 Dec 2026.")
    assert d.startswith(f"{name} Direct Growth: NAV Rs 10.5470 on 24 Dec 2026.") and d.count("Fund of Funds Scheme") <= 1 and len(d) <= 160 and d.endswith(".")
    long = fn.described(1, row("X" * 80 + " Fund (erstwhile " + "Y" * 60 + " Fund)"), "NAV Rs 10.5470 on 24 Dec 2026.")
    assert "NAV Rs 10.5470 on 24 Dec 2026." in long and "erstwhile" not in long


def test_every_other_plan_is_linked_under_the_heading():
    kin = [{"code": 200 + i, "name": "HSBC Midcap Fund", "plan": "Direct", "option_class": "IDCW", "option_label": label, "nav": 10.0, "nav_date": DAY}
           for i, label in enumerate(["Daily IDCW", "Weekly IDCW", "Monthly IDCW", "Quarterly IDCW", "Annual IDCW", "IDCW", "IDCW Option", "Flexi IDCW", "Periodic IDCW"])]
    body = seo.render_fund(BASE, 1, row(ter=2.15, kin=kin + [{"code": 300, "plan": "Unspecified", "option_class": "Other", "option_label": "Not stated"}])).body
    top = body.split("</h1>")[1].split("<h2>")[0]
    assert "<p>Regular plan, Growth option. Expense ratio 2.15% a year.</p>" in top
    assert re.findall(r'href="/funds/(\d+)"', top) == [str(200 + i) for i in range(9)] + ["300"]
    assert ">Direct Monthly IDCW</a> (NAV Rs 10.0000 on 24 Dec 2026)" in top and ">Direct IDCW (205)</a>" in top and ">Direct IDCW (206)</a>" in top and ">scheme code 300</a>" in top
    assert body.count('href="/funds/200"') == 1


def test_twins_are_counted_by_the_words_shown():
    me = row(plan="Direct", option="IDCW", label="Monthly IDCW")
    assert fn.twins(me, [row(plan="Direct", option="IDCW", label=x) for x in ("Weekly IDCW", "IDCW Monthly", "MONTHLY IDCW Option")] + [row("Another Fund", "Direct", "IDCW", "Monthly IDCW")]) == 2


def test_a_name_in_capitals_reads_the_same_on_the_server_and_in_the_app():
    for raw, shown in json.loads((ROOT / "backend/tests/fixtures/display_names_922.json").read_text(encoding="utf-8")):
        assert display_name(raw) == shown
    ts = (ROOT / "frontend/src/lib/displayName.ts").read_text(encoding="utf-8")
    assert ABBREV == set(" ".join(re.findall(r'"([^"]*)"', ts.split("new Set((", 1)[1].split(').split(" ")', 1)[0])).split())
    assert "<h1>SBI Small Cap Fund Regular Growth</h1>" in seo.render_fund(BASE, 1, row("SBI SMALL CAP FUND")).body
