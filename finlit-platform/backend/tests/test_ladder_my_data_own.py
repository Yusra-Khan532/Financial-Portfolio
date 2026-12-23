"""OWN-AI B10 (the coordinator's go, 23 Dec 2026): with no model, "how is my portfolio doing" and "what is on my watchlist" read the member's own
lists AS THE MEMBER. One member never sees another's; a plan without the Equity portfolio gets the plan's line as the honest reply, never
counted; the answer is never cached (each ask reads afresh) and describes, never advises."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

PORT = "How is my portfolio doing today?"


def held(sym, qty, price, chg, name=None, day="2026-12-22"):
    return {"symbol": sym, "quantity": qty, "figures": {"status": "ready", "name": name or sym, "price": price, "changePct": chg, "priceAsOf": day}}


# ------------------------------------------------------------------------------------------------ pure
@pytest.mark.parametrize("q, kind", [(PORT, "portfolio"), ("Show my portfolio", "portfolio"), ("What do I hold?", "portfolio"),
                                     ("What is on my watchlist?", "watchlist"), ("List my watchlists", "watchlist")])
def test_a_question_about_the_members_own_list_reads_it(q, kind):
    assert ladder.my_ask(q) == kind


@pytest.mark.parametrize("q", ["Is my portfolio good?", "Am I over-concentrated if one stock is 30% of my portfolio?",        # verdict, PRT-07
                               "What is the Sharpe, Sortino and maximum drawdown of my portfolio?", "What is my portfolio beta?",  # PRT-11: risk
                               "How would my portfolio have done in 2008 and 2020?", "What happens to my shares if the company delists?",
                               "What does the bonus issue or stock split mean for my holding?", "Which of my holdings depend on US sales?",
                               "How much of my money should be in equity at age 30, 45 and 60?", "What is TCS's P/E?"])
def test_a_hypothetical_advice_a_verdict_or_another_rungs_measure_does_not(q):
    assert ladder.my_ask(q) is None


def test_the_holdings_largest_first_with_price_move_date_and_share_of_value_never_a_verdict():
    data = {"holdings": [held("TCS", 10, 3500.0, -0.8, "Tata Consultancy Services"), held("ITC", 100, 450.0, 1.25, "ITC")]}
    got = ladder.my_lines("portfolio", data, plan="gold")
    assert ladder.my_lines("portfolio", data, plan="equity")[1:] == got[1:]
    assert got[0].startswith("- Your Equity portfolio on FinLit holds 2 companies, worth ₹80,000.00 at FinLit's latest prices")
    assert got[1:] == ["- ITC (ITC): 100 shares, price ₹450.00, +1.25% on the day (as of 2026-12-22), 56.2% of the portfolio's value.",
                       "- Tata Consultancy Services (TCS): 10 shares, price ₹3,500.00, -0.80% on the day (as of 2026-12-22), 43.8% of the portfolio's value."]
    assert not any(w in " ".join(got).lower() for w in ("buy", "sell", "should", "good", "bad"))
    names = ladder.my_lines("portfolio", {"holdings": [held("TCS", None, 3500.0, -0.8)]}, plan="combined")
    assert "quantities are not saved" in names[0] and names[1] == "- TCS (TCS): no quantity saved, price ₹3,500.00, -0.80% on the day (as of 2026-12-22)."


def test_empty_a_plan_without_it_and_a_failed_read_are_each_said_so():
    assert ladder.my_lines("portfolio", {"holdings": []}, plan="platinum")[0].startswith("- Your Equity portfolio on FinLit holds no shares yet")
    for plan in ("free", "mfetf"):                     # the plans the "shares you own" area is not part of (auth.entitlements.AREAS)
        assert ladder.my_lines("portfolio", {"holdings": []}, plan=plan) == [ladder.MY_PLAN_LINE]
        assert ladder.my_lines("watchlist", {"lists": []}, plan=plan) == [ladder.MY_PLAN_LINE]
    assert ladder.my_lines("portfolio", {"holdings": []}, plan="free", admin=True)[0].startswith("- Your Equity portfolio on FinLit holds no")
    assert ladder.MY_PLAN_LINE.startswith("- Your Equity portfolio and watchlists on FinLit are part of the Equity Portfolio, combined, Gold and "
                                          "Platinum plans")          # the gate's own words (auth.routes.need_area)
    assert ladder.my_lines("portfolio", None, "This is part of the Equity Portfolio, combined, Gold and Platinum plans. It is not included in this "
                           "member's plan.") == [ladder.MY_PLAN_LINE]
    assert ladder.my_lines("watchlist", None, "Your saved lists could not be loaded right now.")[0].startswith("- FinLit could not read your watchlists")
    assert ladder.my_lines("watchlist", {"lists": []})[0].startswith("- Your watchlists on FinLit hold no companies yet")
    wl = {"lists": [{"name": "Banks", "symbols": ["HDFCBANK"], "companies": [{"code": "HDFCBANK", "symbol": "HDFCBANK", "name": "HDFC Bank"}]}]}
    assert ladder.my_lines("watchlist", wl) == ["- Your watchlists on FinLit, as you saved them (finlitventures.com/watchlist):", "- Banks: HDFC Bank (HDFCBANK)."]


# ------------------------------------------------------------------------------------------------ the whole route, as members
def text_of(ev):
    return "".join(d["text"] for e, d in ev if e == "text")


@pg
async def test_each_member_reads_only_their_own_portfolio_and_a_free_member_gets_the_plan_line_uncounted(app, ingested):  # noqa: F811
    a = await signed_in(app, "my-a@example.com", plan="equity")
    b = await signed_in(app, "my-b@example.com", plan="gold")
    assert (await a.put("/api/me/portfolio", json={"holdings": [{"id": "h1", "symbol": "RELIANCE", "qty": 10, "price": 1200, "date": "2025-01-15", "owned": True}]})).status_code == 200
    assert (await b.put("/api/me/portfolio", json={"holdings": [{"id": "h1", "symbol": "TCS", "qty": 5, "price": 3000, "date": "2025-01-15", "owned": True}]})).status_code == 200
    ra, eva = await ask(a, PORT)
    rb, evb = await ask(b, PORT)
    assert ra.status_code == 200 and rb.status_code == 200
    ta, tb = text_of(eva), text_of(evb)
    assert "(RELIANCE)" in ta and "TCS" not in ta, ta[:1500]                     # member A never sees member B's holdings
    assert "(TCS)" in tb and "RELIANCE" not in tb, tb[:1500]                     # nor B A's
    assert "get_my_portfolio" in eva[-1][1]["sources"]                           # marked personal (ask/api.py: never cached)
    _, again = await ask(a, PORT)
    assert again[0][1]["cached"] is False
    # nothing of the answer is kept: no Redis value holds its holding line, and the question memory holds nothing for the member
    line = next((x for x in ta.splitlines() if "(RELIANCE): 10 shares, price ₹" in x), "")   # the quantity the member typed (owned)
    assert line, ta[:1500]
    redis = app.state.store.redis
    async for k in redis.scan_iter(count=500):
        if await redis.type(k) in (b"string", "string"):
            v = await redis.get(k)
            assert line[2:40].encode() not in (v if isinstance(v, bytes) else str(v or "").encode()), k
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM ai_question_memory m JOIN users u ON u.id = m.user_id WHERE lower(u.email) = $1",
                                   "my-a@example.com") == 0
    for plan in ("free", "mfetf"):                     # plans without the Equity portfolio: the plan's line as the honest reply, never counted
        m = await signed_in(app, f"my-{plan}@example.com", plan=plan)
        rf, evf = await ask(m, PORT)
        tf = text_of(evf)
        assert rf.status_code == 200 and tf.count(ladder.MY_PLAN_LINE[2:]) == 1, (plan, tf[:1500])
        assert evf[-1][1]["fallback"] == "have" and evf[-1][1]["counted"] is False, (plan, tf[:1500])


@pg
async def test_a_member_reads_only_their_own_watchlist(app, ingested):  # noqa: F811
    a = await signed_in(app, "wl-a@example.com", plan="combined")
    b = await signed_in(app, "wl-b@example.com", plan="gold")
    assert (await a.put("/api/me/watchlist", json={"lists": [{"id": "l1", "name": "Energy", "symbols": ["RELIANCE"]}], "meta": {}})).status_code == 200
    assert (await b.put("/api/me/watchlist", json={"lists": [{"id": "l1", "name": "IT", "symbols": ["TCS"]}], "meta": {}})).status_code == 200
    _, eva = await ask(a, "What is on my watchlist?")
    _, evb = await ask(b, "What is on my watchlist?")
    ta, tb = text_of(eva), text_of(evb)
    assert "- Energy: " in ta and "RELIANCE" in ta and "TCS" not in ta, ta[:1500]
    assert "- IT: " in tb and "TCS" in tb and "RELIANCE" not in tb, tb[:1500]
