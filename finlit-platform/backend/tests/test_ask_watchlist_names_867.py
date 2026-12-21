"""Task #867, point 3 (the owner's member run of 20 Dec 2026): FinLit AI suggested the member's watchlist companies and showed one as "532124 (a BSE
code)", because the watchlist tool gave the model bare saved codes. Each saved code now comes with its company's symbol and name from FinLit's
company list (the search index: [symbol, name, bse, ready]), a symbol or a BSE code alike, and the tool tells the model to use the name."""
import pytest

from finlit.ask import companies as C, tools

ROWS = [["TCS", "Tata Consultancy Services Ltd", "532540", 1], ["NEWGEN", "Newgen Software Technologies Ltd", "540900", 1],
        ["532124", "Gujarat Bse Only Ltd", "532124", 1], ["HDFCBANK", "HDFC Bank Ltd", "500180", 1]]


class FakeGw:
    def __init__(self, lists):
        self.lists, self.paths = lists, []

    async def json(self, path, *a, **k):
        self.paths.append(path)
        if path == "/api/me/state":
            return {"watchlist": {"lists": self.lists}}
        if path == "/api/stocks/search-index":
            return {"rows": ROWS}
        raise AssertionError(path)


@pytest.fixture(autouse=True)
def fresh_cache():
    C._cache.update(at=0.0, names=[], symbols=set(), codes={})
    yield
    C._cache.update(at=0.0, names=[], symbols=set(), codes={})


def test_every_saved_code_maps_to_its_company_a_symbol_or_a_bse_code():
    codes = C.codes_from(ROWS)
    assert codes["TCS"] == ("TCS", "Tata Consultancy Services Ltd") and codes["532540"] == ("TCS", "Tata Consultancy Services Ltd")
    assert codes["532124"] == ("532124", "Gujarat Bse Only Ltd")                                   # a BSE-only company: its code is its symbol
    assert C.codes_from([["X", "", "1", 1]]) == {}                                                 # no name: nothing to show


async def test_the_watchlist_names_each_company_and_says_so_for_a_code_it_cannot_match():
    gw = FakeGw([{"name": "IT", "symbols": ["TCS", "540900", "532124", "999999"]}])
    out = await tools.get_my_watchlists(gw, {})
    lst = out.data["lists"][0]
    assert lst["symbols"] == ["TCS", "540900", "532124", "999999"]                                # what was saved, unchanged
    assert lst["companies"] == [{"code": "TCS", "symbol": "TCS", "name": "Tata Consultancy Services Ltd"},
                                {"code": "540900", "symbol": "NEWGEN", "name": "Newgen Software Technologies Ltd"},
                                {"code": "532124", "symbol": "532124", "name": "Gujarat Bse Only Ltd"},
                                {"code": "999999"}]
    assert "never by its code" in out.notes[0] and "999999" in out.notes[1]
    assert "/api/stocks/search-index" in out.routes


async def test_no_watchlist_reads_nothing_more():
    gw = FakeGw([])
    out = await tools.get_my_watchlists(gw, {})
    assert out.data == {"lists": []} and out.notes == ["The member has no watchlists on FinLit yet."] and gw.paths == ["/api/me/state"]
