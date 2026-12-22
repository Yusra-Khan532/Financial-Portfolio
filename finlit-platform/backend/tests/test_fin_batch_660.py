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


async def test_each_company_says_whether_the_site_counts_it_a_lender(app):  # noqa: F811
    """22 Dec 2026 (for #899, the coordinator): A3-auto's fact builder fell back to NSE basic industries because the batch answer had no lender flag.
    Beside the items, "lenders" gives the site's own test (the summary's iqInputs.lender) and whether the figures are restated on read after interest
    (normalize/lender_basis); each item stays exactly what the single route serves."""
    from finlit import jsonx
    c = new_client(app)
    store = app.state.store
    summ = await store._section_stored("RELIANCE", "consolidated", "summary")
    expected = bool((jsonx.loads(bytes(summ[0])).get("iqInputs") or {}).get("lender"))
    r = (await c.get("/api/batch/stocks/financials", params={"symbols": "RELIANCE,NOSUCHCO1"})).json()
    assert r["lenders"] == {"RELIANCE": {"lender": expected, "restated": False}}         # nothing stored: no entry, never a guess
    assert r["items"]["RELIANCE"] == (await c.get("/api/stocks/RELIANCE/financials")).json()
    await c.aclose()
