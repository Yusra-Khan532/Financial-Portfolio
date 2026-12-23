"""Task #660 (A1c, 01-n2): the Dashboard's financials in one call. GET /api/batch/stocks/financials?symbols=A,B answers each company exactly as the single
route /api/stocks/<symbol>/financials does, null for a company with nothing stored (the page then asks the single route, which prepares it)."""
from __future__ import annotations

import json

from test_auth import app, new_client  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)


async def test_one_call_answers_each_company_as_the_single_route_does(app):  # noqa: F811
    c = new_client(app)
    single = await c.get("/api/stocks/RELIANCE/financials")
    assert single.status_code == 200
    r = await c.get("/api/batch/stocks/financials", params={"symbols": "reliance, NOSUCHCO1,RELIANCE"})
    assert r.status_code == 200 and r.headers["cache-control"] == single.headers["cache-control"]
    items = r.json()["items"]
    assert list(items) == ["RELIANCE", "NOSUCHCO1"]                 # each company once, in the order asked
    assert items["RELIANCE"] == single.json()                        # the same bytes the single route serves
    assert items["NOSUCHCO1"] is None                                # nothing stored: null, never a guess
    again = await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE,NOSUCHCO1"}, headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    await c.aclose()


async def test_bad_lists_are_refused(app):  # noqa: F811
    c = new_client(app)
    for bad in ("", ",", "RELI ANCE", "A" * 30, ",".join(f"S{i}" for i in range(151))):
        assert (await c.get("/api/batch/stocks/financials", params={"symbols": bad})).status_code in (400, 422), bad
    assert (await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE", "statement": "x"})).status_code == 400
    body = (await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE"})).content
    assert json.loads(body)["items"]["RELIANCE"]["yearly"]
    await c.aclose()


async def test_after_the_feed_ended_each_company_carries_the_results_mark_as_the_single_route_does(app, monkeypatch):  # noqa: F811
    """Task #923 (22 Dec 2026): the results mark (provider_end.results_mark, Reg 33) went on the single route only; the Dashboard reads this
    one. After FinEdge's feed ended, a company whose results are due and missing carries the same mark here, and the validator moves with the day."""
    from datetime import date

    from finlit import provider_end
    c = new_client(app)
    before = await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE"})
    monkeypatch.setattr(provider_end, "today_ist", lambda: date(2027, 9, 1))         # long after the feed ended: results are due
    single = await c.get("/api/stocks/RELIANCE/financials")
    r = await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE,NOSUCHCO1"})
    item = r.json()["items"]["RELIANCE"]
    assert single.json().get("provider") and item["provider"] == single.json()["provider"]
    assert item["provider"]["note"].startswith("provider figures ")
    assert r.json()["items"]["NOSUCHCO1"] is None
    assert r.headers["etag"] != before.headers["etag"]
    await c.aclose()
