"""FinLit's company list in a process: "never loaded" is its own state (the coordinator, 27 Dec 2026, #2723 shard 1).

A list that companies.ensure() filled from the companies table alone was trusted by load() as freshly loaded whenever the machine had been up for
less than an hour (the time it was loaded was left at 0.0), so a company the whole list holds was "no company" until the hour passed. Now the
time is None until load() reads the whole list, a list from ensure() is never a load, and a lookup on it reads the whole list first."""
import asyncio

import pytest

from finlit.ask import companies as C
from finlit.mcp.gateway import ToolError

WHOLE = [["RELIANCE", "Reliance Industries Ltd", "500325", True], ["TCS", "Tata Consultancy Services Ltd", "532540", True]]
TABLE = [{"symbol": "TCS", "name": "Tata Consultancy Services Ltd"}]          # the companies table of another test: no Reliance


class Gw:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    async def json(self, path, subject=""):
        assert path == "/api/stocks/search-index"
        self.calls += 1
        if self.fail:
            raise ToolError("The company list could not be read")
        return {"rows": WHOLE}


class Pool:
    def acquire(self):
        pool = self

        class Conn:
            async def __aenter__(self):
                return pool

            async def __aexit__(self, *a):
                return False
        return Conn()

    async def fetch(self, sql):
        return TABLE


@pytest.fixture
def boot60(monkeypatch):
    """A machine up 60 s, and a process that has never read the list."""
    clock = [60.0]
    monkeypatch.setattr(C.time, "monotonic", lambda: clock[0])
    for k, v in {"at": None, "names": [], "symbols": set(), "codes": {}}.items():
        monkeypatch.setitem(C._cache, k, v)
    return clock


def test_a_list_from_the_companies_table_alone_is_not_trusted_as_loaded(boot60):
    assert asyncio.run(C.ensure(Pool())) is True and C._cache["at"] is None
    gw = Gw()
    q = "When did Reliance Industries last pay a dividend, and how did its latest quarter go?"
    assert asyncio.run(C.named_in(gw, q)) == ["RELIANCE"] and gw.calls == 1     # one whole read before "no company"
    assert C._cache["at"] == 60.0
    boot60[0] = 70.0
    assert asyncio.run(C.named_in(gw, q)) == ["RELIANCE"] and gw.calls == 1     # the whole list is then trusted for its hour
    boot60[0] = 60.0 + C.TTL + 1
    asyncio.run(C.named_in(gw, q))
    assert gw.calls == 2


def test_a_reset_to_zero_with_names_is_not_trusted_either(boot60):
    """A test's or a fault's old reset (at 0.0 with no names) followed by ensure(): still never loaded."""
    C._cache.update(at=0.0, names=[], symbols=set())
    asyncio.run(C.ensure(Pool()))
    assert C._cache["at"] is None
    gw = Gw()
    assert asyncio.run(C.named_in(gw, "Reliance Industries results")) == ["RELIANCE"] and gw.calls == 1


def test_when_the_whole_list_cannot_be_read_the_table_s_names_still_answer(boot60):
    asyncio.run(C.ensure(Pool()))
    gw = Gw(fail=True)
    assert asyncio.run(C.named_in(gw, "How did Tata Consultancy Services do?")) == ["TCS"] and gw.calls == 1
    assert C._cache["at"] is None                                               # tried again next time
    asyncio.run(C.named_in(gw, "How did Tata Consultancy Services do?"))
    assert gw.calls == 2


def test_with_no_list_at_all_an_unreadable_list_is_still_no_company(boot60):
    gw = Gw(fail=True)
    assert asyncio.run(C.named_in(gw, "Reliance Industries results")) == []
