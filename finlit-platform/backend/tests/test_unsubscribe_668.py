"""Task #668 (launch pipeline L2): every member mail that is not an account mail carries the one-click unsubscribe (List-Unsubscribe and
List-Unsubscribe-Post, RFC 8058) and the footer link, from mailer.py's own scheme; the one-click POST really stops it; account mails carry none.

Made-up members and companies only; no mail leaves the machine (a fake mailer keeps what it is handed). What is guarded:
  * each of the five member mails (digest, rule alerts through alertengine.deliver, saved screens, basket alerts, Mutual Fund Score alerts), built
    by its own sender, carries both headers and the footer link, the link signed for the member's row on the mail list;
  * an unsubscribed address gets none of them; the one-click POST /api/mail/unsubscribe (a real database) turns the address off, and the next
    alert mail is not sent;
  * the account mails (sign-up, reset, already a member, mobile taken) carry no unsubscribe;
  * nothing in finlit/ sends mail around this: every mailer.send outside the account mails and the team's own notice goes through member_mail.
"""
import ast
import json
import os
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from finlit import mailer as list_mail
from finlit import mailpolicy, member_mail
from finlit.auth import mailer as auth_mail

SECRET = "test-secret-key-668-made-up-and-long-enough-x"
SETTINGS = SimpleNamespace(public_site_url="https://finlitventures.test", secret_key=SECRET)
SRC = Path(__file__).resolve().parents[1] / "finlit"


class FakeMailer:
    def __init__(self):
        self.sent = []

    async def send(self, to, subject, body, headers=None):
        self.sent.append({"to": to, "subject": subject, "body": body, "headers": dict(headers or {})})


class FakeConn:
    """The mail list in memory (mail_contacts) and canned answers for the senders' own reads, matched on their SQL."""

    def __init__(self, answers=None):
        self.contacts = {}            # email -> {"id", "status"}
        self.answers = answers or {}  # SQL fragment -> value for fetch / fetchval / fetchrow
        self.executed = []

    def _answer(self, sql, default):
        for frag, v in self.answers.items():
            if frag in sql:
                return v(sql) if callable(v) else v
        return default

    async def execute(self, sql, *args):
        self.executed.append(sql)
        if "INSERT INTO mail_contacts" in sql:
            e = args[0].lower()
            self.contacts.setdefault(e, {"id": len(self.contacts) + 1, "status": "active"})
        return "OK"

    async def fetchrow(self, sql, *args):
        if "FROM mail_contacts" in sql:
            return self.contacts.get(args[0].lower())
        return self._answer(sql, None)

    async def fetch(self, sql, *args):
        return self._answer(sql, [])

    async def fetchval(self, sql, *args):
        return self._answer(sql, None)


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False
        return Ctx()


@pytest.fixture(autouse=True)
def _mail_on(monkeypatch):
    monkeypatch.setattr(mailpolicy, "ALERT_EMAILS", True)    # the member mails are off today (mailpolicy.py); this is what they carry when on
    monkeypatch.setattr("finlit.config.get_settings", lambda: SETTINGS)


def assert_unsubscribable(mail, conn, email):
    cid = conn.contacts[email]["id"]
    url = list_mail.unsub_url(SETTINGS, cid)
    assert mail["headers"] == {"List-Unsubscribe": f"<{url}>, <mailto:{list_mail.FROM_ADDRESS}?subject=unsubscribe>",
                               "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
    assert f"\nUnsubscribe: {url}\n" in mail["body"] and member_mail.SCOPE in mail["body"]
    assert list_mail.token_contact(url.split("t=")[1], SECRET) == cid          # the link is signed for this address's row


# ---------------------------------------------------------------------------------------------------------------- each sender
async def test_rule_alert_through_alertengine_deliver():
    from finlit import alertengine
    conn, m = FakeConn(), FakeMailer()
    await alertengine.deliver(conn, m, "https://finlitventures.test", {"id": 1, "email": "Alpha@Example.com", "prefs": {}},
                              {"id": 7, "symbol": "ZZALPHA", "channels": ["email"]}, "Made-up price alert", "Zz Alpha crossed ₹100.", "/stocks/ZZALPHA")
    assert len(m.sent) == 1 and m.sent[0]["subject"] == "FinLit alert: Made-up price alert"
    assert_unsubscribable(m.sent[0], conn, "alpha@example.com")
    assert alertengine.ALERT_WHY in m.sent[0]["body"]


async def test_weekly_digest(monkeypatch):
    from finlit import digest

    async def build(conn, uid, symbols, today, site_url):
        return "Your week ahead on FinLit\n\nRESULTS THIS WEEK\n  Mon 21 Dec  ZZBRAVO  Q3"
    monkeypatch.setattr(digest, "build", build)
    conn = FakeConn({"FROM user_state s JOIN users u": [{"id": 2, "email": "bravo@example.com", "watchlist": {"lists": []}, "prefs": {}}]})
    m = FakeMailer()
    assert await digest.send_digests(FakePool(conn), m, "https://finlitventures.test", date(2026, 12, 21)) == 1
    assert_unsubscribable(m.sent[0], conn, "bravo@example.com")
    assert digest.WHY in m.sent[0]["body"]


async def test_saved_screen_alert():
    from finlit import screens
    users = [{"id": 3, "email": "charlie@example.com", "plan": "free", "screens": json.dumps([{"name": "Made-up screen", "state": {}}]), "prefs": "{}"}]
    conn = FakeConn({"FROM user_state s JOIN users u": users, "FROM scores": [{"symbol": "ZZCHARLIE", "name": "Zz Charlie", "metrics": {}}],
                     "FROM index_members": [], "SELECT seen FROM screen_state": []})
    m = FakeMailer()
    await screens.check_screens(FakePool(conn), m, "https://finlitventures.test")
    assert len(m.sent) == 1 and "Made-up screen" in m.sent[0]["subject"]
    assert_unsubscribable(m.sent[0], conn, "charlie@example.com")


async def test_basket_alert():
    from finlit.screener import basket_log
    alert = {"last_sent": None, "on_change": True, "size_delta": None, "drift_pts": None, "where_to": "bell_email"}
    conn = FakeConn({"FROM basket_alerts": alert})
    b = {"id": 11, "user_id": 4, "name": "Made-up basket", "email": "delta@example.com", "prefs": "{}"}
    res = {"kind": "run", "joined": [{"symbol": "ZZDELTA", "name": "Zz Delta"}], "left": [], "count": 1, "prevCount": 0}
    m = FakeMailer()
    assert await basket_log.alert_one(conn, None, b, date(2026, 12, 18), res, m, "https://finlitventures.test") == 1
    assert len(m.sent) == 1
    assert_unsubscribable(m.sent[0], conn, "delta@example.com")


async def test_mutual_fund_score_alert():
    from finlit.mfscore import scorehist
    conn, m = FakeConn(), FakeMailer()
    n = await scorehist.send_mails([{"to": "echo@example.com", "title": "Made-up Fund's score moved", "body": "From 60 to 70.", "link": "/funds/1"}],
                                   m, "https://finlitventures.test", FakePool(conn))
    assert n == 1
    assert_unsubscribable(m.sent[0], conn, "echo@example.com")
    assert await scorehist.send_mails([{"to": "echo@example.com", "title": "t", "body": "b", "link": "/funds/1"}], m, "https://x") == 0   # no database: no mail


async def test_an_unsubscribed_address_gets_none_of_them():
    from finlit import alertengine
    conn, m = FakeConn(), FakeMailer()
    conn.contacts["foxtrot@example.com"] = {"id": 9, "status": "unsubscribed"}
    await alertengine.deliver(conn, m, "https://x", {"id": 6, "email": "foxtrot@example.com", "prefs": {}}, {"id": 1, "symbol": "ZZF", "channels": ["email"]},
                              "t", "b", "/stocks/ZZF")
    assert m.sent == []
    assert await member_mail.send(conn, m, "foxtrot@example.com", "s", "b", "why", SETTINGS) == "not sent: the address is unsubscribed"
    assert m.sent == []


# ---------------------------------------------------------------------------------------------------------------- the mail providers
async def test_resend_is_handed_the_headers_and_an_account_mail_goes_without(monkeypatch):
    seen = []

    class Client:
        async def post(self, url, headers=None, json=None):
            seen.append(json)
            return SimpleNamespace(status_code=200)
    r = auth_mail.ResendMailer("re_made_up", "FinLit <noreply@finlitventures.test>")
    r.client = Client()
    h = list_mail.unsubscribe_headers("https://finlitventures.test/api/mail/unsubscribe?t=1.abc")
    await r.send("golf@example.com", "s", "b", headers=h)
    await r.send("golf@example.com", *auth_mail.reset_mail("https://finlitventures.test/reset-password?token=x", "123456"))
    assert seen[0]["headers"] == h and "headers" not in seen[1]


def test_account_mails_carry_no_unsubscribe():
    for subject, body in (auth_mail.verify_mail("https://x/verify?t=1", "Made-up"), auth_mail.reset_mail("https://x/reset?t=1", "123456"),
                          auth_mail.already_mail("https://x/sign-in"), auth_mail.mobile_taken_mail("https://x/sign-in", "https://x/contact")):
        assert "nsubscribe" not in body, subject


def test_every_member_mail_goes_through_member_mail():
    """No mail goes out around the unsubscribe: a direct mailer.send(...) is allowed only for the account mails and the team's own notices
    (a member's query, the daily list of errors of task #672 and the server alert of task #674: all go to the team's address from the settings,
    never to a member; the daily data-health digest of task #928 goes only to accounts with role admin and status active, Notifier.admins; the receipt of a payment the
    member made is an account mail, docs/launch-readiness/CHECKLIST.md section 5: "Login OTPs and receipts are exempt", and it is the only mail billing sends)."""
    allowed = {"auth/routes.py", "page_feedback.py", "member_mail.py", "errortrack.py", "hostalerts.py", "jobs/alerts.py", "billing/service.py"}
    found = []
    for f in SRC.rglob("*.py"):
        rel = str(f.relative_to(SRC))
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "send":
                base = ast.unparse(node.func.value)
                if re.search(r"(^|\.)mailer$", base) and rel not in allowed:
                    found.append(f"{rel}:{node.lineno} {base}.send")
    assert found == []


def test_the_unsubscribe_page_says_what_it_stops():
    tsx = (SRC.parents[1] / "frontend" / "src" / "pages" / "Unsubscribe.tsx").read_text()
    line = "account mails you ask for, such as a password reset, still arrive."
    assert line in tsx.lower() and line in member_mail.SCOPE.lower()
    assert "alert, digest or news mails" in tsx and "alert, digest and news mails" in member_mail.SCOPE


# ---------------------------------------------------------------------------------------------------------------- the one-click POST, on a real database
@pytest.fixture
async def db():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM mail_contacts WHERE email LIKE '%@unsub668.example.com'")
    try:
        yield st
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM mail_contacts WHERE email LIKE '%@unsub668.example.com'")
        await st.close()


async def test_the_one_click_post_stops_the_alert_mails(db):
    import httpx
    from fastapi import FastAPI
    from finlit import alertengine
    app = FastAPI()
    app.include_router(list_mail.router)
    app.state.settings, app.state.store = SETTINGS, db

    class Conn:     # the real mail list; the alert's own bell row is not this test's business
        def __init__(self, real):
            self.real = real

        async def execute(self, sql, *a):
            return "OK" if "INSERT INTO notifications" in sql else await self.real.execute(sql, *a)

        async def fetchrow(self, sql, *a):
            return await self.real.fetchrow(sql, *a)

    m, to = FakeMailer(), "hotel@unsub668.example.com"
    user, a = {"id": 8, "email": to, "prefs": {}}, {"id": 2, "symbol": "ZZHOTEL", "channels": ["email"]}
    async with db.pool.acquire() as real:
        await alertengine.deliver(Conn(real), m, "https://x", user, a, "Made-up alert", "b", "/stocks/ZZHOTEL")
    assert len(m.sent) == 1
    url = re.search(r"<(https://[^>]+)>", m.sent[0]["headers"]["List-Unsubscribe"]).group(1)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://finlitventures.test") as c:
        r = await c.post(url.replace("https://finlitventures.test", ""), content="List-Unsubscribe=One-Click",
                         headers={"content-type": "application/x-www-form-urlencoded"})   # what a mail app sends (RFC 8058)
    assert r.status_code == 200 and r.json()["status"] == "unsubscribed"
    async with db.pool.acquire() as real:
        assert await real.fetchval("SELECT status FROM mail_contacts WHERE email = $1", to) == "unsubscribed"
        await alertengine.deliver(Conn(real), m, "https://x", user, a, "Made-up alert again", "b", "/stocks/ZZHOTEL")
        assert await member_mail.send(real, m, to, "digest", "b", "why", SETTINGS) == "not sent: the address is unsubscribed"
    assert len(m.sent) == 1          # nothing after the click
