"""Task #495 follow-up: the matcher reads the Extended directory (35 themes), so a new presentation can place a company in a theme that is not one of the
first 21 (keywords.BUCKETS). Before this fix the board counted rows into a map built from the 21 only, so such a company made GET /api/discovery/board
fail (KeyError) and the Discover page empty; the overview and FinLit AI did not list the theme and /api/discovery?theme=<new theme> said "No such theme"."""

import httpx

from finlit.ask import pages as AP
from finlit.discovery import keywords as K
from finlit.discovery import service as D
from test_discovery import exchange, seed
from test_integration import make_settings, store  # noqa: F401  (fixture)

NEW, NEW2, UNUSED = "Fintech & Digital Payments", "Software, SaaS & IT Services", "Quantum & Frontier Computing"


def test_every_theme_of_the_directory_is_a_theme_and_the_first_21_keep_their_order():
    assert len(K.DIRECTORY) == 35 and set(K.BUCKETS) <= set(K.THEMES) and set(K.DIRECTORY) <= set(K.THEMES)
    assert K.THEMES[:len(K.BUCKETS)] == list(K.BUCKETS) and len(K.THEMES) == len(set(K.THEMES))
    assert {NEW, NEW2, UNUSED} <= set(K.THEMES) - set(K.BUCKETS)
    assert AP.DISCOVERY_THEMES == K.THEMES                      # FinLit AI's Discover tool accepts every theme a company can have
    assert f"{len(K.THEMES)} themes" in D.METHOD and len(K.THEMES) == 35 and "21 themes" not in D.METHOD


async def test_a_company_placed_in_a_new_theme_is_counted_on_the_board_and_listed_in_the_overview(store):  # noqa: F811
    from finlit.api import create_app
    await seed(store)
    await D.run(store, fetcher=exchange())
    async with store.pool.acquire() as conn:
        syms = [r["symbol"] for r in await conn.fetch("SELECT symbol FROM discovery_companies WHERE primary_bucket IS NOT NULL ORDER BY symbol")]
        assert syms
        await conn.execute("UPDATE discovery_companies SET primary_bucket = $1, secondary = $2::text[] WHERE symbol = $3", NEW, [NEW2], syms[0])
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.get("/api/discovery/board")
            assert r.status_code == 200, r.text
            d = r.json()
            ov = await c.get("/api/discovery")
            assert ov.status_code == 200, ov.text
            one = await c.get("/api/discovery", params={"theme": NEW})
            assert one.status_code == 200, one.text
            empty = await c.get("/api/discovery", params={"theme": UNUSED})
            assert empty.status_code == 200                       # a theme of the directory no company has yet: an empty theme, not "No such theme"
            assert (await c.get("/api/discovery", params={"theme": "Not a theme"})).status_code == 404
    rows = {x["s"]: x for x in d["rows"]}
    assert rows[syms[0]]["th"] == NEW and rows[syms[0]]["sec"] == [NEW2]
    th = {t["name"]: t for t in d["themes"]}
    assert th[NEW]["n"] == 1 and th[NEW]["short"] == "Fintech" and th[NEW]["slug"] and not th[NEW]["broad"]
    assert th[NEW2]["n"] == 0 and th[NEW2]["also"] == 1        # listed as another theme of that company
    assert th[UNUSED]["n"] == 0 and th[UNUSED]["also"] == 0     # task #495 reopened: one list, the directory's; a theme no company has yet shows 0
    assert set(K.BUCKETS) - {"Renewable Power"} <= set(th)      # the first 21 are listed as before, empty or not
    assert sum(t["n"] for t in d["themes"]) == d["companies"]   # every company counted once
    names = [t["name"] for t in ov.json()["themes"]]
    assert NEW in names and NEW2 in names and UNUSED in names and names == K.THEMES
    assert [c["symbol"] for c in next(t for t in one.json()["themes"] if t["name"] == NEW)["companies"]] == [syms[0]]
