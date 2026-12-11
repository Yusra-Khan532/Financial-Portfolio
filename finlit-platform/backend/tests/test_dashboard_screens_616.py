"""Task #616, pack 12 (the dashboard's Your screens and baskets): GET /api/screener/presets/followed, the ready-made lists a member follows (turned on
"Tell me when this list changes" for), each with its latest saved list. The figures must equal the history route's, which the screener's Changes view
and date menu read."""
import pytest

from finlit import p1_flags
from finlit.presets import api as presets_api

from test_auth import app, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_track_record_621 import D3, D4, PID, seed


@pytest.mark.integration
async def test_followed_lists_carry_the_history_routes_own_counts(app, store):  # noqa: F811
    key = await seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'p1_track'")
    p1_flags.reset()
    gold = await signed_in(app, "fd616-follow@example.com", plan="gold")
    empty = await gold.get("/api/screener/presets/followed")
    assert empty.status_code == 200 and empty.json() == {"lists": [], "max": presets_api.FOLLOWED_MAX}
    assert (await gold.put(f"/api/screener/presets/{PID}/alert")).status_code == 200
    async with store.pool.acquire() as conn:      # a list that is no longer in the registry is left out, never shown half-known
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'fd616-follow@example.com'")
        await conn.execute("INSERT INTO screen_list_alerts (user_id, preset_id, chips) VALUES ($1, 'a-retired-screen', 'none')", uid)
    r = await gold.get("/api/screener/presets/followed")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("no-store")
    (one,) = r.json()["lists"]
    assert one["id"] == PID and one["name"] and one["group"] == "Top rated" and one["locked"] is False
    assert one["chips"] == ([] if key == "none" else key.split(","))
    assert (one["date"], one["count"], one["joined"], one["left"], one["prev"]) == (D4.isoformat(), 3, 1, 0, D3.isoformat())
    hist = (await gold.get(f"/api/screener/presets/{PID}/history")).json()["sessions"]
    latest = next(s for s in hist if s["saved"])
    assert {k: latest[k] for k in ("date", "count", "joined", "left", "prev")} == {k: one[k] for k in ("date", "count", "joined", "left", "prev")}
    assert (await gold.get(f"/api/screener/presets/{PID}")).status_code == 200      # the new path does not shadow a screen's own page
    await gold.aclose()


@pytest.mark.integration
async def test_followed_lists_are_the_members_own_and_gold_figures_only(app, store):  # noqa: F811
    await seed(store)
    silver = await signed_in(app, "fd616-follow-s@example.com", plan="silver")
    async with store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'fd616-follow-s@example.com'")
        await conn.execute("INSERT INTO screen_list_alerts (user_id, preset_id, chips) VALUES ($1, $2, 'none')", uid, PID)
    (one,) = (await silver.get("/api/screener/presets/followed")).json()["lists"]
    assert one["id"] == PID and one["locked"] is True and "count" not in one      # Silver: the name, never the Gold list's figures
    other = await signed_in(app, "fd616-follow-o@example.com", plan="gold")
    assert (await other.get("/api/screener/presets/followed")).json()["lists"] == []      # another member's follows are not theirs
    await silver.aclose()
    await other.aclose()


@pytest.mark.integration
async def test_followed_lists_need_a_member(app):  # noqa: F811
    from test_auth import new_client
    c = new_client(app)
    assert (await c.get("/api/screener/presets/followed")).status_code == 401
    await c.aclose()
