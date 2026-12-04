"""Task #495 (reopened 4 Dec 2026): PR #1167 made classify() place companies in the Extended directory's 35 themes, but the theme list (the page's
route, the board, the route's check of ?theme= and FinLit AI's tool) still came from the notes' 21 buckets. A company placed in one of the 14 new
themes was counted but never shown, ?theme=Fintech & Digital Payments answered 404, the board broke on its row, and the page said "21 themes".
One source now: keywords.THEMES, the directory classify() uses."""

import httpx

from finlit.discovery import board as B
from finlit.discovery import keywords as K
from finlit.discovery import service as D
from test_discovery import exchange, seed
from test_integration import make_settings, store  # noqa: F401  (fixture)

NEW = ("Bioenergy, Recycling & Circular Economy", "Blockchain & Digital Assets", "Capital Goods & Machinery", "Digital Platforms & Consumer Internet",
       "Fintech & Digital Payments", "Hydrogen, Carbon & Climate Technology", "Immersive Media & XR", "IoT & Smart Infrastructure",
       "Power Equipment & Energy Infrastructure", "Quantum & Frontier Computing", "Robotics, Automation & Industry 4.0", "Software, SaaS & IT Services",
       "Specialty Chemicals & Industrial Inputs", "Telecom & Network Infrastructure")
FINTECH = "Fintech & Digital Payments"
PAYMENTS = ("Our UPI payments platform processed 1,200 crore transactions. Digital payments revenue grew 40% to Rs 900 crore. "
            "The payment gateway added 50,000 merchants. Our BNPL and digital lending book reached Rs 2,000 crore. ") * 3


def test_the_themes_are_the_directory_classify_uses_with_every_earlier_name_kept():
    assert set(K.THEMES) == set(K.DIRECTORY) and len(K.THEMES) == 35       # the directory classify() uses, nothing else
    assert set(NEW) <= set(K.THEMES) and len(set(K.THEMES) - set(K.BUCKETS)) == 14
    assert set(K.BUCKETS) <= set(K.THEMES)              # no theme of the 21-theme directory was renamed: stored rows and saved addresses still open
    placed = K.classify(PAYMENTS)
    assert placed["primary"] == FINTECH and placed["primary"] in K.THEMES and all(b in K.THEMES for b in placed["secondary"])
    # a theme a stored row still carries that the directory no longer has would be listed after the directory's, never dropped
    assert K.themes_with([FINTECH, None, "AI & GenAI"]) == K.THEMES
    assert K.themes_with(["Old Theme"]) == [*K.THEMES, "Old Theme"]


def test_the_method_text_names_the_directory_count_and_finlit_ai_knows_every_theme():
    from finlit.ask import pages as P
    assert f"against the {len(K.THEMES)} themes" in D.METHOD and "21 themes" not in D.METHOD
    assert B._method() == D.METHOD                       # the /discover page's "How it is built" reads the board's method
    tool = next(t for t in P.TOOLS if t.name == "get_discovery")
    assert list(tool.properties["theme"]["enum"]) == list(K.THEMES) and f"{len(K.THEMES)} themes" in tool.description
    assert "21 themes" not in tool.description


async def test_a_company_in_a_new_theme_is_listed_opens_with_its_theme_and_is_counted_on_the_board(store):  # noqa: F811
    from finlit.api import create_app
    await seed(store)
    await D.run(store, fetcher=exchange())
    async with store.pool.acquire() as conn:      # as the nightly job stores a company the Extended directory places in Fintech
        await conn.execute("UPDATE discovery_companies SET primary_bucket = $1, secondary = '{}' WHERE symbol = 'BSHIELD'", FINTECH)
        await conn.execute("UPDATE discovery_companies SET primary_bucket = 'Renewable Power', secondary = '{}' WHERE symbol = 'ACMESOLAR'")
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            d = (await c.get("/api/discovery")).json()
            names = [t["name"] for t in d["themes"]]
            assert names == K.THEMES and d["companies"] == 2                       # all 35, the 14 new ones too, empty or not
            fin = next(t for t in d["themes"] if t["name"] == FINTECH)
            assert fin["primary"] == 1 and fin["preview"] == ["Bharat Shield Ltd"] and fin["label"] == FINTECH
            assert sum(t["primary"] for t in d["themes"]) == d["companies"]          # every company counted is listed under its theme
            r = await c.get("/api/discovery?theme=Fintech%20%26%20Digital%20Payments")
            assert r.status_code == 200
            one = next(t for t in r.json()["themes"] if t["name"] == FINTECH)
            assert [x["symbol"] for x in one["companies"]] == ["BSHIELD"] and one["verify"]
            for name in NEW:                                                       # every new theme opens, empty until the job places a company
                assert (await c.get("/api/discovery", params={"theme": name})).status_code == 200
            old = await c.get("/api/discovery", params={"theme": "Renewable Power"})    # an old name, stored and in saved addresses, still opens
            assert old.status_code == 200 and [x["symbol"] for x in next(t for t in old.json()["themes"] if t["name"] == "Renewable Power")["companies"]] == ["ACMESOLAR"]
            assert (await c.get("/api/discovery", params={"theme": "Tulips"})).status_code == 404
            b = await c.get("/api/discovery/board")
            assert b.status_code == 200
            bd = b.json()
    rows = {x["s"]: x for x in bd["rows"]}
    assert rows["BSHIELD"]["th"] == FINTECH and rows["ACMESOLAR"]["th"] == "Renewable Energy & Power"
    th = {t["name"]: t for t in bd["themes"]}
    assert set(th) == set(K.THEMES) - {"Renewable Power"}                           # the 35 themes, Renewable Power shown inside Renewable Energy & Power
    assert th[FINTECH]["n"] == 1 and th[FINTECH]["short"] == "Fintech" and th[FINTECH]["slug"] == "fintech-and-digital-payments" and th[FINTECH]["verify"]
    assert th["Renewable Energy & Power"]["n"] == 1 and th["Renewable Energy & Power"]["merged"] == ["Renewable Power"]
    assert sum(t["n"] for t in bd["themes"]) == bd["companies"] == 2
    assert f"{len(K.THEMES)} themes" in bd["method"]
