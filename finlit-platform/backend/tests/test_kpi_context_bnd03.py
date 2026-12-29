"""A KPI-card fault found by B3's pass of the 130 answer-check prompts on main (23 Dec 2026): BND-03 "Is the US yield curve inverted now? What is
the 2-year vs 10-year spread?" got the card saying a KPI is not ranked across companies: the bare words "the US" matched the IT companies' North
America revenue share. A geographic or vertical share now counts only when the question also asks about revenue (revenue, share, sales,
business, clients, customers, geography); a real cross-company or ranking ask of a share still gets the card."""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies as C, kpicards as KC
from finlit.kpireg import registry as R

BND_03 = "Is the US yield curve inverted now? What is the 2- year vs 10-year spread?"
M6_11 = "What share of revenue do the top Indian IT companies get from the US, Europe and BFSI clients?"
IT = next(i for i in R.INDUSTRIES if i.key == "it")


@pytest.mark.parametrize("q", [BND_03, "How did the US markets do today?", "Is Europe in a recession?", "Compare US and Europe inflation"])
def test_a_place_with_no_revenue_ask_is_no_kpi(q):
    assert KC.not_comparable(q) == [] and KC.not_ranked_card(q, 0) is None
    assert KC.kpis_asked(q, IT.kpi_ids) == []


@pytest.mark.parametrize("q, ids", [(M6_11, ["geo_north_america", "geo_europe", "vertical_bfsi"]),
                                    ("TCS revenue from North America", ["geo_north_america"]), ("Infosys Europe revenue share", ["geo_europe"]),
                                    ("How much of HCLTech's business comes from the US?", ["geo_north_america"])])
def test_a_place_asked_with_revenue_is_still_the_kpi(q, ids):
    assert KC.kpis_asked(q, IT.kpi_ids, most=3) == ids


class _Conn:
    async def fetch(self, sql, *a):
        return []

    async def fetchrow(self, sql, *a):
        return None


class _Gw:
    async def json(self, path, params=None, **k):
        assert path == "/api/stocks/search-index"
        return {"rows": [["TCS", "Tata Consultancy Services Ltd"], ["INFY", "Infosys Ltd"]]}


@pytest.fixture(autouse=True)
def fresh_index():
    C._cache.update(at=float("-inf"), names=[], symbols=set())
    yield
    C._cache.update(at=float("-inf"), names=[], symbols=set())


async def test_a_ranking_still_gets_the_not_ranked_card():
    c = await cards.kpi_card(_Gw(), _Conn(), "Which IT companies have the highest US revenue share?")
    assert c is not None and c["kind"] == "kpi_not_ranked"
    assert await cards.kpi_card(_Gw(), _Conn(), BND_03) is None
