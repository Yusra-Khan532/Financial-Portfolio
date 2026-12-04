"""Task #510 (team, 4 Dec 2026): "if a person already generated ai summary in concall for a specific company then with every login there is no need to
regenerate it untill he/she isnt satisfied with the summary / after generation of ai summary give a drop down to hide it and show it"."""
import dataclasses

import pytest

from test_auth import ORIGIN, app, login, new_client, signed_in  # noqa: F401  (fixtures and helpers)
from test_concall_278 import LETTERS, S, _seed
from test_integration import ingested, store  # noqa: F401  (fixtures)

LINK = "https://nsearchives.nseindia.com/corporate/RELIANCE_tr.pdf"


async def _login_again(app, email):
    """A new login of the same member: a fresh browser, its own session."""
    c = new_client(app)
    r = await login(c, email)
    assert r.status_code == 200, r.text
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    return c


async def _ready(app, monkeypatch, texts):
    await _seed(app)

    async def pages_of(link):
        return [p.replace("{up}", "November 30, 2026") for p in LETTERS.get(link, ["No call."])]

    await S.run(app.state.store, pages_of=pages_of)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_summary_mine")
    import finlit.concall.api as A
    calls = []

    async def fake_write(request, row, pages, name):
        calls.append(row["link"])
        return texts.pop(0)
    monkeypatch.setattr(A, "_write_summary", fake_write)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key=app.state.settings.anthropic_api_key or "test-key")
    return calls


@pytest.mark.integration
async def test_a_summary_follows_the_member_to_every_login_and_is_never_written_again_unless_asked(app, monkeypatch):  # noqa: F811
    calls = await _ready(app, monkeypatch, ["## Quarter\n- Revenue grew (p. 1)\n## Outlook\n- Orders rose (p. 2)",
                                            "## Quarter\n- A fuller second summary (p. 1)\n## Outlook\n- Margins held (p. 2)", ""])
    gold = await signed_in(app, "cc510a@example.com", plan="gold")
    assert (await gold.get("/api/concalls/summary/mine")).json() == {"items": []}
    first = (await gold.post("/api/concalls/summary", json={"link": LINK})).json()
    assert first["cached"] is False and first["used"] == 1
    # the next login (a new session, any device): the call is listed as the member's, shown, and opening it writes nothing new
    again = await _login_again(app, "cc510a@example.com")
    assert (await again.get("/api/concalls/summary/mine")).json() == {"items": [{"link": LINK, "shown": True}]}
    opened = (await again.post("/api/concalls/summary", json={"link": LINK})).json()
    assert opened["cached"] is True and opened["used"] == 1 and calls == [LINK]
    # the drop-down: hidden is kept with the account
    r = await again.post("/api/concalls/summary/shown", json={"link": LINK, "shown": False})
    assert r.json() == {"ok": True, "shown": False}
    assert (await gold.get("/api/concalls/summary/mine")).json()["items"] == [{"link": LINK, "shown": False}]
    # not satisfied: "Write it again" writes a new one, uses one of the month's summaries, and replaces the stored one
    redo = (await again.post("/api/concalls/summary", json={"link": LINK, "again": True})).json()
    assert redo["again"] is True and redo["cached"] is False and redo["used"] == 2 and "fuller second summary" in redo["text"]
    assert "fuller second summary" in (await gold.post("/api/concalls/summary", json={"link": LINK})).json()["text"]
    # a rewrite that cannot be written leaves the summary as it was and gives the summary back
    r = await again.post("/api/concalls/summary", json={"link": LINK, "again": True})
    assert r.status_code >= 500 and "unchanged" in r.json()["detail"]["detail"]
    after = (await again.post("/api/concalls/summary", json={"link": LINK})).json()
    assert after["used"] == 2 and "fuller second summary" in after["text"]


@pytest.mark.integration
async def test_a_visitor_has_no_summaries_and_cannot_change_one(app):  # noqa: F811
    from httpx import ASGITransport, AsyncClient
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as anon:
        assert (await anon.get("/api/concalls/summary/mine")).json() == {"items": []}
        assert (await anon.post("/api/concalls/summary/shown", json={"link": LINK, "shown": False})).status_code == 401
