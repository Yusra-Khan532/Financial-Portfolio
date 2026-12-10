"""Task #631, the UI/UX audit of 9 Dec 2026 (Pranshu Mishra), its Critical findings that code can fix.

M1: "Internal job alerts ('FinLit job failing: concalls') appear as a pop-up on every page and fill the bell icon's list", seen while "Previewing the
Platinum plan: the site shows exactly what a Platinum member sees". Job alerts go only to administrators; a plan preview now leaves them out of the
bell, its pop-up, "mark all read" and "clear". Without a preview the administrator's bell is as before.

IP1: "IPO cards on the Markets page open pages that say 'This IPO is not in our records' (/ipo/123100, /ipo/123097)": the calendar's own id was used
where the IPO report wants its record's id. The calendar feed (members' calendar subscriptions) had the same link; it now opens the IPOs page with
that IPO's Details (frontend: MarketsToday.ipoHref and Ipo.tsx ?open=)."""
from datetime import date, datetime, timezone

import pytest

from finlit import calendar_feed as cf
from finlit.alertapi import previewing
from finlit.auth.service import Ctx, admin_view
from test_auth import app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

VIEW = "x-finlit-view-as"


def test_a_plan_preview_is_told_apart_from_an_administrator_s_own_view():
    admin = Ctx(user_id="a", session_id="s", email="boss@example.com", name="Boss", role="admin")
    assert previewing(admin_view(admin, "platinum")) and previewing(admin_view(admin, "free"))
    assert not previewing(admin_view(admin, None)) and not previewing(admin_view(admin, "nonsense"))


def test_calendar_feed_ipo_links_never_use_a_report_id():
    ipo = {"id": 123100, "name": "Acme Solar", "kind": "mainboard", "open_date": date(2026, 12, 9), "close_date": date(2026, 12, 11), "listing_date": None,
           "price_low": 95, "price_high": 100, "lot_size": 150, "issue_size_cr": 500}
    evs = cf.ipo_events([ipo], "https://finlitventures.com", datetime(2026, 12, 10, tzinfo=timezone.utc))
    urls = [x for e in evs for x in e if x.startswith("URL:")]
    assert urls and all(u == "URL:https://finlitventures.com/ipo?open=123100" for u in urls)
    assert not any("/ipo/123100" in x for e in evs for x in e)         # the address the audit found dead


async def _job_alert(app, email):
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = $1", email)
        await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link, push) VALUES ($1, 'system', 'FinLit job failing: concalls', "
                           "'3 runs failed', '/console', false)", uid)
        await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link, push) VALUES ($1, 'price', 'RELIANCE – Price is now ₹1,250', "
                           "'Your alert', '/stocks/RELIANCE', false)", uid)


@pytest.mark.integration
async def test_a_plan_preview_never_shows_the_administrators_job_alerts(app):  # noqa: F811
    admin = await make_admin(app)
    await _job_alert(app, "boss@example.com")
    own = (await admin.get("/api/notifications")).json()
    assert own["unread"] == 2 and {n["title"] for n in own["notifications"]} == {"FinLit job failing: concalls", "RELIANCE – Price is now ₹1,250"}
    pv = (await admin.get("/api/notifications", headers={VIEW: "platinum"})).json()
    assert pv["unread"] == 1 and [n["title"] for n in pv["notifications"]] == ["RELIANCE – Price is now ₹1,250"]   # what a Platinum member would see
    # "mark all read" and "clear" in a preview touch only what the preview shows: the job alert is still unread in the administrator's own bell
    assert (await admin.post("/api/notifications/read", json={}, headers={VIEW: "platinum"})).json()["unread"] == 0
    assert (await admin.get("/api/notifications?unread=true")).json()["unread"] == 1
    await admin.delete("/api/notifications", headers={VIEW: "gold"})
    left = (await admin.get("/api/notifications")).json()["notifications"]
    assert [n["title"] for n in left] == ["FinLit job failing: concalls"]


@pytest.mark.integration
async def test_a_member_s_notices_are_unchanged(app):  # noqa: F811
    m = await signed_in(app, "m631@example.com", plan="platinum")
    await _job_alert(app, "m631@example.com")                           # (members never get a job alert; even if one existed, a member's bell is as before)
    assert (await m.get("/api/notifications", headers={VIEW: "free"})).json()["unread"] == 2   # the preview header means nothing for a member
    assert (await m.get("/api/notifications")).json()["unread"] == 2
