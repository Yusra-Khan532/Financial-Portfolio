"""S2 (B7's dry run of the next answer check, 23 Dec 2026; the coordinator's ruling): "Build HDFC Bank's net interest margin bridge from Q2 FY26 to
Q2 FY27 ..." asks ONE bank's own NIM over time, yet got the card saying NIM is never ranked across companies: a word of the question matched a
second listed name, so it counted as two companies. The not-ranked card now fires only on a cross-company or ranking ask: without a ranking
word, the companies counted are those classified into an industry that has the KPI asked (a non-bank named by a stray word is not a second bank),
and the one-company KPI card picks the bank the same way. A real cross-company ask still gets the card."""
from __future__ import annotations

import pytest

from finlit.ask import cards, companies as C, kpicards as KC

S2 = ("Build HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27: show the change in yield on advances and cost of funds in "
      "basis points")
ROWS = [["HDFCBANK", "HDFC Bank Ltd"], ["BASISPTS", "Basis Points Ltd"], ["ICICIBANK", "ICICI Bank Ltd"]]
CLASS = {"HDFCBANK": ("Banks", "Private Sector Bank"), "ICICIBANK": ("Banks", "Private Sector Bank"),
         "BASISPTS": ("Capital Markets", "Stockbroking & Allied")}


class _Conn:
    def __init__(self):
        self.sql = []

    async def fetch(self, sql, *a):
        self.sql.append(sql)
        if "company_classification" in sql:
            return [{"symbol": s, "industry": CLASS[s][0], "basic_industry": CLASS[s][1]} for s in a[0] if s in CLASS]
        return []

    async def fetchrow(self, sql, *a):
        if "company_classification" in sql and a and a[0] in CLASS:
            return {"industry": CLASS[a[0]][0], "basic_industry": CLASS[a[0]][1]}
        return None


class _Gw:
    async def json(self, path, params=None, **k):
        assert path == "/api/stocks/search-index"
        return {"rows": ROWS}


@pytest.fixture(autouse=True)
def fresh_index():
    C._cache.update(at=float("-inf"), names=[], symbols=set())
    yield
    C._cache.update(at=float("-inf"), names=[], symbols=set())


def test_s2_matches_a_stray_second_name_which_is_the_fault():
    names, symbols = C.index_from(ROWS)
    assert C.find(S2, names, symbols, limit=3) == ["BASISPTS", "HDFCBANK"]


async def test_the_companies_counted_are_those_with_the_kpi_asked():
    names, symbols = C.index_from(ROWS)
    assert await KC.with_kpi(_Conn(), S2, ["BASISPTS", "HDFCBANK"], names) == ["HDFCBANK"]
    assert await KC.with_kpi(_Conn(), "NIM of HDFC Bank and ICICI Bank", ["HDFCBANK", "ICICIBANK"], names) == ["HDFCBANK", "ICICIBANK"]


async def test_s2_never_gets_the_not_ranked_card(monkeypatch):
    seen = {}

    async def table(conn, sym, today=None):
        seen["sym"] = sym
        return {"symbol": sym, "kpis": [], "company": {"symbol": sym, "name": "HDFC Bank Ltd", "kpis": {}}}
    from finlit.kpireg import service as KS
    monkeypatch.setattr(KS, "company_table", table)
    c = await cards.kpi_card(_Gw(), _Conn(), S2)
    assert c is None or c["kind"] != "kpi_not_ranked"
    assert seen.get("sym") == "HDFCBANK"                       # the one-company KPI card read the bank, not the stray name


@pytest.mark.parametrize("q", ["Compare NIM of HDFC Bank and ICICI Bank", "HDFC Bank and ICICI Bank net interest margin",
                               "Which bank has the highest NIM?"])
async def test_a_real_cross_company_or_ranking_ask_still_gets_the_card(q):
    c = await cards.kpi_card(_Gw(), _Conn(), q)
    assert c is not None and c["kind"] in ("kpi_not_ranked", "kpi_table"), q
    if q.startswith("Which"):
        assert c["kind"] == "kpi_not_ranked"
