"""Task #887 (A14): in IT, pharma and cement, a KPI the registry's own words say each company prints on its own basis is not comparable across
companies, so the deep report's trend chart (learn/charts.kpi_pick) draws a comparable one and the writer reads the others against the company's
own past."""
from __future__ import annotations

from finlit.kpireg import registry as R
from finlit.learn import charts

OWN = {"it": {"cc_growth", "deal_wins", "attrition", "utilisation", "geo_north_america", "geo_europe", "vertical_bfsi"},   # BFSI: M6-11
       "pharma": {"us_revenue", "na_revenue", "india_revenue", "rnd_pct", "anda_filed"},   # na_revenue: #938
       "cement": {"volume", "ebitda_per_tonne", "realisation", "cost_per_tonne"}}                                    # cost per tonne: M6-04


def test_each_own_basis_kpi_is_marked_not_comparable_and_the_api_says_so():
    for key, own in OWN.items():
        ind = R.find(key)[0]
        assert {k.id for k in ind.kpis if not k.comparable} == own
        assert {k["id"] for k in R.public(ind)["kpis"] if not k["comparableAcrossCompanies"]} == own


def test_the_trend_chart_draws_a_kpi_every_company_counts_the_same_way():
    assert [charts.kpi_pick(R.find(k)[0]).id for k in ("it", "pharma", "cement")] == ["headcount", "rnd_spend", "capacity"]
    assert charts.kpi_pick(R.find("banks")[0]).id == "gnpa"                       # the banks' unchanged
