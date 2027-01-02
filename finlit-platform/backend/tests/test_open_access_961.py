"""Task #961, fix 4: five FinLit Prism reports and one Sector Pulse table are open to everyone, from one list a founder changes without a release; every
other company stays locked; and "Notify me" keeps an address for the one email when a plan opens."""
import json

import pytest

from finlit import open_access
from finlit import sector_data as sd
from tests.test_integration import store  # noqa: F401
from tests.test_prism import client, env, generate, member  # noqa: F401

pytestmark = pytest.mark.asyncio
FIVE = ["RELIANCE", "HDFCBANK", "INFY", "ITC", "SUNPHARMA"]


@pytest.fixture(autouse=True)
async def fresh_list(env):  # noqa: F811
    app, _ = env
    rows = await app.state.store.pool.fetch("SELECT kind, key, label, position FROM open_access")
    app.state.open_access = None
    yield
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM open_access")
        await conn.executemany("INSERT INTO open_access (kind, key, label, position) VALUES ($1, $2, $3, $4)", [tuple(r) for r in rows])
        await conn.execute("DELETE FROM plan_notices")


async def test_a_visitor_reads_the_five_reports_and_no_sixth(env):  # noqa: F811
    app, fake = env
    gold, visitor = await member(app, "gold"), client(app)
    for s in FIVE + ["TCS"]:
        assert (await generate(gold, s)).status_code == 200
    made = len(fake.reports)
    for s in FIVE:
        r = await visitor.get(f"/api/prism/reports/latest?symbol={s}")
        assert r.status_code == 200 and r.json()["rating"]["final"] is not None and (r.json().get("completedAt") or r.json().get("createdAt")), s
        assert (await visitor.get(f"/api/prism/history?symbol={s}")).status_code == 200
    for path in ("reports/latest?symbol=TCS", "history?symbol=TCS", "reports/latest?symbol=TCS&view=summary"):
        r = await visitor.get(f"/api/prism/{path}")
        assert r.status_code in (401, 403) and not {"rating", "summary", "points"} & set(r.json()), path
    assert (await generate(visitor, "ITC")).status_code == 401 and len(fake.reports) == made       # a visitor never orders a calculation
    rid = (await visitor.get("/api/prism/reports/latest?symbol=ITC")).json()["id"]
    assert (await visitor.get(f"/api/prism/reports/{rid}/pdf")).status_code in (401, 403)


async def test_the_list_names_the_companies_and_carries_no_score(env):  # noqa: F811
    app, _ = env
    r = await client(app).get("/api/open-access")
    assert r.status_code == 200 and r.json() == {"prism": [{"symbol": s, "name": n} for s, n in zip(FIVE, ["Reliance Industries", "HDFC Bank", "Infosys", "ITC", "Sun Pharma"])], "sectorTable": True}


async def test_an_administrator_changes_the_list_without_a_release(env):  # noqa: F811
    app, _ = env
    admin, visitor = await member(app, "basic", "admin"), client(app)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('TCS', 'Tata Consultancy Services Ltd') ON CONFLICT DO NOTHING")
    body = {"prism": [{"symbol": "tcs", "name": "TCS"}], "sectorTable": False}
    assert (await visitor.put("/api/admin/open-access", json=body)).status_code == 401
    assert (await (await member(app, "gold")).put("/api/admin/open-access", json=body)).status_code == 403
    r = await admin.put("/api/admin/open-access", json=body)
    assert r.status_code == 200, r.text
    now = (await visitor.get("/api/open-access")).json()
    assert [p["symbol"] for p in now["prism"]] == ["RELIANCE", "TCS"] and now["sectorTable"] is False      # the showcase company is always open
    assert (await visitor.get("/api/sectors/open")).status_code == 404
    bad = await admin.put("/api/admin/open-access", json={"prism": [{"symbol": "NOSUCHCO", "name": "x"}], "sectorTable": True})
    assert bad.status_code == 422 and [p["symbol"] for p in (await visitor.get("/api/open-access")).json()["prism"]] == ["RELIANCE", "TCS"]


async def test_a_list_that_cannot_be_read_opens_only_the_showcase_company(env, monkeypatch):  # noqa: F811
    app, _ = env

    class Down:
        async def fetch(self, *_a):
            raise OSError("down")
    with monkeypatch.context() as m:
        m.setattr(app.state.store, "pool", Down())
        assert await open_access.prism_open(app, "RELIANCE") and not await open_access.prism_open(app, "ITC")
        app.state.open_access = None
        assert (await open_access.read(app))["sectorTable"] is False


async def test_the_sector_table_is_open_with_its_date_and_nothing_else_is(env, monkeypatch, tmp_path):  # noqa: F811
    app, _ = env
    folder = tmp_path / sd.LEVELS_DIR / "sectors"
    folder.mkdir(parents=True)
    row = {"name": "Healthcare", "slug": "healthcare", "kind": "sector", "state": "Confirmed", "state_code": "confirmed", "stocks_counted": 120, "breadth": {"above_9": 1, "above_20": 61.5, "above_50": 2},
           "index_vs_52w_high": -4.2, "leader_flags": 7, "held_up": 50, "industries": ["Pharmaceuticals"], "last_thrust": {"date": "2026-10-01"}}
    (folder / "_board.json").write_text(json.dumps({"date": "2026-12-31", "rows": [row, {**row, "kind": "industry", "name": "Pharmaceuticals"}], "leader_flags": [{"symbol": "X"}]}))
    monkeypatch.setattr(open_access.sd, "live_release", lambda: tmp_path)
    visitor = client(app)
    r = await visitor.get("/api/sectors/open")
    assert r.status_code == 200 and r.json() == {"date": "2026-12-31", "rows": [{"name": "Healthcare", "stateCode": "confirmed", "stocks": 120, "rising": 61.5, "belowHigh": -4.2}]}
    for path in ("/api/sectors", "/api/sectors?show=sectors", "/api/sectors/pages", "/api/sectors/healthcare"):
        assert (await visitor.get(path)).status_code == 403, path


async def test_notify_me_keeps_one_row_an_address_and_plan(env):  # noqa: F811
    app, _ = env
    visitor, silver = client(app), await member(app, "silver")
    ask = {"plan": "gold", "feature": "FinLit Prism", "page": "/stocks/TCS"}
    for _ in range(2):                                                  # a repeat is a success too
        r = await visitor.post("/api/notify/plan", json={**ask, "email": "New.Reader@Example.com "})
        assert r.status_code == 202 and r.json() == {"status": "ok"}
    assert (await visitor.post("/api/notify/plan", json={**ask, "email": "not an address"})).status_code == 422
    assert (await visitor.post("/api/notify/plan", json=ask)).status_code == 422                  # a visitor has to give one
    assert (await silver.post("/api/notify/plan", json=ask)).status_code == 202                    # a member does not
    assert (await visitor.post("/api/notify/plan", json={**ask, "email": "bot@example.com", "website": "x"})).status_code == 202
    assert (await visitor.post("/api/notify/plan", json={**ask, "email": "a@example.com", "page": "/x?token=1"})).status_code == 422   # a path only, never what follows the "?"
    rows = await app.state.store.pool.fetch("SELECT email, plan, feature, page, user_id FROM plan_notices ORDER BY user_id NULLS FIRST")
    assert [(r["email"], r["plan"], r["feature"], r["page"]) for r in rows][:1] == [("new.reader@example.com", "gold", "FinLit Prism", "/stocks/TCS")]
    assert len(rows) == 2 and str(rows[1]["user_id"]) == silver.user_id
