"""Task #542, item 14 (M14): "One ETF page. An ETF opens at /funds/:id and at /etfs/:symbol with different layouts. Keep /etfs/:symbol; redirect the other."
AMFI files every ETF as a scheme (NIFTYBEES is scheme 140084). The fund API names the ETF's exchange symbol (matched by ISIN against etf_funds) so the app
opens /etfs/<symbol>; the server answers /funds/<code> with a 301 (tests/test_seo.py); /api/isin/<isin> links an ETF to /etfs/<symbol> (tests/test_isin.py)."""
import inspect
import json

import pytest

from finlit import mf


def test_the_scheme_is_matched_to_its_etf_by_isin_or_reinvestment_isin():
    q = mf.ETF_OF_SCHEME
    assert "FROM etf_funds e" in q and "e.isin IN (s.isin, s.isin_reinvest)" in q and q.endswith("LIMIT 1")


def test_the_fund_page_payload_names_the_etf_symbol():
    src = inspect.getsource(mf.detail_payload)
    assert '"etfSymbol": etf' in src and "ETF_OF_SCHEME" in src


class _Redis:
    def __init__(self, hot):
        self.hot = hot

    async def hincrby(self, *a):
        return 1

    async def get(self, k):
        return self.hot


@pytest.mark.parametrize("hot,used", [(json.dumps({"code": 140084, "etfSymbol": "NIFTYBEES", "pageTitle": "x"}).encode(), True), (json.dumps({"code": 140084}).encode(), False),
                                       (json.dumps({"code": 140084, "etfSymbol": None}).encode(), False)])      # task #922: a page built before it had its name
async def test_a_hot_page_built_before_the_etf_link_is_rebuilt(monkeypatch, hot, used):
    """A finished page kept from the night before (no etfSymbol) would keep the ETF on the fund layout for up to 36 hours; it is rebuilt instead."""
    built = []

    async def fake_cached(request, kind, key, build):
        built.append(key)
        return "rebuilt"

    async def no_isin(request, code, suffix):
        return None

    monkeypatch.setattr(mf, "cached_json", fake_cached)
    monkeypatch.setattr(mf, "_by_isin", no_isin)
    req = type("R", (), {"app": type("A", (), {"state": type("S", (), {"store": type("St", (), {"redis": _Redis(hot)})()})()})()})()
    out = await mf.detail(req, "140084")
    if used:
        assert built == [] and out.headers["X-MF-Path"] == "hot"
    else:
        assert built == ["140084"] and out == "rebuilt"
