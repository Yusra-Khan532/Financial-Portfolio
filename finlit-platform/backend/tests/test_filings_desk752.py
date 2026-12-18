"""Task #752: the News & filings page's one list of facets (finlit/filings_desk.py).

The level and tone rules are the page's (frontend src/newsFilings/model.ts), written in Python too so the server's counts and the page's rows agree.
Both sides are run on the same cases (frontend/src/newsFilings/levelCases752.json; the page's test is newsFilings/desk752.test.ts)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from finlit import filings_desk as fd

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "frontend/src/newsFilings/levelCases752.json").read_text(encoding="utf-8"))["cases"]
PACK = ROOT / "docs/design/news-filings-752/pack/extracted/logic.js"


@pytest.mark.parametrize("c", CASES, ids=[f"{i}-{c['from']}" for i, c in enumerate(CASES)])
def test_the_server_gives_the_same_headline_tone_level_and_impact_as_the_page(c):
    o = fd.orig_of(c["title"], c["category"])
    tn = fd.tone_of(c["score"], c["state"])
    lv = fd.level_of((c["category"] or "").strip(), o, tn, c["state"] == "routine")
    assert {"orig": o, "tone": tn, "lv": lv, "imp": fd.impact_of(lv, c["topic"])} == c["want"]


def test_the_pack_sample_gets_the_packs_own_level_on_all_144_filings():
    src = PACK.read_text(encoding="utf-8")
    fil = json.loads(src[src.index("const FIL = ") + 12:src.index(";\nconst DAYS")])
    assert len(fil) == 144
    score = {"pos": 0.6, "neg": -0.6, "neu": 0.02, "": None}
    for f in fil:
        o = fd.orig_of(f["orig"], f["cat"])
        assert fd.level_of(f["cat"], o, fd.tone_of(score[f["tone"]], None), False) == f["lv"], f


def test_impact_is_the_packs_rule():
    assert fd.impact_of("key", "other") == "hi"
    assert fd.impact_of("rtn", "results") == "lo"
    assert [fd.impact_of("std", t) for t in ("results", "orders", "deals", "capital", "legal", "rating")] == ["md"] * 6
    assert [fd.impact_of("std", t) for t in ("meetings", "business", "people", "compliance", "other")] == ["lo"] * 5


def test_tone_is_the_sites_one_scale_and_a_clearly_negative_filing_is_not_lost():
    assert fd.tone_of(0.26, None) == "pos" and fd.tone_of(0.25, None) == "neu" and fd.tone_of(-0.25, None) == "neu"
    assert fd.tone_of(-0.26, None) == "neg" and fd.tone_of(-0.9, None) == "neg"      # the old page dropped "clearly negative" to no tone at all
    assert fd.tone_of(None, None) == "" and fd.tone_of(0.4, "routine") == "" and fd.tone_of(0.0, "empty") == ""
    assert fd.level_of("Updates", "Some update", "neg", False) == "key"               # wording that leans makes it worth a look


def _row(i, d, cat="General Updates", title="Update", sym="ABC", co="Abc Limited", kind="news", topic=None, score=None, state=None):
    return {"id": i, "item_date": d, "category": cat, "title": title, "symbol": sym, "company": co, "kind": kind, "topic": topic,
            "s_score": score, "s_state": state}


def test_facets_are_columns_counted_back_from_the_newest_day():
    to = date(2026, 12, 18)
    rows = [_row(9, to, cat="Bagging/Receiving of orders/contracts", title="Won an order", topic="orders", score=0.4),
            _row(8, date(2026, 12, 17), cat="ESOP/ESOS/ESPS", title="Allotment under ESOP", sym="XYZ", co="Xyz Ltd", topic="capital", state="routine"),
            _row(7, date(2026, 12, 12), title="Audited results", kind="result", topic="results", sym=None, co=None, score=0.0)]
    f = fd.facets(rows, to, 7)
    assert f["from"] == "2026-12-12" and f["to"] == "2026-12-18" and f["range"] == 7 and f["n"] == 3
    assert f["id"] == [9, 8, 7] and f["d"] == [0, 1, 6]
    assert [f["topics"][i] for i in f["tp"]] == ["orders", "capital", "results"]
    assert f["lv"] == [0, 2, 1] and f["tn"] == [3, 0, 2] and f["res"] == [0, 0, 1]
    assert f["syms"] == ["ABC", "XYZ"] and f["cos"] == ["Abc Limited", "Xyz Ltd"] and f["s"] == [0, 1, -1]
    assert [f["cats"][i] for i in f["c"]] == ["Bagging/Receiving of orders/contracts", "ESOP/ESOS/ESPS", "General Updates"]


def test_a_filing_without_a_stored_topic_gets_the_feeds_topic():
    f = fd.facets([_row(1, date(2026, 12, 18), cat="Credit Rating", title="Credit rating")], date(2026, 12, 18), 7)
    assert f["topics"][f["tp"][0]] == "rating"


def test_ids_are_numbers_without_repeats():
    assert fd.parse_ids("3, 1,3,,2") == [3, 1, 2]
    for bad in ("1;2", "x", "-1", "1" * 13):
        with pytest.raises(ValueError):
            fd.parse_ids(bad)


def test_the_two_routes_are_mounted_and_check_their_input():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app = FastAPI()
    app.include_router(fd.router)
    with TestClient(app) as c:     # each is refused before any database read
        assert c.get("/api/filings/desk?range=14").status_code == 400
        assert c.get("/api/filings/items?ids=a,b").status_code == 400
        assert c.get("/api/filings/items?ids=" + ",".join(str(i) for i in range(1, 62))).status_code == 400
    src = (ROOT / "backend/finlit/api.py").read_text(encoding="utf-8")
    assert 'app.include_router(__import__("finlit.filings_desk", fromlist=["router"]).router)' in src


# ------------------------------------------------------------------------------------------------------------------------- against Postgres
from tests.test_integration import make_settings, store  # noqa: E402,F401  (the fixture)


@pytest.mark.integration
async def test_one_query_gives_every_filing_of_the_period_and_the_rows_by_id(store):  # noqa: F811
    import httpx
    from datetime import datetime, timedelta, timezone

    from finlit.api import create_app
    from finlit.hotcache import CACHE

    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_sentiment s WHERE NOT EXISTS (SELECT 1 FROM feed_items f WHERE f.id = s.feed_id)")
        rows = [("order", "Bagging/Receiving of orders/contracts", "Won an order", 0, "news", None, None),
                ("esop", "ESOP/ESOS/ESPS", "Allotment under ESOP", 1, "news", None, "routine"),
                ("neg", "General Updates", "Plant shut after a fire", 5, "news", -0.6, "read"),
                ("old", "General Updates", "Older than the week", 9, "news", None, None),
                ("calendar", "Results", "Results date", 0, "result", None, None)]
        ids = {}
        for tag, cat, title, back, kind, score, state in rows:
            ids[tag] = await conn.fetchval("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                                           "VALUES ($1, $2, 'FD752', 'Desk Test Limited', $3, 'https://www.nseindia.com/x', $4, $5, true, $6) RETURNING id",
                                           kind, title, "Results calendar" if tag == "calendar" else "Exchange filing", today - timedelta(days=back), cat, f"fd752:{tag}")
            if state:
                await conn.execute("INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state) VALUES ($1, $2, NULL, NULL, NULL, 'test', $3)",
                                   ids[tag], score, state)
    CACHE.clear()
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            r7 = await c.get("/api/filings/desk", params={"range": 7, "q": "desk test"})
            r30 = await c.get("/api/filings/desk", params={"range": 30, "q": "desk test"})
            it = await c.get("/api/filings/items", params={"ids": f"{ids['neg']},{ids['order']},999999"})
    assert r7.status_code == 200 and r7.headers["cache-control"].startswith("public"), r7.text
    f = r7.json()
    mine = {i: k for k, i in ids.items()}
    got = {mine[i]: (d, f["topics"][tp], lv, tn) for i, d, tp, lv, tn in zip(f["id"], f["d"], f["tp"], f["lv"], f["tn"]) if i in mine}
    assert set(got) == {"order", "esop", "neg"}                     # the week only; never the results calendar's dates
    assert got["order"] == (0, "orders", 0, 0) and got["esop"][2:] == (2, 0) and got["neg"][0] == 5 and got["neg"][2:] == (0, 1)
    assert f["cos"][f["syms"].index("FD752")] == "Desk Test Limited"
    assert {mine[i] for i in r30.json()["id"] if i in mine} == {"order", "esop", "neg", "old"}
    assert it.status_code == 200
    assert [x["id"] for x in it.json()["items"]] == [ids["neg"], ids["order"]]         # in the order asked; an unknown id is left out
    assert it.json()["items"][0]["sentiment"] == {"score": -0.6, "band": "clearly_negative"}
