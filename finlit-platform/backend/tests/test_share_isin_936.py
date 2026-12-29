"""Task #936: a company's ISIN is its share's, not that of a warrant or debenture NSE lists under the same symbol. Measured on 27 Dec 2026: ELECTCAST's page
named the ISIN of its warrant (series W1) and MOTHERSON's that of a debenture (D1). An order, not a filter: a trust's unit and an SME share keep theirs."""
import json

import pytest

from finlit import isin
from finlit.store import COMPANY_ISIN_SQL
from test_integration import store  # noqa: F401

# (exchange, id, symbol, ISIN, series) as in Dhan's file of 27 Dec 2026; the odd one of each symbol comes first
LISTED = [("NSE", "18116", "ELECTCAST", "INE086A13016", "W1"), ("NSE", "928", "ELECTCAST", "INE086A01029", "EQ"), ("BSE", "500128", "ELECTCAST", "INE086A01029", "A"),
          ("NSE", "25510", "MOTHERSON", "INE775A08105", "D1"), ("NSE", "4204", "MOTHERSON", "INE775A01035", "EQ"), ("BSE", "517334", "MOTHERSON", "INE775A01035", "A"),
          ("NSE", "17888", "GATECH", "INE224E01028", "EQ"), ("NSE", "17", "GATECHDVR", "INE224E01036", "EQ"),
          ("NSE", "9383", "EMBASSY", "INE041007011", "N0"), ("NSE", "9384", "EMBASSY", "INE041025011", "RR"),                         # a trust: its debenture and its unit
          ("NSE", "771", "SMECO", "INE0QTE07015", "N1"), ("NSE", "772", "SMECO", "INE0QTE01018", "SM"),                               # an SME share beside a bond
          ("NSE", "773", "ONLYBOND", "INE333C07011", "N1"), ("NSE", "774", "BECO", "INE0JHH01011", "BE")]
WANT = {"ELECTCAST": "INE086A01029", "MOTHERSON": "INE775A01035", "GATECH": "INE224E01028", "GATECHDVR": "INE224E01036", "EMBASSY": "INE041025011", "SMECO": "INE0QTE01018",
        "ONLYBOND": "INE333C07011", "BECO": "INE0JHH01011", "599999": "INE086A01029", "NEITHER": None}


@pytest.mark.integration
@pytest.mark.parametrize("turned", [False, True])
async def test_the_share_comes_before_a_warrant_a_debenture_or_a_bond(store, turned, monkeypatch):  # noqa: F811
    monkeypatch.setattr(isin, "valid", lambda i: True)                      # two of these are made up: their check digits do not count here
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ($1, $2, $3, $4, $5)", LISTED[::-1] if turned else LISTED)
        await conn.executemany("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ($1, 'Made Up Ltd', $2, $3)", [
            *[(s, s, None) for s in WANT if s not in ("599999", "NEITHER", "GATECHDVR")], ("GATECHDVR", "GATECH", None),               # as the provider sends it
            ("599999", None, "500128"), ("NEITHER", None, None)])
        got = {r["symbol"]: r["isin"] for r in await conn.fetch(COMPANY_ISIN_SQL, list(WANT))}
    app = type("A", (), {"state": type("S", (), {"store": store})()})()
    assert await isin.symbol_isins(app) == {s: i for s, i in WANT.items() if i}                                                        # page, structured data, screener
    index = json.loads((await store._build_search_index())[0])
    assert {r[0]: i or None for r, i in zip(index["rows"], index["isin"])} == WANT                                                    # search list
    # the stored classification: the same, but by the NSE code alone (GATECHDVR's code is put right where companies are stored, #2672)
    assert got == {**WANT, "GATECHDVR": "INE224E01028"}
