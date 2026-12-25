"""Task #660 A1a (owner, 13 Dec 2026): "cache only the computed results (portfolio score, risk, overview) per member for 5 minutes, keyed to the holdings;
never store or cache quantities themselves. Clear it when holdings change."

POST /api/portfolio/score and the by-value part of POST /api/portfolio/risk were worked out from the start on every call (the only portfolio answers that
use quantities). They are now kept per member for 5 minutes; /page, /risk without quantities and /overview keep their shared caches by share names (and plan).
"""
import asyncio
import json as _json
import re
import threading
import time as _time

import pytest

from finlit.portfolio_page import api as pf_api
from finlit.portfolio_page import member_cache, risk_sizes
from test_auth import ORIGIN, app, login, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_diversification_calc import SAMPLE
from test_diversification_api import PRICES_MAX, _clock  # noqa: F401
from test_portfolio_page_api import seed

pytestmark = pytest.mark.integration
SCORE, RISK = "/api/portfolio/score", "/api/portfolio/risk"
QTY = [7319 + i for i in range(len(SAMPLE))]          # numbers that appear nowhere else, so a kept quantity would show


def _count(monkeypatch, mod, name):
    calls = {"n": 0}
    real = getattr(mod, name)

    def wrapped(*a, **k):
        calls["n"] += 1
        return real(*a, **k)
    monkeypatch.setattr(mod, name, wrapped)
    return calls


async def _kept(app_):
    """Every member-cache key and value now in Redis, as text."""
    r = app_.state.store.redis
    out = []
    async for k in r.scan_iter(match="pfmem:*"):
        k = k.decode() if isinstance(k, bytes) else k
        if k.startswith("pfmem:gen:") or k.endswith(":busy"):
            continue
        v = await r.get(k)
        out.append((k, (v.decode() if isinstance(v, bytes) else str(v)) if v is not None else "", await r.ttl(k)))
    return out


async def _risk_indices(app_):
    rows = [{"quote_date": r["d"], "close_price": r["c"]} for r in PRICES_MAX["__NIFTY"]["rows"]]
    for code, k in (("NIFMID150", 1.1), ("NIFSMA250", 1.25), ("NIFMIC250", 1.4)):
        await app_.state.store.redis.set(f"idx:px:{code}", _json.dumps({"t": _time.time(), "v": {"rows": [{**r, "close_price": r["close_price"] * k} for r in rows]}}))


async def test_score_is_kept_per_member_for_five_minutes_and_never_the_quantities(app, monkeypatch):  # noqa: F811
    await seed(app)
    work = _count(monkeypatch, pf_api, "_score_compute")
    gold = await signed_in(app, "a1a-g@example.com", plan="gold")
    body = {"items": [{"symbol": s, "qty": q} for s, q in zip(SAMPLE, QTY)], "risk": "low", "goal": "protect"}
    first = await gold.post(SCORE, json=body)
    assert first.status_code == 200 and work["n"] == 1
    again = await gold.post(SCORE, json=body)
    assert again.status_code == 200 and again.json() == first.json() and work["n"] == 1          # the second ask is read back, not worked out
    assert again.headers["cache-control"] == "private, no-store"
    kept = await _kept(app)
    assert len(kept) == 1 and 0 < kept[0][2] <= member_cache.TTL_SECONDS                          # 5 minutes at most
    # the key is pfmem:<kind>:<member id>:<generation>:<sha1 of the request>; the member id and the hash are random hex, so a quantity's digits can
    # appear inside them by chance (seen in CI 18 Dec 2026: member id 0c197331-...): they are taken out before the quantities are looked for
    key = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{40}", "<random>", kept[0][0])
    for q in QTY:
        assert str(q) not in key and str(q) not in kept[0][1]                              # no quantity in the key or the answer kept
    # another quantity, another choice: worked out again
    await gold.post(SCORE, json={**body, "items": [{**body["items"][0], "qty": 1}] + body["items"][1:]})
    await gold.post(SCORE, json={**body, "goal": "grow"})
    assert work["n"] == 3
    # another member with the very same holdings never reads this member's answer
    other = await signed_in(app, "a1a-g2@example.com", plan="gold")
    assert (await other.post(SCORE, json=body)).json() == first.json() and work["n"] == 4


async def test_saving_holdings_clears_the_member_answers(app, monkeypatch):  # noqa: F811
    await seed(app)
    work = _count(monkeypatch, pf_api, "_score_compute")
    gold = await signed_in(app, "a1a-clear@example.com", plan="gold")
    body = {"items": [{"symbol": s, "qty": q} for s, q in zip(SAMPLE, QTY)]}
    await gold.post(SCORE, json=body)
    await gold.post(SCORE, json=body)
    assert work["n"] == 1
    h = {"holdings": [{"id": "h1", "symbol": "TCS", "qty": 10, "price": 3500, "date": "2025-01-15"}]}
    assert (await gold.put("/api/me/portfolio", json=h)).status_code == 200                      # the holdings change ...
    await gold.post(SCORE, json=body)
    assert work["n"] == 2                                                                         # ... so the kept answer is not read again
    await gold.post(SCORE, json=body)
    assert work["n"] == 2
    assert (await gold.post("/api/me/portfolio/clear")).status_code == 200                       # Clear portfolio and Undo clear it too
    await gold.post(SCORE, json=body)
    assert work["n"] == 3
    assert (await gold.post("/api/me/portfolio/undo-clear")).status_code == 200
    await gold.post(SCORE, json=body)
    assert work["n"] == 4


async def test_risk_by_value_is_kept_per_member_and_the_names_only_answer_is_unchanged(app, monkeypatch):  # noqa: F811
    await seed(app)
    await _risk_indices(app)
    work = _count(monkeypatch, risk_sizes, "build")
    silver = await signed_in(app, "a1a-r@example.com", plan="silver")
    body = {"symbols": list(SAMPLE), "qty": QTY}
    first = (await silver.post(RISK, json=body)).json()
    assert first["byValue"]["basis"] == "value"
    n = work["n"]
    assert (await silver.post(RISK, json=body)).json() == first and work["n"] == n                # read back
    names = (await silver.post(RISK, json={"symbols": list(SAMPLE)})).json()                       # names only: the shared cache, no member key
    assert "byValue" not in names
    kept = await _kept(app)
    assert len(kept) == 1 and kept[0][0].startswith("pfmem:risk:")
    # the key is pfmem:<kind>:<member id>:<generation>:<sha1 of the request>; the member id and the hash are random hex, so a quantity's digits can
    # appear inside them by chance (seen in CI 18 Dec 2026: member id 0c197331-...): they are taken out before the quantities are looked for
    key = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{40}", "<random>", kept[0][0])
    for q in QTY:
        assert str(q) not in key and str(q) not in kept[0][1]


async def test_a_plan_change_or_no_redis_never_serves_a_kept_answer(app, monkeypatch):  # noqa: F811
    await seed(app)
    work = _count(monkeypatch, pf_api, "_score_compute")
    gold = await signed_in(app, "a1a-p@example.com", plan="gold")
    body = {"items": [{"symbol": s, "qty": q} for s, q in zip(SAMPLE, QTY)]}
    await gold.post(SCORE, json=body)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'silver' WHERE lower(email) = 'a1a-p@example.com'")
    again = new_client(app)                                                                       # the plan is read at sign-in
    lr = await login(again, "a1a-p@example.com")
    again.headers.update({**ORIGIN, "X-CSRF-Token": lr.json()["csrf"]})
    r = (await again.post(SCORE, json=body)).json()
    assert r["locked"] is True and work["n"] == 1                                                 # Silver sees the lock, never the kept Gold answer
    k_gold = await member_cache.key_for(app.state.store.redis, "k", "score", "u", "gold", "w", b"{}")
    assert k_gold != await member_cache.key_for(app.state.store.redis, "k", "score", "u", "all", "w", b"{}")   # the plan is in the key

    class Down:
        async def get(self, *_a, **_k):
            raise ConnectionError("down")

        async def set(self, *_a, **_k):
            raise ConnectionError("down")
    assert await member_cache.key_for(Down(), "k", "score", "u", "gold", "w", b"{}") is None
    assert await member_cache.read(Down(), "x") is None
    await member_cache.keep(Down(), "x", b"{}")
    await member_cache.holdings_changed(Down(), "u")


async def test_a_kept_answer_comes_back_within_a_second_and_an_old_one_is_refreshed_behind_it(app, monkeypatch):  # noqa: F811
    """01_WHY_STILL_OPEN A1a: "answer from the cache within 1 s and refresh in the background"."""
    await seed(app)
    work, real, refresh_may_end = {"n": 0}, pf_api._score_compute, threading.Event()

    def counted(*a, **k):                 # runs in a worker thread (asyncio.to_thread); the refresh (the second piece of work) is held open
        work["n"] += 1
        if work["n"] > 1:
            assert refresh_may_end.wait(120), "the refresh was never let go"
        return real(*a, **k)
    monkeypatch.setattr(pf_api, "_score_compute", counted)
    gold = await signed_in(app, "a1a-fast@example.com", plan="gold")
    body = {"items": [{"symbol": s, "qty": q} for s, q in zip(SAMPLE, QTY)]}
    first = (await gold.post(SCORE, json=body)).json()
    # "within 1 s" is what the cache gives: no work at all on a kept answer (before: a wall-clock check of under 1 s next to the same count)
    again = await gold.post(SCORE, json=body)
    assert again.json() == first and work["n"] == 1
    key = (await _kept(app))[0][0]
    await app.state.store.redis.expire(key, member_cache.TTL_SECONDS - member_cache.FRESH_SECONDS - 30)   # the kept answer is now 2.5 minutes old
    old = await asyncio.wait_for(gold.post(SCORE, json=body), 120)
    assert old.json() == first                                                         # still sent at once: while the refresh is held open ...
    refresh_may_end.set()
    await asyncio.gather(*list(member_cache._running))
    assert work["n"] == 2                                                              # ... and worked out again behind it, once
    assert await app.state.store.redis.ttl(key) > member_cache.TTL_SECONDS - 10        # kept for another 5 minutes
    await gold.post(SCORE, json=body)
    await asyncio.gather(*list(member_cache._running))
    assert work["n"] == 2                                                              # a fresh answer is not refreshed

