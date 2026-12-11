"""Task #631 R2: the Stock screener's industry list is NSE's industries only. A label held by one company that sits under no NSE sector
("Machinery & Equipment", HGS (India) on the live site) made the list read "All 60" against NSE's 59. The company keeps its label and stays findable."""
import json

import pytest
from finlit.screener import data
from finlit.screener.data import Table
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401


def _row(sym, macro, industry):
    return {"symbol": sym, "name": sym.title(), "sector": macro, "macro_sector": macro, "industry": industry, "band": "mixed",
            "metrics": json.dumps({"market_cap": 1000})}


ROWS = [_row("ABB", "Industrials", "Electrical Equipment"), _row("HDFCBANK", "Financial Services", "Banks"),
        _row("TRADEX", "Services", "Trading"), _row("HGSX", "Industrials", "Machinery & Equipment")]


@pytest.fixture
def table():
    data._table = Table(ROWS, {}, {})
    yield data._table
    data.reset()


@pytest.mark.integration
async def test_industry_list_keeps_to_nses_industries(app, table):  # noqa: F811
    async with new_client(app) as anon:
        cat = (await anon.get("/api/screener/catalog")).json()
        names = [x["name"] for x in cat["industries"]]
        assert "Machinery & Equipment" not in names                      # under no NSE sector: not an option, so the count is NSE's
        assert names == ["Banks", "Electrical Equipment", "Trading"]     # "Trading" stays: its macro sector has one NSE sector (Services)
        assert all(x["nseSector"] for x in cat["industries"])
        d = (await anon.post("/api/screener/query", json={"cats": {}, "columns": ["market_cap"], "limit": 10})).json()
        assert d["total"] == 4 and "HGSX" in [r["symbol"] for r in d["rows"]]   # the company itself is still in the screener
