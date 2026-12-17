"""Task #750 (search developer pack 16 Dec 2026, 05 D-01 and D-02): the search list's sectors and industries are NSE's own names.

Measured live on 17 Dec 2026 before the change: 32 sector names in /api/stocks/search-index (" Industrials", "Industrials ", "Consumer
Discretionary\\n", "SERVICES", "COMMODITIES", one-company groups such as "Sugar") and 3,248 of 5,887 companies without an industry, while the
stored classification (company_classification) already placed 5,806 companies in NSE's 12 macro sectors and 58 industries.
"""
from __future__ import annotations

import gzip
import json

from finlit import taxonomy
from finlit.store import SEARCH_KEY, _search_body

TWELVE = {"Commodities", "Consumer Discretionary", "Diversified", "Energy", "Fast Moving Consumer Goods", "Financial Services", "Healthcare",
          "Industrials", "Information Technology", "Services", "Telecommunication", "Utilities"}


def test_macro_of_places_every_dirty_name_seen_live_in_one_of_the_twelve():
    live = [" Industrials", "Industrials ", "Industries", " Commodities", "COMMODITIES", "Auto Components", "Capital Goods",
            "Capital Goods-Non Electrical Equipment", "Construction", "Consumer Discretionary\n", "FMCG", "Fast Moving Consumer Goods ",
            "Hotels & Restaurants", "Mining & Mineral products", "Miscellaneous", "Real Estate Investment Trusts", "SERVICES", "Sugar",
            "Telecom - Cellular & Fixed line services", "Telecom Equipment & Infra Services", "Banks", "Diversified"]
    got = {n: taxonomy.macro_of(n) for n in live}
    assert all(v in TWELVE for v in got.values()), got
    assert got[" Industrials"] == got["Industrials "] == got["Industries"] == got["Capital Goods"] == "Industrials"
    assert got["SERVICES"] == "Services" and got["FMCG"] == got["Sugar"] == "Fast Moving Consumer Goods" and got["Banks"] == "Financial Services"
    assert taxonomy.macro_of("") is None and taxonomy.macro_of(None) is None and taxonomy.macro_of("Not a sector") is None   # never a made-up name


def test_industry_name_uses_nse_spelling():
    assert taxonomy.industry_name("it - software") == "IT - Software" and taxonomy.industry_name("Paper Forest and Jute Products") == "Paper, Forest & Jute Products"
    assert taxonomy.industry_name("Banks") == "Banks" and taxonomy.industry_name("") is None


def _row(sym, sector=None, cls_macro=None, cls_industry=None, mcap=100.0):
    return {"symbol": sym, "name": sym.title() + " Ltd", "nse_code": sym, "bse_code": "5000" + str(len(sym)), "ready": False, "sector": sector,
            "cls_macro": cls_macro, "cls_industry": cls_industry, "mcap": mcap, "isin": "", "bse_id": None}


def test_index_reads_the_stored_classification_first_then_cleans_the_older_field():
    rows = [_row("AAA", sector=" Industrials", cls_macro="Financial Services", cls_industry="Banks"),   # the classification wins
            _row("BBB", sector="SERVICES"), _row("CCC", sector="Consumer Discretionary\n"), _row("DDD", sector="Sugar"),
            _row("EEE", sector="Unknown words"), _row("FFF")]
    body, packed = _search_body(rows)
    data = json.loads(body)
    assert json.loads(gzip.decompress(packed)) == data
    names = data["sectors"]
    assert set(names) <= TWELVE and len(names) == len(set(names))
    at = {r[0]: i for i, r in enumerate(data["rows"])}
    sector = lambda s: names[data["sec"][at[s]]] if data["sec"][at[s]] >= 0 else None   # noqa: E731
    assert [sector(s) for s in ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF")] == [
        "Financial Services", "Services", "Consumer Discretionary", "Fast Moving Consumer Goods", None, None]
    ind = data["industries"]
    assert ind[data["ind"][at["AAA"]]] == "Banks"
    assert all(len(r) in (4, 5) for r in data["rows"])     # the row shape older readers use is unchanged


def test_plain_rows_without_the_new_columns_still_build():
    rows = [{k: v for k, v in _row("AAA", sector="Banks").items() if not k.startswith("cls_")}]
    data = json.loads(_search_body(rows)[0])
    assert data["sectors"] == ["Financial Services"] and data["sec"] == [0]


def test_a_new_cache_key_makes_every_server_build_the_clean_list():
    assert SEARCH_KEY == "search-index:v4"
