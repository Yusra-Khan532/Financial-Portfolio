"""22 Dec 2026 (for #899, the coordinator): the copied periods at companies above 5,000 Cr (served blank, task #907) may have their real figures on
the FinLit Data platform. Each night the data-shadow job asks the platform for the periods in data/shadow_priority.json first and records per
period "platform = copy", "platform differs" (with whether its profit-and-loss lines add up) or "not on platform", in run:shadow-compare's
summary and the Console. Nothing is refilled. FinEdge's stored copy and the platform are a table row and a MockTransport: no network."""
import json

import pytest

from finlit import data_source as dsrc
from finlit import dataplatform as dp
from test_dataplatform import Provider, _modes, _raw, _settings, clean  # noqa: F401
from test_integration import store  # noqa: F401

TIMKEN_MAR25 = {"period_end": 20250331, "year": 2025, "revenueFromOperations": 10898300000, "expenses": 8711000000, "otherIncome": 180000000,
                "financeCosts": 20000000, "depreciationAndAmortisation": 300000000, "profitBeforeTax": 2367300000, "taxExpense": 600000000,
                "profitLossForPeriod": 1767300000, "income": 11078300000}
COPY_MAR26 = {**TIMKEN_MAR25, "period_end": 20260331, "year": 2026}                 # what FinEdge stored for Jan-Mar 2026: the year-ago column
REAL_MAR26 = {**COPY_MAR26, "revenueFromOperations": 12500000000, "expenses": 9800000000, "income": 12700000000, "profitBeforeTax": 2900000000,
              "profitLossForPeriod": 2200000000, "taxExpense": 700000000}          # adds up: 12700 - 9800 = 2900; 2900 - 700 = 2200


def test_the_three_verdicts():
    same = dsrc.priority_verdict("pl_quarterly", COPY_MAR26, dict(COPY_MAR26))
    assert same["verdict"] == "platform = copy" and same["shared"] >= 8
    real = dsrc.priority_verdict("pl_quarterly", COPY_MAR26, REAL_MAR26)
    assert real["verdict"] == "platform differs" and real["ties"] is True
    broken = dsrc.priority_verdict("pl_quarterly", COPY_MAR26, {**REAL_MAR26, "profitBeforeTax": 5000000000})
    assert broken["verdict"] == "platform differs" and broken["ties"] is False      # different, but its own lines do not add up
    bs = dsrc.priority_verdict("bs_annual", {"period_end": 20260331, "totalAssets": 10.0}, {"period_end": 20260331, "totalAssets": 20.0})
    assert bs["verdict"] == "platform differs" and bs["ties"] is None               # a balance sheet is not checked for ties here
    assert dsrc.priority_verdict("pl_quarterly", COPY_MAR26, None)["verdict"] == "not on platform"


def test_the_list_names_the_seven_large_company_periods():
    rows = dsrc.priority_list()
    assert len(rows) == 7 and {r["symbol"] for r in rows} == {"TIMKEN", "NATIONALUM", "512065", "504346", "MMTC"}
    assert all(r["part"] in dsrc.PART_CODES and r["period"] > r["copies"] for r in rows)


async def test_the_night_asks_the_priority_periods_first_records_them_and_counts_them(clean, monkeypatch):  # noqa: F811
    monkeypatch.setattr(dsrc, "SLICES", 1)
    monkeypatch.setattr(dsrc, "priority_list", lambda: [
        {"symbol": "TIMKEN", "statement": "consolidated", "part": "pl_quarterly", "period": "2026-03-31", "copies": "2025-03-31"},
        {"symbol": "MMTC", "statement": "consolidated", "part": "pl_quarterly", "period": "2025-06-30", "copies": "2024-06-30"},
        {"symbol": "NATIONALUM", "statement": "consolidated", "part": "bs_annual", "period": "2020-03-31", "copies": "2019-03-31"}])
    async with clean.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", dsrc.META_PRIORITY)
    await _modes(clean, statements="shadow")
    q = {"statement_type": "c", "statement_code": "pl", "period": "quarterly"}
    await _raw(clean, "/financials/TIMKEN", q, {"financials": [TIMKEN_MAR25, COPY_MAR26]}, "TIMKEN")
    mm = {**TIMKEN_MAR25, "period_end": 20250630}
    await _raw(clean, "/financials/MMTC", q, {"financials": [mm]}, "MMTC")
    pf = Provider({"/financials/TIMKEN": (200, {"financials": [TIMKEN_MAR25, REAL_MAR26]}), "/financials/MMTC": (200, {"financials": [mm]}),
                   "/financials/NATIONALUM": (200, {"financials": []})}, default=(200, {"financials": []}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    res = await dsrc.run_night(clean, _settings(), max_minutes=5, pace=0)
    assert res["priority"] == {"platform = copy": 1, "platform differs": 1, "not on platform": 1}
    asked = [r.url.path for r in pf.seen]
    assert asked[:3] == ["/compat/finedge/v1/financials/TIMKEN", "/compat/finedge/v1/financials/MMTC", "/compat/finedge/v1/financials/NATIONALUM"]
    from finlit.flows import get_meta
    async with clean.pool.acquire() as conn:
        meta = await get_meta(conn, dsrc.META_PRIORITY)
    (night, rows), = meta.items()
    by = {r["symbol"]: r for r in rows}
    assert by["TIMKEN"]["verdict"] == "platform differs" and by["TIMKEN"]["ties"] is True and by["TIMKEN"]["storedCopy"]
    assert by["MMTC"]["verdict"] == "platform = copy" and by["NATIONALUM"]["verdict"] == "not on platform" and not by["NATIONALUM"]["storedCopy"]
    pf.seen.clear()
    again = await dsrc.run_night(clean, _settings(), max_minutes=5, pace=0)         # once a night: the stored verdicts, no new request for them
    assert again["priority"] == res["priority"] and not any("TIMKEN" in r.url.path for r in pf.seen)


async def test_no_statements_in_shadow_or_no_list_asks_nothing_for_them(clean, monkeypatch):  # noqa: F811
    monkeypatch.setattr(dsrc, "SLICES", 1)
    await _modes(clean, dividends="shadow")
    pf = Provider(default=(200, {"financials": []}))
    dp.PLATFORM_INNER["transport"] = pf.transport
    res = await dsrc.run_night(clean, _settings(), max_minutes=5, pace=0)
    assert "priority" not in res and not any("/financials/" in r.url.path for r in pf.seen)


async def test_the_console_state_carries_the_latest_nights_verdicts(clean, monkeypatch):  # noqa: F811
    from finlit.flows import set_meta
    async with clean.pool.acquire() as conn:
        await set_meta(conn, dsrc.META_PRIORITY, {"2026-12-21": [{"symbol": "X", "verdict": "not on platform"}],
                                                   "2026-12-22": [{"symbol": "TIMKEN", "verdict": "platform differs"}]})
    from finlit import data_source_api as api

    class R:
        class app:
            class state:
                store = clean
                settings = _settings()
    st = await api._state(R())
    assert st["priority"] == {"night": "2026-12-22", "periods": [{"symbol": "TIMKEN", "verdict": "platform differs"}]}
    async with clean.pool.acquire() as conn:
        await set_meta(conn, dsrc.META_SOURCES, {"2026-12-22": {"statements": {"source": "finedge-copy", "status": 200, "path": "/financials/X"}}})
    st = await api._state(R())
    assert st["sources"] == {"night": "2026-12-22", "datasets": {"statements": {"source": "finedge-copy", "status": 200, "path": "/financials/X"}}}


async def test_the_source_of_each_datasets_platform_answer_is_recorded_once_a_night(clean, monkeypatch):  # noqa: F811
    """X-FDP-Source per dataset (the coordinator, 22 Dec 2026): one stored request per dataset asked again of the platform, read only."""
    import httpx
    from finlit.flows import get_meta
    monkeypatch.setattr(dsrc, "SLICES", 1)
    monkeypatch.setattr(dsrc, "priority_list", lambda: [])
    async with clean.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [dsrc.META_SOURCES, dsrc.META_PRIORITY])
    await _modes(clean, dividends="shadow")
    await _raw(clean, "/financials/TCS", {"statement_type": "c", "statement_code": "pl", "period": "quarterly"}, {"financials": []}, "TCS")
    await _raw(clean, "/dividend/TCS", {}, {"data": [{"date": "2025-08-01", "amount": 24}]}, "TCS")
    await _raw(clean, "/corp-announcements", {"from_date": "2026-12-20"}, {"data": []})
    seen = []

    def handler(request):
        seen.append(request.url.path)
        src = {"/compat/finedge/v1/financials/TCS": "finedge-copy", "/compat/finedge/v1/corp-announcements": "platform"}.get(request.url.path)
        return httpx.Response(200, json={"data": []}, headers={"X-FDP-Source": src} if src else {})
    dp.PLATFORM_INNER["transport"] = httpx.MockTransport(handler)
    res = await dsrc.run_night(clean, _settings(), max_minutes=5, pace=0)
    async with clean.pool.acquire() as conn:
        (night, by), = (await get_meta(conn, dsrc.META_SOURCES)).items()
    assert by["statements"]["source"] == "finedge-copy" and by["announcements"]["source"] == "platform"
    assert by["dividends"]["source"] == "not sent" and by["dividends"]["status"] == 200        # answered without the header
    assert by["profile"] == {"source": None, "status": None, "path": None, "note": "no stored request to ask"}
    assert set(by) == {ds for ds, _ in dp.DATASETS}
    assert res["sources"]["finedge-copy"] == 1 and res["sources"]["platform"] == 1 and res["sources"]["not sent"] == 1
    n = len(seen)
    again = await dsrc.run_night(clean, _settings(), max_minutes=5, pace=0)
    assert again["sources"] == res["sources"] and not any(p.endswith("/financials/TCS") for p in seen[n:])   # once a night
