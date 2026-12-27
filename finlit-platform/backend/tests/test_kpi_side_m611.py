"""M6-11 (task #873; A13 through the coordinator, 23 Dec 2026): "What share of revenue do the top Indian IT companies get from the US, Europe and
BFSI clients?" The three shares (North America, Europe, BFSI, all marked not comparable: each company draws its geographies and verticals its own
way) are LISTED side by side for named companies or the top N of an NSE group by market value, each cell with its basis and the filing's words,
never ranked by the share. Up to three KPIs in this mode; "highest share" still refused."""
from __future__ import annotations

import pytest

from finlit.ask import kpicards as KC, kpitable as KT
from finlit.kpireg import registry as R
from finlit.kpireg import service as KS
from test_kpi_table_m6 import ENDS, TODAY, _v

M6_11 = "What share of revenue do the top Indian IT companies get from the US, Europe and BFSI clients?"
IT = next(i for i in R.INDUSTRIES if i.key == "it")
COS = [{"symbol": s, "name": n, "basic_industry": "Computers - Software & Consulting"} for s, n in
       (("TCS", "Tata Consultancy Services Ltd"), ("INFY", "Infosys Ltd"), ("HCLTECH", "HCL Technologies Ltd"), ("WIPRO", "Wipro Ltd"),
        ("TECHM", "Tech Mahindra Ltd"), ("LTIM", "LTIMindtree Ltd"))]
CAPS = {"TCS": 1300000.0, "INFY": 650000.0, "HCLTECH": 450000.0, "WIPRO": 280000.0, "TECHM": 150000.0, "LTIM": 140000.0}
SHARES = {"TCS": (49.8, 31.5, 31.2), "INFY": (57.9, 29.6, 27.8), "HCLTECH": (64.6, 28.4, None), "WIPRO": (61.2, 26.9, None),
          "TECHM": (50.1, 24.9, None), "LTIM": (74.5, 14.6, 35.1)}


def _cell(sym, kpi, value, basis):
    return dict(_v(sym, kpi, ENDS[0], value, page=7, kind="Investor presentation"), basis=basis, quote=f"{kpi} {value}%")


VALS = [c for s, (na, eu, bf) in SHARES.items() for c in
        [_cell(s, "geo_north_america", na, "North America"), _cell(s, "geo_europe", eu, "Europe incl. UK")]
        + ([_cell(s, "vertical_bfsi", bf, "BFSI segment")] if bf is not None else [])]


def _block():
    return {"kpis": R.public(IT)["kpis"], **KS.table(IT, COS, VALS, [], {}, TODAY)}


def test_m6_11_asks_three_shares_of_the_top_it_companies():
    q = KT.norm(M6_11)
    assert KC.kpis_asked(q, IT.kpi_ids, q, most=3) == ["geo_north_america", "geo_europe", "vertical_bfsi"]
    assert KC.kpis_asked(q, IT.kpi_ids, q) == []                            # the one-company card's rule (at most two) is unchanged
    assert KT.group_of(M6_11)[2] == "IT companies" and KT.top_of_group(M6_11) == 5
    assert KT.side_by_side_ok(M6_11, 0, True)
    assert KT.leftover(M6_11, ["geo_north_america", "geo_europe", "vertical_bfsi"], q) == []


@pytest.mark.parametrize("q, n", [("the top three IT companies' Europe revenue share", 3), ("North America share of the five largest IT companies", 5),
                                  ("US share of the leading IT companies", 5)])
def test_top_n_of_a_group_is_the_n_largest(q, n):
    assert KT.top_of_group(q) == n and KT.side_by_side_ok(q, 0, True)


@pytest.mark.parametrize("q", ["Which IT companies have the highest US revenue share?", "IT companies ranked by Europe share",
                               "Rank the top IT companies by BFSI share", "IT companies' US revenue share"])       # a ranking, or a whole group unsized
def test_a_ranking_or_an_unsized_group_is_still_refused(q):
    assert not KT.side_by_side_ok(q, 0, True), q


def test_the_card_lists_the_five_largest_each_on_its_own_basis():
    c = KT.table_card(_block(), ["geo_north_america", "geo_europe", "vertical_bfsi"], 1, ("size", 5), "IT companies", CAPS, None, side=True)
    lines = c["text"].splitlines()
    assert lines[0].startswith("Revenue share: North America and Revenue share: Europe and Revenue share: BFSI of IT companies, each on its own basis, "
                               "not ranked, the 5 largest by market value (FinLit's nightly listing quotes) (Q2 FY27):")
    firms = [l.split(",")[0][2:] for l in lines if l.startswith("- ") and ", Revenue share: North America:" in l]
    assert firms == ["Tata Consultancy Services Ltd", "Infosys Ltd", "HCL Technologies Ltd", "Wipro Ltd", "Tech Mahindra Ltd"]   # by size, never by share
    assert "- Tata Consultancy Services Ltd, Revenue share: BFSI: Q2 FY27 31.2% (basis not stated on the page; BFSI segment), “vertical_bfsi 31.2%” [Investor presentation, filed 18 Oct 2026, p.7]" in lines
    assert any(l.startswith("- HCL Technologies Ltd, Revenue share: BFSI: ") and "[FinLit KPI registry]" in l for l in lines)    # not filed: its reason
    assert sum(1 for l in lines if l.startswith("- Not ranked: each company prints")) == 3
    assert "LTIMindtree" not in c["text"]


# ------------------------------------------------------------------------------------------------ from the database, as the card ladder reads it
from datetime import date  # noqa: E402

from finlit.ask import companies as C  # noqa: E402
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401

ZZ = {"ZZITA": ("ZZ Alpha Infotech Ltd", 900000.0, (52.1, 30.2, 29.0)), "ZZITB": ("ZZ Beta Systems Ltd", 500000.0, (60.4, 27.7, 33.3)),
      "ZZITC": ("ZZ Gamma Digital Ltd", 200000.0, (70.0, 18.5, 12.4)), "ZZITD": ("ZZ Delta Soft Ltd", 50000.0, (40.0, 40.0, 20.0))}


@pytest.fixture
async def seeded_it(store):  # noqa: F811
    async with store.pool.acquire() as c:
        for sym, (name, cap, shares) in ZZ.items():
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = $2", sym, name)
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Information Technology', 'Information Technology', 'IT - Software', 'Computers - Software & Consulting', "
                            "'test', 1) ON CONFLICT (symbol) DO UPDATE SET industry = 'IT - Software'", sym)
            await c.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2", sym, cap)
            for kpi, v in zip(("geo_north_america", "geo_europe", "vertical_bfsi"), shares):
                await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                                "VALUES ($1, $2, 'Q2 FY27', $3, $4, '%', $5, $6, $7, $8, 9, $9, 'it-deck-2')",
                                sym, kpi, date(2026, 9, 30), v, "as the company groups it", f"https://www.nseindia.com/{sym.lower()}-deck.pdf",
                                "Investor presentation", date(2026, 10, 20), f"{kpi} {v}%")
    yield store
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "listing_quotes", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - fixed names


@pg
async def test_m6_11_from_the_database_the_three_largest_side_by_side(seeded_it):
    names, symbols = C.index_from([[s, n] for s, (n, _, _) in ZZ.items()])
    q = "What share of revenue do the top three IT companies get from the US, Europe and BFSI clients?"
    async with seeded_it.pool.acquire() as c:
        card = await KT.kpi_table_card(c, q, names, symbols, today=TODAY)
        lines = card["text"].splitlines()
        assert "each on its own basis, not ranked, the 3 largest by market value" in lines[0]
        firms = [l.split(",")[0][2:] for l in lines if ", Revenue share: Europe:" in l]
        assert firms == ["ZZ Alpha Infotech Ltd", "ZZ Beta Systems Ltd", "ZZ Gamma Digital Ltd"]            # by market value, never by share
        assert "- ZZ Beta Systems Ltd, Revenue share: BFSI: Q2 FY27 33.3% (basis not stated on the page; as the company groups it), “vertical_bfsi 33.3%” " \
               "[Investor presentation, filed 20 Oct 2026, p.9]" in lines
        assert await KT.kpi_table_card(c, "Which IT companies have the highest BFSI share?", names, symbols, today=TODAY) is None


def test_top_of_a_group_by_the_kpi_is_a_ranking_and_refused():
    assert not KT.side_by_side_ok("Top IT companies by Europe revenue share", 0, True)
    assert not KT.side_by_side_ok("Top cement companies by realisation per tonne", 0, True)
