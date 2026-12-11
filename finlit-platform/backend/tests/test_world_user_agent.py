"""Global Desk Part 1 follow-up (task #576, 7 Dec 2026): the world data jobs name themselves in the product/version form of a User-Agent
("FinLit/1.0 (...)"). FRED drops a request whose User-Agent has no such token: after Part 1 moved the index fetch into world/quotes.py with
"FinLit (finlitventures.com) market data", the S&P 500, Nasdaq, Dow and Nikkei rows showed a dash ("no answer within 15 s") although FRED
had the closes, while the same request with a product/version name answered in half a second."""
import re
from datetime import date
from urllib.parse import urlparse

import httpx
import pytest

from finlit.lab import global_cues
from finlit.world import gauge_feeds, markets, quotes, series
from finlit.world.adapters import http as adapters_http

PRODUCT = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*/\d[A-Za-z0-9._-]*( \(.+\))?$")


@pytest.mark.parametrize("ua", [series.UA, adapters_http.UA, global_cues.UA, gauge_feeds.UA])   # task #581: the world-gauges job
def test_every_world_data_user_agent_starts_with_product_and_version(ua):
    assert PRODUCT.match(ua), ua
    contact = ua.split("(+", 1)[1].split(";")[0].rstrip(")")          # the address after "(+", up to ";" or ")"
    assert urlparse(contact).hostname == "finlitventures.com", ua


def test_the_old_name_fred_dropped_is_gone():
    assert not PRODUCT.match("FinLit (finlitventures.com) market data")      # the form that got no answer


@pytest.mark.asyncio
async def test_the_fred_request_carries_that_user_agent():
    seen = {}

    def answer(req: httpx.Request) -> httpx.Response:
        seen["ua"], seen["host"] = req.headers.get("user-agent"), req.url.host
        return httpx.Response(200, text="observation_date,SP500\n2026-12-03,7405.98\n2026-12-04,\n")

    async with httpx.AsyncClient(transport=httpx.MockTransport(answer), headers={"User-Agent": series.UA}) as client:
        got, why = await quotes._fred(client, series._Clock(60, 5), {"key": "sp500", "fred": "SP500"}, date(2026, 11, 1))
    assert why is None and seen["host"] == "fred.stlouisfed.org" and seen["ua"] == series.UA
    assert list(got[("sp500", "fred-csv")].values()) == [7405.98]             # the blank day is skipped, never filled in
    assert markets.SHORT["fred-csv"] == "FRED"
