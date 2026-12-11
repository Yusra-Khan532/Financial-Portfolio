"""Task #621 (rework), the reviewer's point 2: while the server was restarting, the Advanced screener's all-companies table said "Not rated yet" for
every company, RELIANCE included (rated). When the Prism ratings cannot be read, each row now carries prism_state "error" (the page says the scores
could not load); a company with no stored rating still says "none" (not rated yet), and a rated one keeps its score."""

import pytest

from finlit import prism_screen
from finlit.api import create_app
from test_auth import signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_screener_prism import put


def test_a_blank_row_says_none_unless_the_ratings_could_not_be_read():
    assert prism_screen.blank()["prism_state"] == "none"
    assert prism_screen.blank("none")["prism_state"] == "none"
    unread = prism_screen.blank("error")
    assert unread["prism_state"] == "error" and unread["prism_final"] is None and set(unread) == set(prism_screen.blank())
    assert prism_screen.blank("anything else")["prism_state"] == "none"


@pytest.fixture
async def app(ingested):  # noqa: F811
    from finlit.screener import data as screener_data
    app = create_app(make_settings(showcase_symbols=["TCS"]), store=ingested)
    async with app.router.lifespan_context(app):
        await ingested.pool.execute("DELETE FROM prism_reports")
        await ingested.redis.delete("universe:gold", "universe:silver", "universe:basic")
        yield app
    screener_data.reset()


@pytest.mark.integration
async def test_the_universe_says_the_ratings_could_not_be_read_instead_of_not_rated_yet(app, monkeypatch):
    store = app.state.store
    await put(store, "RELIANCE", final=59.0, label="AVERAGE")

    async def down(*_a, **_k):
        raise ConnectionError("the database is restarting")
    monkeypatch.setattr(store, "prism_cards", down)
    gold = await signed_in(app, "gold621@example.com", plan="gold")
    body = (await gold.get("/api/screener/universe")).json()
    assert body["prism"] is None
    assert body["rows"] and all(r["prism_state"] == "error" and r["prism_final"] is None for r in body["rows"])
    monkeypatch.undo()
    await store.redis.delete("universe:gold")
    rows = {r["symbol"]: r for r in (await gold.get("/api/screener/universe")).json()["rows"]}
    assert rows["RELIANCE"]["prism_state"] == "stored" and rows["RELIANCE"]["prism_final"] == 59.0
    assert next(r for s, r in rows.items() if s != "RELIANCE")["prism_state"] == "none"
    await gold.aclose()


@pytest.mark.integration
async def test_a_copy_built_without_the_ratings_is_rebuilt_on_the_next_request(app, monkeypatch):
    store = app.state.store

    async def down(*_a, **_k):
        raise ConnectionError("the database is restarting")
    monkeypatch.setattr(store, "prism_cards", down)
    gold = await signed_in(app, "gold621b@example.com", plan="gold")
    await gold.get("/api/screener/universe")
    assert (await store.redis.hget("universe:gold", "built")) == b"0"          # stale at once: never kept as fresh for three minutes
    await gold.aclose()
