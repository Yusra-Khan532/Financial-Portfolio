"""Task #616 (dashboard packs of 8 Dec 2026, pack 00): the dashboard's layout (sections, persona, width, Compact / Detailed, "In plain words",
the tour) is kept with the account, the same on every device, and checked by the server."""
import pytest

from finlit.auth.routes import DashLayout, PrefsIn
from test_auth import app, anon, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

LAYOUT = {"person": "own", "order": ["market", "money", "week", "alerts", "news", "income", "funds", "sectors", "flows", "global", "heat", "screens", "tools", "learn"],
          "hidden": ["learn", "tools"], "wide": ["flows"], "density": "compact", "explain": True, "tab": "mf", "tour": True, "alertsOpen": True}
SAVED = {**LAYOUT, "v": 0, "collapsed": []}   # task #748 added the layout version and the folded sections (defaults when absent)


def test_the_layout_model_takes_the_14_sections_and_the_six_personas():
    assert DashLayout(**LAYOUT).model_dump() == SAVED
    for person in ("start", "long", "daily", "funds", "research", "income", "own"):
        assert DashLayout(person=person).person == person
    assert PrefsIn(dashLayout=LAYOUT).dashLayout.order[0] == "market"
    assert PrefsIn().dashLayout is None   # an older save has none: the site opens on the Long-term investor layout


@pytest.mark.parametrize("bad", [{"order": ["money", "nope"]}, {"hidden": ["<script>"]}, {"person": "trader"}, {"density": "tiny"},
                                 {"tab": "crypto"}, {"order": ["money"] * 16}, {"email": "x@example.com"}])
def test_a_wrong_layout_is_refused(bad):
    with pytest.raises(Exception):
        DashLayout(**bad)


async def test_the_layout_is_kept_with_the_account(app):  # noqa: F811
    c = await signed_in(app)
    assert (await c.put("/api/me/prefs", json={"palette": "gold", "dashLayout": LAYOUT})).status_code == 200
    assert (await c.get("/api/me/state")).json()["prefs"]["dashLayout"] == SAVED
    assert (await c.put("/api/me/prefs", json={"palette": "gold", "dashLayout": {**LAYOUT, "order": ["nope"]}})).status_code == 422
    await c.aclose()
