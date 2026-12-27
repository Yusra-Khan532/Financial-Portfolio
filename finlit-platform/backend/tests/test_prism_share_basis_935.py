"""Task #935: the Prism calculation of a company with a settled share count is told that count, and only those companies' stored reports are renewed."""
import json
from datetime import date

import pytest

from finlit import prism, settled_shares as S
from test_integration import store  # noqa: F401  (fixture)
from test_prism import env, generate, member  # noqa: F401  (fixture and helpers)
from test_prism_audit import put, report

FAR, DAY = date(2099, 1, 1), date(2026, 12, 24)
REAL = (S.ROWS, S.NEW_PER_OLD)          # the table itself, before the fixture below replaces it
LINK = "https://nsearchives.nseindia.com/corporate/x.pdf"


@pytest.fixture(autouse=True)
def rows(monkeypatch):
    monkeypatch.setattr(S, "ROWS", {"ZZSET": S.Settled(full=589922000, day=DAY, until=FAR, price=2910.0, link=LINK), "ZZONE": S.Settled(full=20000000, day=DAY, until=FAR, price=100.0, link=LINK),
                                    "ZZCHECK": S.Settled(full=None, day=DAY, until=FAR, link=LINK)})
    monkeypatch.setattr(S, "NEW_PER_OLD", {"ZZSET": 20})


def test_what_the_calculation_is_told():
    assert S.share_basis("zzset", 2900.0) == {"sharesCr": pytest.approx(58.9922), "newPerOld": 20.0, "mark": "589922000"}
    assert S.share_basis("ZZSET", None)["mark"] == "589922000"                                     # the list price could not be read: the row's own price
    assert S.share_basis("ZZONE", 100.0)["newPerOld"] == 1.0                                       # settled, no bonus or split
    for sym, price in (("ZZCHECK", 10.0), ("ZZCHECK", None), ("ZZSET", 20000.0)):                    # not settled, or the price has left the row
        assert S.share_basis(sym, price) == {"checking": S.CHECKING, "mark": "checking"}
    assert S.share_basis("RELIANCE", 100.0) is None


def test_every_factor_belongs_to_a_settled_row():
    real, factors = REAL
    assert factors and all(real[s].full and f > 0 for s, f in factors.items())
    assert not {"EVONILE", "MITSU"} & set(factors)                                                   # no bonus or split


def test_a_stored_report_on_another_count_is_not_reused():
    rep = lambda mark=None: json.dumps({"inputMeta": {} if mark is None else {"shareBasis": mark}})   # noqa: E731
    assert prism.stale_shares(rep(), "ZZSET") and prism.stale_shares(rep("2950000"), "ZZSET")
    assert not prism.stale_shares(rep("589922000"), "ZZSET") and not prism.stale_shares(rep("checking"), "ZZSET")
    assert prism.stale_shares(rep("20000000"), "ZZCHECK") and not prism.stale_shares(rep("checking"), "ZZCHECK")
    assert not prism.stale_shares(rep(), "RELIANCE") and prism.stale_shares(rep("5"), "RELIANCE")     # a row since removed


@pytest.mark.integration
async def test_the_request_carries_it_for_those_companies_only(env):  # noqa: F811
    app, _ = env
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies(symbol, name) VALUES ('ZZSET', 'Z') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO listing_quotes(symbol, price) VALUES ('ZZSET', 20000) ON CONFLICT (symbol) DO UPDATE SET price = 20000")
        try:
            assert (await prism._report_body(app, "ZZSET", "consolidated"))["shareBasis"]["mark"] == "checking"      # the list price is what decides
            await conn.execute("UPDATE listing_quotes SET price = 2950 WHERE symbol = 'ZZSET'")
            assert (await prism._report_body(app, "ZZSET", "consolidated"))["shareBasis"]["newPerOld"] == 20
            assert "shareBasis" not in await prism._report_body(app, "RELIANCE", "consolidated")
        finally:
            await conn.execute("DELETE FROM listing_quotes WHERE symbol = 'ZZSET'")
            await conn.execute("DELETE FROM companies WHERE symbol = 'ZZSET'")


@pytest.mark.integration
async def test_only_their_reports_are_renewed_by_the_nightly_run_and_once(store):  # noqa: F811
    def rated(sym, mark=None):
        rep = report(sym, "RATED")
        return {**rep, "inputMeta": {**rep["inputMeta"], **({"shareBasis": mark} if mark else {})}}
    syms = ["ZZSET", "ZZONE", "ZZCHECK", "ZZPLAIN", "ZZGONE"]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'ZZ%'")
        for s in syms:
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'summary', '{}', 'x', now())", s)
    mine = lambda got: [s for s in got if s.startswith("ZZ")]   # noqa: E731
    try:
        await put(store, [rated("ZZSET"), rated("ZZONE", "20000000"), rated("ZZCHECK", "2950000"), rated("ZZPLAIN"), rated("ZZGONE", "777")])
        for only in (False, True):
            assert sorted(mine(await prism._pending(store, "consolidated", 7, 1000, [], stale_only=only))) == ["ZZCHECK", "ZZGONE", "ZZSET"]
        await put(store, [rated("ZZSET", "589922000"), rated("ZZONE", "20000000"), rated("ZZCHECK", "checking"), rated("ZZPLAIN"), rated("ZZGONE")])
        assert mine(await prism._pending(store, "consolidated", 7, 1000, [])) == []
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'ZZ%'")
            await conn.execute("DELETE FROM prism_reports")
