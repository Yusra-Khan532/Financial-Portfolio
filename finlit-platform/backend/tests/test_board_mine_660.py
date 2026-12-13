"""Task #660 (A1b, 01_WHY_STILL_OPEN "Equity portfolio: remove the /api/discovery/board call"): POST /api/discovery/board/mine, the board cut to the
member's companies and the companies sharing their main themes (finlit/discovery/board.py board_for()). The Equity portfolio's themes are worked out
from it exactly as from the whole board: every company of each of the member's main themes is there, the theme list is whole, no filings lists."""

import httpx
import pytest

from finlit.discovery import board as B
from test_discovery import exchange, seed
from finlit.discovery import service as D
from test_integration import make_settings, store  # noqa: F401  (fixture)


def _row(s, th, sec=()):
    return {"s": s, "n": s + " Ltd", "th": th, "sec": list(sec), "st": "Operating", "tone": None, "fc": 0, "ev": {}, "mac": None, "sc": None, "ind": None,
            "dd": None, "pg": None, "grp": None}


FAKE = {"updated": "2026-12-12T00:00:00", "companies": 5, "read": 9, "days": 90, "events": list(B.EVENTS), "eventsTracked": [], "caution": "c", "method": "m",
        "rows": [_row("AAA", "AI & GenAI", ["Semiconductors"]), _row("BBB", "AI & GenAI"), _row("CCC", "Semiconductors"), _row("DDD", "Defence & Aerospace"),
                 _row("EEE", "Defence & Aerospace")],
        "themes": [{"name": "AI & GenAI", "n": 2}, {"name": "Semiconductors", "n": 1}, {"name": "Defence & Aerospace", "n": 2}],
        "efil": {"order": [{"s": "DDD"}]}, "thfil": {"Defence & Aerospace": [{"s": "DDD"}]}}


@pytest.fixture
def fake_board(monkeypatch):
    calls = []

    async def fake(store, per_event=None, per_theme=None):
        calls.append((per_event, per_theme))
        return FAKE
    monkeypatch.setattr(B, "board", fake)
    B._MINE.pop("b", None)
    yield calls
    B._MINE.pop("b", None)


async def test_the_cut_keeps_every_company_of_the_members_main_themes_and_nothing_else(fake_board):
    d = await B.board_for(None, ["AAA"])
    # AAA's main theme is AI & GenAI: BBB shares it and is kept (the theme's median and counts need it); CCC is only a theme AAA mentions, DDD and EEE are
    # another theme. The theme list is whole and the filings lists are left out.
    assert [r["s"] for r in d["rows"]] == ["AAA", "BBB"]
    assert d["rows"][0] == FAKE["rows"][0] and d["rows"][1] == {"s": "BBB", "th": "AI & GenAI", "sec": []}   # another company: only its theme
    assert d["themes"] == FAKE["themes"] and d["efil"] == {} and d["thfil"] == {}
    assert d["updated"] == FAKE["updated"] and d["caution"] == "c"
    assert [r["s"] for r in (await B.board_for(None, ["DDD", "ZZZ"]))["rows"]] == ["DDD", "EEE"]     # a company not on Discover adds nothing
    assert (await B.board_for(None, []))["rows"] == []
    assert fake_board == [(0, 0)]                     # one build, kept for the next asks, without the filings lists
    B._MINE["b"] = (B._MINE["b"][0] - B.MINE_TTL_S - 1, FAKE)
    await B.board_for(None, ["AAA"])
    assert len(fake_board) == 2                       # built again once the copy is older than MINE_TTL_S


async def test_the_route_takes_the_list_in_the_body_and_refuses_a_bad_one(store, fake_board):  # noqa: F811
    from finlit.api import create_app
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/discovery/board/mine", json={"symbols": ["eee", "EEE", "AAA"]})
            assert r.status_code == 200 and r.headers["cache-control"] == "no-store"      # the member's own list: never kept by a shared cache
            assert [x["s"] for x in r.json()["rows"]] == ["AAA", "BBB", "DDD", "EEE"]
            assert (await c.post("/api/discovery/board/mine", json={"symbols": ["NOT A SYMBOL"]})).status_code == 400
            assert (await c.post("/api/discovery/board/mine", json={"symbols": ["X" * 21]})).status_code == 422
            assert (await c.post("/api/discovery/board/mine", json={"symbols": ["A"] * 2501})).status_code == 422
            assert (await c.get("/api/discovery/board/mine")).status_code == 405       # never a GET with the list in the URL


async def test_on_real_data_the_cut_rows_are_the_boards_own_rows(store):  # noqa: F811
    from finlit.api import create_app
    await seed(store)
    await D.run(store, fetcher=exchange())
    B._MINE.pop("b", None)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            whole = (await c.get("/api/discovery/board")).json()
            one = whole["rows"][0]
            mine = (await c.post("/api/discovery/board/mine", json={"symbols": [one["s"]]})).json()
    B._MINE.pop("b", None)
    same = [r for r in whole["rows"] if r["th"] == one["th"]]
    assert [r["s"] for r in mine["rows"]] == [r["s"] for r in same]
    strip = lambda r: {k: v for k, v in r.items() if k != "lf"}             # noqa: E731  (the latest filing is read with the filings lists left out)
    assert strip(mine["rows"][[r["s"] for r in same].index(one["s"])]) == strip(one)             # the member's own row is the board's own row
    assert all(r == {"s": w["s"], "th": w["th"], "sec": []} for r, w in zip(mine["rows"], same) if r["s"] != one["s"])
    assert mine["themes"] == whole["themes"] and mine["updated"] == whole["updated"]
