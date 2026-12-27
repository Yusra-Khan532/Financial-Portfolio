"""M6-04 (task #873; A13's ask through the coordinator, 23 Dec 2026): a KPI the registry marks not comparable across companies (realisation per
tonne, NIM, attrition ...) asked for two to six NAMED companies is shown side by side, each company's own figure on its own basis, never ranked:
each cell with its basis and the filing's own words. Ranking words (highest, lowest, rank, top ...) and NSE groups stay refused (the card saying
why); a comparable KPI is the table as before."""
from __future__ import annotations

import pytest

from finlit.ask import kpitable as KT
from finlit.kpireg import registry as R
from finlit.kpireg import service as KS
from test_kpi_table_m6 import ENDS, LABEL, TODAY, _v

CEMENT = next(i for i in R.INDUSTRIES if i.key == "cement")
M6_04_REAL = "What is the realisation per tonne for UltraTech Cement, Ambuja Cements and Shree Cement in the latest quarter?"
NAMED = [{"symbol": s, "name": n, "basic_industry": "Cement & Cement Products"} for s, n in
         (("ULTRACEMCO", "UltraTech Cement Ltd"), ("AMBUJACEM", "Ambuja Cements Ltd"), ("SHREECEM", "Shree Cement Ltd"))]


def _block(companies, values):
    return {"kpis": R.public(CEMENT)["kpis"], **KS.table(CEMENT, companies, values, [], {}, TODAY)}


def _r(sym, end, value, basis, quote):
    return dict(_v(sym, "realisation", end, value, page=14, kind="Investor presentation"), unit="rs_t", basis=basis, quote=quote)


VALS = [_r("ULTRACEMCO", ENDS[0], 5410.0, "grey cement, domestic", "Realisation Rs 5,410/t"),
        _r("AMBUJACEM", ENDS[0], 5182.0, "blended, incl. clinker", "Net sales realisation 5,182 per tonne"),
        _r("SHREECEM", ENDS[0], 4890.0, None, "Realisation (Rs/t) 4,890")]


@pytest.mark.parametrize("q, ok", [
    (M6_04_REAL, True),
    ("Compare realisation per tonne of UltraTech Cement and Shree Cement", True),
    ("UltraTech Cement vs Ambuja Cements realisation per tonne", True),
    ("Which of UltraTech Cement and Shree Cement has the highest realisation per tonne?", False),     # a ranking word: refused
    ("Rank UltraTech Cement, Ambuja Cements and Shree Cement by realisation per tonne", False),
    ("Top cement companies by realisation per tonne", False),
])
def test_side_by_side_only_for_named_companies_and_never_with_a_ranking_word(q, ok):
    assert KT.side_by_side_ok(q, named=0 if q.startswith("Top") else 2, group=q.startswith("Top")) is ok


def test_m6_04_each_company_on_its_own_basis_with_its_words_never_ranked():
    c = KT.table_card(_block(NAMED, VALS), ["realisation"], 1, ("named", None), "these companies", None,
                      ["ULTRACEMCO", "AMBUJACEM", "SHREECEM"], side=True)
    lines = c["text"].splitlines()
    assert lines[0] == ("Realisation per tonne of these companies, each on its own basis, not ranked (Q2 FY27): each company's own figure as it "
                        "prints it, copied from its filings (FinLit KPI registry):")
    assert [l.split(",")[0][2:] for l in lines[1:4]] == ["UltraTech Cement Ltd", "Ambuja Cements Ltd", "Shree Cement Ltd"]   # as named, never sorted
    assert lines[1] == ("- UltraTech Cement Ltd, Realisation per tonne: Q2 FY27 ₹5,410/t (basis not stated on the page; grey cement, domestic), “Realisation Rs 5,410/t” "
                        "[Investor presentation, filed 18 Oct 2026, p.14]")
    assert lines[3] == "- Shree Cement Ltd, Realisation per tonne: Q2 FY27 ₹4,890/t (basis not stated on the page), “Realisation (Rs/t) 4,890” [Investor presentation, filed 18 Oct 2026, p.14]"
    assert any(l.startswith("- Not ranked: each company prints Realisation per tonne on its own basis.") and l.endswith("[FinLit KPI registry: Realisation per tonne]")
               for l in lines)
    assert "highest" not in c["text"] and "largest" not in c["text"] and c["kind"] == "kpi_table"


def test_a_comparable_kpi_table_is_unchanged_and_side_needs_two_filed():
    c = KT.table_card(_block(NAMED, VALS[:1]), ["realisation"], 1, ("named", None), "these companies", None, ["ULTRACEMCO", "AMBUJACEM"], side=True)
    assert c is None                                                                   # one filed figure: no table, never half a card
    assert LABEL[ENDS[0]] == "Q2 FY27"


# ------------------------------------------------------------------------------------------------ from the database, as the card ladder reads it
from datetime import date  # noqa: E402

from finlit.ask import cards, companies as C  # noqa: E402
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401
from test_kpi_table_m6 import ZZ, seeded  # noqa: E402,F401


@pytest.fixture
async def with_nim(seeded):  # noqa: F811
    async with seeded.pool.acquire() as c:
        for sym, v, basis in (("ZZPSUA", 3.12, "annualised, domestic"), ("ZZPSUB", 2.95, "annualised, global")):
            await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                            "VALUES ($1, 'nim', 'Q2 FY27', $2, $3, '%', $4, $5, $6, $7, 11, $8, 'bank-deck-1')",
                            sym, date(2026, 9, 30), v, basis, f"https://www.nseindia.com/{sym.lower()}-deck.pdf", "Investor presentation",
                            date(2026, 11, 5), f"NIM {v}%")
    yield seeded


@pg
async def test_nim_of_two_named_banks_side_by_side_from_the_database_and_a_ranking_still_refused(with_nim):
    names, symbols = C.index_from([[s, n] for s, (n, _) in ZZ.items()])
    async with with_nim.pool.acquire() as c:
        t = await KT.kpi_table_card(c, "NIM of ZZ Beta Bank and ZZ Alpha Bank", names, symbols, today=TODAY)
        lines = t["text"].splitlines()
        assert lines[0].startswith("Net interest margin of these companies, each on its own basis, not ranked (Q2 FY27")
        assert lines[1] == ("- ZZ Beta Bank Ltd, Net interest margin: Q2 FY27 2.95% (basis not stated on the page; annualised, global), “NIM 2.95%” "
                            "[Investor presentation, filed 5 Nov 2026, p.11]")
        assert lines[2].startswith("- ZZ Alpha Bank Ltd, Net interest margin: Q2 FY27 3.12% (basis not stated on the page; annualised, domestic)")
        assert await KT.kpi_table_card(c, "Which of ZZ Beta Bank and ZZ Alpha Bank has the higher NIM?", names, symbols, today=TODAY) is None
        assert await KT.kpi_table_card(c, "NIM of public sector banks", names, symbols, today=TODAY) is None        # a group: never side by side

        class _Gw:
            async def json(self, path, params=None, **k):
                assert path == "/api/stocks/search-index"
                return {"rows": [[s, n] for s, (n, _) in ZZ.items()]}
        C._cache.update(at=float("-inf"), names=[], symbols=set())
        k = await cards.kpi_card(_Gw(), c, "Compare NIM of ZZ Alpha Bank and ZZ Beta Bank")
        assert k["kind"] == "kpi_table" and "each on its own basis, not ranked" in k["text"]
        r = await cards.kpi_card(_Gw(), c, "Which of ZZ Alpha Bank and ZZ Beta Bank has the highest NIM?")
        assert r["kind"] == "kpi_not_ranked"
        C._cache.update(at=float("-inf"), names=[], symbols=set())
