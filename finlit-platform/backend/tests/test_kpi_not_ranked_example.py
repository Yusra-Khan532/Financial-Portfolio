"""The not-ranked card's last line (B3, 23 Dec 2026, found in #2433's live check): it gave a hard-coded example, "for example "HDFC Bank Revenue
share: North America"", naming a bank for an IT measure. The line now names no company: it says one company of the KPI's own industry, asked by
name with the measure, gets its own figures."""
from __future__ import annotations

import pytest

from finlit.ask import kpicards as KC


@pytest.mark.parametrize("q, industry, measure", [
    ("Which IT companies have the highest US revenue share?", "IT - Software", "Revenue share: North America"),
    ("Which bank has the highest NIM?", "Banks", "Net interest margin"),
])
def test_the_last_line_names_the_kpis_own_industry_and_no_company(q, industry, measure):
    last = KC.not_ranked_card(q, 0)["text"].splitlines()[-1]
    assert last == (f"- One company's own figures, quarter by quarter with the document and page, come up when one {industry} company is asked by "
                    f"name with the measure (its name and \"{measure}\"). [FinLit KPI registry]")
    assert "HDFC Bank" not in last


@pytest.mark.parametrize("q, kpi", [("Which IT companies have the highest US revenue share?", "geo_north_america"),
                                    ("Which pharma companies have the highest US revenue?", "us_revenue"),
                                    ("Rank IT companies by Europe revenue share", "geo_europe")])
def test_a_group_named_keeps_only_its_own_industrys_kpi(q, kpi):
    got = KC.not_comparable(q)
    assert [k for k, _ in got] == [kpi], (q, got)
    assert all(len(entries) == 1 for _, entries in got)            # one industry: the group's own


def test_no_group_named_keeps_every_industry_that_has_the_kpi():
    got = dict(KC.not_comparable("Which company has the highest provision coverage ratio?"))
    assert {e[0].key for e in got["pcr"]} == {"banks", "nbfc"}
