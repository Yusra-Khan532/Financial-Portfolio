"""Task #551: /api/me/portfolio-summary and the assistant's "Summarise my portfolio (SWOT)" against real Postgres and Redis.

What must hold: a visitor is refused; each view follows the portfolio pages' plan rules (funds: the mutual fund area; stocks: the equity area;
Overall: both, and only offered when the member holds both); a member only ever sees a summary of their OWN holdings; the summary refreshes when
the holdings change; feedback is stored with the point's input metrics and only for the member's own summary; the model only rewords (an advice
sentence it returns is rejected and the rules' sentence stays); the assistant answers the SWOT question from the same summary without the model and
declines "which fund should I exit?" after it."""

import asyncio
import dataclasses
import json
import re
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from finlit.ask import api as ask_api
from finlit.swot import api as swot_api
from finlit.swot import words as w
from test_ask import events_of
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, schemes  # noqa: F401  (the funds fixture, autouse)

pytestmark = pytest.mark.integration
URL = "/api/me/portfolio-summary"
LONG_AGO = (date.today() - timedelta(days=3 * 365)).isoformat()
MIG = Path(swot_api.__file__).parent.parent / "migrations" / "172_swot_feedback.sql"


@pytest.fixture(autouse=True)
async def feedback_table(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS swot_feedback CASCADE")
        await conn.execute(MIG.read_text())
        for sym, price in (("SWOTA", 1500.0), ("SWOTB", 400.0), ("SWOTC", 90.0)):
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'summary', $2, 'e', now()) "
                               "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body",
                               sym, json.dumps({"quote": {"price": price, "changePct": 0.4, "asOf": date.today().isoformat()}}))
    yield
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'SWOT%'")


async def add_fund(c, code, units="100", invested="10000", on=LONG_AGO):
    r = await c.post("/api/me/mf-portfolio", json={"code": code, "units": units, "invested": invested, "boughtOn": on, "pf": "main"})
    assert r.status_code == 201, r.text


async def put_stocks(c, rows):
    hs = [{"id": f"h{i}", "symbol": s, "qty": q, "price": p, "date": d, "owned": True} for i, (s, q, p, d) in enumerate(rows)]
    r = await c.put("/api/me/portfolio", json={"holdings": hs})
    assert r.status_code == 200, r.text


def all_text(body) -> str:
    return json.dumps(body, ensure_ascii=False)


# ------------------------------------------------------------------------------------------------------------------ plans

async def test_visitor_is_refused(app):  # noqa: F811
    assert (await new_client(app).get(URL)).status_code == 401


@pytest.mark.parametrize("plan, ok", [("basic", set()), ("free", set()), ("mfetf", {"mf"}), ("equity", {"eq"}), ("combined", {"mf", "eq", "combined"}),
                                      ("silver", {"mf", "eq", "combined"}), ("gold", {"mf", "eq", "combined"}), ("platinum", {"mf", "eq", "combined"})])
async def test_each_view_follows_the_portfolio_pages_plan_rules(app, plan, ok):  # noqa: F811
    c = await signed_in(app, f"{plan}@example.com", plan=None if plan == "basic" else plan)
    for kind in ("mf", "eq", "combined"):
        r = await c.get(URL, params={"kind": kind})
        if kind in ok:
            assert r.status_code == 200, (plan, kind, r.text)
            assert r.headers["cache-control"] == "private, no-store"
        else:
            assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required", (plan, kind)


# ------------------------------------------------------------------------------------------------------------------ own holdings only

async def test_a_member_only_ever_sees_their_own_holdings(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    ravi = await signed_in(app, "ravi@example.com", plan="silver")
    await add_fund(asha, BASE + 1)
    await add_fund(asha, BASE + 5, units="50", invested="2000")
    a = (await asha.get(URL, params={"kind": "mf"})).json()
    assert a["status"] == "ok" and a["snapshot"]["count"] == 2
    assert "Alpha Bluechip" in all_text(a)
    r = (await ravi.get(URL, params={"kind": "mf"})).json()
    assert r["status"] == "empty" and r["message"] == "Add your mutual fund holdings to get a summary."
    assert "Alpha Bluechip" not in all_text(r) and "Delta Small Cap" not in all_text(r)
    # the query takes no member id: asking with Asha's summary id still gives Ravi's own (empty) summary
    r2 = (await ravi.get(URL, params={"kind": "mf", "id": a["id"], "user": "asha"})).json()
    assert r2["status"] == "empty"


async def test_every_point_has_its_source_and_date_and_the_disclaimer_stays(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 2, units="100", invested="9000")      # a Regular plan with a Direct version: a rupee cost
    await add_fund(asha, BASE + 5, units="10", invested="500")
    s = (await asha.get(URL, params={"kind": "mf"})).json()
    assert s["disclaimer"] == w.DISCLAIMER and s["disclaimer"].endswith("General information, not investment advice.") and "not a recommendation" in s["disclaimer"]
    assert s["goalNote"] == w.NO_GOAL
    assert any(d["key"] == "nav" for d in s["dates"])
    pts = [p for q in "SWOT" for p in s["points"][q]]
    assert pts, s
    for p in pts:
        assert p["how"]["source"] and (p["how"]["date"] or p["asOf"] or p["how"]["dateWhy"]), p
        assert w.advice_words(p["text"]) == []
    assert any(p["id"] == "mf.W.cost.regular" for p in s["points"]["W"])
    assert s["skipped"], "the checks FinLit could not run are listed with their reasons"


async def test_the_overall_view_is_offered_only_when_both_are_held(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 1)
    s = (await asha.get(URL, params={"kind": "mf"})).json()
    assert "combined" not in s["tabs"] and s["tabs"] == ["mf", "eq"]
    assert (await asha.get(URL, params={"kind": "combined"})).json()["status"] == "empty"
    await put_stocks(asha, [("SWOTA", 10, 1200, "2024-01-10"), ("SWOTB", 30, 300, "2023-05-02"), ("SWOTC", 100, 80, "2022-03-01")])
    s = (await asha.get(URL, params={"kind": "eq"})).json()
    assert s["tabs"] == ["combined", "mf", "eq"]
    assert s["status"] == "ok" and s["snapshot"]["count"] == 3
    c = (await asha.get(URL, params={"kind": "combined"})).json()
    assert c["status"] == "ok" and all(len(c["points"][q]) <= 2 for q in "SWOT")


async def test_the_summary_refreshes_when_holdings_change(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 1)
    one = (await asha.get(URL, params={"kind": "mf"})).json()
    again = (await asha.get(URL, params={"kind": "mf"})).json()
    assert again["id"] == one["id"] and again["updatedAt"] == one["updatedAt"], "the same holdings: the cached summary"
    assert one["status"] == "few" and "only Strengths and Weaknesses" in one["note"]
    await add_fund(asha, BASE + 5, units="40", invested="2000")
    two = (await asha.get(URL, params={"kind": "mf"})).json()
    assert two["id"] != one["id"] and two["snapshot"]["count"] == 2 and two["status"] == "ok"


async def test_a_goal_changes_the_view(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 1)
    await add_fund(asha, BASE + 5)
    s = (await asha.get(URL, params={"kind": "mf", "horizon": 2, "risk": "low"})).json()
    assert s["goalNote"] is None and s["goal"]["years"] == 2 and s["goal"]["band"]["equity_max"] == 30
    assert (await asha.get(URL, params={"kind": "mf", "horizon": 99})).status_code == 422


# ------------------------------------------------------------------------------------------------------------------ feedback

async def test_feedback_is_kept_with_the_points_metrics_and_only_for_the_own_summary(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    ravi = await signed_in(app, "ravi@example.com", plan="silver")
    await add_fund(asha, BASE + 2)
    await add_fund(asha, BASE + 5)
    s = (await asha.get(URL, params={"kind": "mf"})).json()
    p = next(p for q in "SWOT" for p in s["points"][q])
    body = {"kind": "mf", "id": s["id"], "pointId": p["id"], "vote": "up"}
    assert (await asha.post(URL + "/feedback", json=body)).status_code == 200
    assert (await asha.post(URL + "/feedback", json={**body, "vote": "down"})).status_code == 200      # a changed vote, one row
    assert (await asha.post(URL + "/feedback", json={**body, "vote": "report", "note": "The cost looks wrong"})).status_code == 200
    async with app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT f.vote, f.note, f.point, f.metrics FROM swot_feedback f JOIN users u ON u.id = f.user_id WHERE u.email = 'asha@example.com' ORDER BY f.id")
    assert [r["vote"] for r in rows] == ["down", "report"]
    assert rows[1]["note"] == "The cost looks wrong"
    assert json.loads(rows[0]["point"])["metric"] == p["metric"] and json.loads(rows[0]["metrics"])["source"]
    assert (await ravi.post(URL + "/feedback", json=body)).status_code == 409, "another member's summary id is not theirs"
    assert (await new_client(app).post(URL + "/feedback", json=body)).status_code in (401, 403)
    bad = await asha.post(URL + "/feedback", json={**body, "pointId": "mf.W.nope"})
    assert bad.status_code == 404


# ------------------------------------------------------------------------------------------------------------------ the model words, the guard checks

class FakeCreate:
    def __init__(self, reply):
        self.reply, self.calls = reply, []
        self.messages = self

    async def create(self, **params):
        self.calls.append(params)
        return NS(content=[NS(text=self.reply(params))], stop_reason="end_turn")


async def test_the_model_only_rewords_and_advice_is_rejected(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 2)
    await add_fund(asha, BASE + 5)

    def reply(params):
        ids = json.loads(params["messages"][0]["content"].split("show: ", 1)[1].split("\n", 1)[0])
        first = next(i for q in "SWOT" for i in ids[q])
        return json.dumps({"headline": "Two equity funds, one of them in a Regular plan.", "points": {first: "You should sell **Alpha Bluechip** now."}})
    fake = FakeCreate(reply)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-swot")
    ask_api._clients["sk-swot"] = fake
    try:
        s = (await asha.get(URL, params={"kind": "mf"})).json()
        assert s["wording"] == "pending"
        for _ in range(50):
            await asyncio.sleep(0.05)
            s2 = (await asha.get(URL, params={"kind": "mf"})).json()
            if s2["wording"] != "pending":
                break
        assert s2["wording"] == "model"
        assert s2["headline"] == "Two equity funds, one of them in a Regular plan."
        assert len(fake.calls) == 2, "an advice sentence is regenerated once"
        assert fake.calls[0]["system"].startswith("You are FinLit AI. Write a SWOT summary of the user's MF portfolio.")
        assert not re.search(r"\bfolio", fake.calls[0]["system"], re.I), "no folio numbers reach the model"
        for q in "SWOT":
            for p in s2["points"][q]:
                assert w.advice_words(p["text"]) == [], p["text"]
                assert p["text"] == next(x["text"] for x in s["points"][q] if x["id"] == p["id"]), "the rejected sentence keeps the rules' wording"
    finally:
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
        ask_api._clients.pop("sk-swot", None)


# ------------------------------------------------------------------------------------------------------------------ FinLit AI

async def test_the_assistant_answers_the_swot_question_from_the_same_summary_and_declines_advice(app):  # noqa: F811
    asha = await signed_in(app, "asha@example.com", plan="silver")
    await add_fund(asha, BASE + 2)
    await add_fund(asha, BASE + 5)
    page = (await asha.get(URL, params={"kind": "mf"})).json()
    fake = FakeCreate(lambda p: "{}")
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-swot")
    ask_api._clients["sk-swot"] = fake
    try:
        r = await asha.post("/api/ask", json={"question": "Summarise my portfolio (SWOT)"})
        assert r.status_code == 200
        ev = events_of(r.text)
        text = "".join(d["text"] for e, d in ev if e == "text")
        done = next(d for e, d in ev if e == "done")
        assert "**Strengths**" in text and "**Weaknesses**" in text and "Worth reviewing first" in text
        assert page["points"]["W"][0]["text"] in text, "the same summary the portfolio page shows"
        assert done["disclaimer"].endswith("General information, not investment advice.") and "not a recommendation" in done["disclaimer"]
        assert done["pages"][0]["to"].startswith("/") and done.get("figures", "").startswith("Portfolio summary (SWOT) figures")
        assert fake.calls == [], "no model call for the summary itself"
        hist = [{"role": "user", "content": "Summarise my portfolio (SWOT)"}, {"role": "assistant", "content": text}]
        r = await asha.post("/api/ask", json={"question": "so which fund should I exit?", "history": hist})
        ev = events_of(r.text)
        t9 = "".join(d["text"] for e, d in ev if e == "text")
        assert t9.startswith("I can't make that choice between your funds or stocks for you") and "Compare" in t9
        assert any(p["to"] == "/funds/compare" for p in next(d for e, d in ev if e == "done")["pages"])
        assert fake.calls == []
        assert w.advice_words(t9) == []
    finally:
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
        ask_api._clients.pop("sk-swot", None)


async def test_a_pledge_dated_by_its_quarter_label_does_not_fail_the_summary(app):  # noqa: F811
    """Task #616 rework (11 Dec 2026): GET /api/me/portfolio-summary?kind=combined answered 500 on the live site. The ownership store dates a
    company's shareholding by its quarter label ("Sep 2026"); the pledge line read it as an ISO date and date.fromisoformat failed, for kind=eq and
    kind=combined, for any member holding a company with a high or rising pledge. The label is now the quarter's last day."""
    from finlit.swot.data import quarter_end_iso
    assert quarter_end_iso("Sep 2026") == "2026-09-30" and quarter_end_iso("2026-09-30") == "2026-09-30" and quarter_end_iso("Q4 FY26") == "2026-03-31"
    assert quarter_end_iso("not a date") is None and quarter_end_iso(None) is None
    assert w.day("Sep 2026") == "Sep 2026" and w.day("2026-09-30") == "30 Sep 2026"   # never raises on a date it cannot read
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ownership_insights (symbol, statement, as_of, rules_version, body) VALUES ('SWOTB', 'consolidated', 'Sep 2026', 't', $1) "
                           "ON CONFLICT (symbol, statement) DO UPDATE SET as_of = EXCLUDED.as_of, body = EXCLUDED.body",
                           json.dumps({"as_of": "Sep 2026", "facts": {"promoter_pledged_pct": 15.0}, "signals": []}))
    try:
        asha = await signed_in(app, "pledge616@example.com", plan="platinum")
        await add_fund(asha, BASE + 1)
        await put_stocks(asha, [("SWOTA", 10, 1200, "2024-01-10"), ("SWOTB", 30, 300, "2023-05-02"), ("SWOTC", 100, 80, "2022-03-01")])
        for kind in ("eq", "combined"):
            r = await asha.get(URL, params={"kind": kind})
            assert r.status_code == 200, (kind, r.text)
            assert r.json()["status"] == "ok"
        eq = (await asha.get(URL, params={"kind": "eq"})).json()
        assert "30 Sep 2026" in all_text(eq)                                   # the pledge line's date
        assert any(d["key"] == "ownership" for d in eq["dates"])              # the Shareholding date is no longer dropped
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ownership_insights WHERE symbol LIKE 'SWOT%'")
