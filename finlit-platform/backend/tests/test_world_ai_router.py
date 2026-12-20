"""Global Desk Part 23 (docs/WORLD.md): the free-quota AI router (finlit/ai/). No real provider is ever called: every answer comes from an
httpx.MockTransport keyed by host, and every request is recorded so a test can say which providers were asked.

The proofs the plan asks for:
  * exhaust a provider and the call continues on the next one (test_exhausting_a_provider_moves_the_call_to_the_next, ..._a_429_...);
  * force every provider to fail and the facts-only result comes back (test_every_provider_failing_gives_the_facts_only_result);
  * member-data calls never reach a public-only provider (test_member_data_never_reaches_a_public_only_provider);
  * the reserve holds (test_the_morning_reserve_holds_until_the_brief_has_run);
  * the reset clocks are right around midnight Pacific and 05:30 IST (test_reset_clocks_around_midnight_pacific_and_0530_ist,
    test_counters_turn_over_with_each_providers_own_day).
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from finlit import jsonx
import pytest

from finlit.ai import canary, providers, quota, validators
from finlit.ai.clients import Prompt, QuotaError, classify
from finlit.ai.quota import IST, Quota, day_start, header_state, next_reset, provider_day, reserve_held
from finlit.ai.router import AI_LABEL, FACTS_ONLY_NOTE, Router, brief_done, card
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import _mfa_admin

MIGRATION = Path(__file__).parents[1] / "finlit" / "migrations" / "185_ai_router.sql"
ENV = {"GROQ_API_KEY": "test-key", "WORLD_GEMINI_API_KEY": "test-key", "CLOUDFLARE_AI_TOKEN": "test-key", "CLOUDFLARE_ACCOUNT_ID": "acct123",
       "SAMBANOVA_API_KEY": "test-key", "OPENROUTER_API_KEY": "test-key"}
HOST = {"groq": "api.groq.com", "gemini": "generativelanguage.googleapis.com", "workers-ai": "api.cloudflare.com", "sambanova": "api.sambanova.ai",
        "openrouter": "openrouter.ai", "anthropic": "api.anthropic.com"}
# 7 Dec 2026, 07:00 IST: before the brief has run, inside every provider's day
MORNING = datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc)


class FakeRedis:
    def __init__(self):
        self.d, self.h = {}, {}

    async def get(self, k):
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        self.d[k] = v if isinstance(v, (bytes, str)) else str(v)

    async def incr(self, k):
        self.d[k] = str(int(self.d.get(k, 0)) + 1)
        return int(self.d[k])

    async def decr(self, k):
        self.d[k] = str(int(self.d.get(k, 0)) - 1)
        return int(self.d[k])

    async def expire(self, k, s):
        return True

    async def hincrby(self, k, f, n):
        self.h.setdefault(k, {})
        self.h[k][f] = self.h[k].get(f, 0) + n

    async def hgetall(self, k):
        return dict(self.h.get(k, {}))

    async def delete(self, *ks):
        for k in ks:
            self.d.pop(k, None)


class FakeStore:
    def __init__(self):
        self.redis, self.pool = FakeRedis(), None


def row(id, provider, **kw):
    return {"id": id, "provider": provider, "label": id, "model_id": kw.pop("model_id", "test-model"), "daily_cap": 0, "minute_cap": 0,
            "reset_clock": "utc-midnight", "data_class": "public", "priorities": {"card": 1}, "enabled": True, "note": "", "demoted": False,
            "demoted_reason": "", "canary_score": None, "canary_prev": None, **kw}


def chain():
    """Three card providers in order: Groq, then Gemini, then OpenRouter."""
    return [row("groq", "groq", data_class="member", priorities={"card": 1, "ask": 1}),
            row("gemini-light", "gemini", reset_clock="pacific-midnight", priorities={"card": 2, "ask": 2}),
            row("openrouter", "openrouter", priorities={"card": 3, "ask": 3})]


class R(Router):
    def __init__(self, rows, **kw):
        super().__init__(kw.pop("store", None) or FakeStore(), env=kw.pop("env", ENV), **kw)
        self._rows = rows

    async def rows(self):
        return self._rows


GOOD = {"summary": "Brent crude rose 3.1% to $78.40 a barrel.", "direction": "up", "entities": ["cmd:brent"]}
ADVICE = {"summary": "Brent rose 3.1%; investors should buy oil stocks now.", "direction": "up", "entities": ["cmd:brent"]}
SPEC = dict(candidates=["cmd:brent", "co:ONGC"], facts={"move": 3.1, "price": 78.40}, expect={"direction": "up"},
            schema={"type": "object", "required": ["summary", "direction", "entities"], "properties": {"summary": {"type": "string", "maxLength": 300}}})
PROMPT = Prompt(system="Describe the story as JSON.", user="Brent crude rises 3.1% to $78.40 a barrel")


def answer(host, payload):
    text = payload if isinstance(payload, str) else jsonx.dumps(payload).decode()
    if host == HOST["gemini"]:
        return {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    if host == HOST["anthropic"]:
        return {"content": [{"type": "text", "text": text}]}
    return {"choices": [{"message": {"content": text}}]}


def http(plan, seen):
    """plan[host] is a payload (the model's JSON), an int status, (status, body, headers), or a callable(request) -> one of those."""
    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        p = plan.get(req.url.host, 404)
        p = p(req) if callable(p) else p
        if isinstance(p, int):
            return httpx.Response(p, json={"error": {"message": "server error"}})
        if isinstance(p, tuple):
            status, body, *hdr = p
            return httpx.Response(status, json=body, headers=hdr[0] if hdr else {})
        return httpx.Response(200, json=answer(req.url.host, p))
    return httpx.AsyncClient(transport=httpx.MockTransport(handle))


def hosts(seen):
    return [r.url.host for r in seen]


def spec():
    return validators.Spec(**SPEC)


# ------------------------------------------------------------------------------------------------ the reset clocks
def test_reset_clocks_around_midnight_pacific_and_0530_ist():
    utc = timezone.utc
    # Gemini, winter (PST, UTC-8): the day turns over at 08:00 UTC, which is 13:30 IST
    before, at = datetime(2026, 12, 7, 7, 59, 59, tzinfo=utc), datetime(2026, 12, 7, 8, 0, tzinfo=utc)
    assert provider_day("pacific-midnight", before).isoformat() == "2026-12-06" and provider_day("pacific-midnight", at).isoformat() == "2026-12-07"
    assert before.astimezone(IST).strftime("%H:%M:%S") == "13:29:59" and at.astimezone(IST).strftime("%H:%M") == "13:30"
    assert next_reset("pacific-midnight", before) == at and next_reset("pacific-midnight", at) == datetime(2026, 12, 8, 8, 0, tzinfo=utc)
    assert day_start("pacific-midnight", before) == datetime(2026, 12, 6, 8, 0, tzinfo=utc)
    # Gemini, summer (PDT, UTC-7): 07:00 UTC, which is 12:30 IST
    s0, s1 = datetime(2026, 7, 1, 6, 59, 59, tzinfo=utc), datetime(2026, 7, 1, 7, 0, tzinfo=utc)
    assert provider_day("pacific-midnight", s0).isoformat() == "2026-06-30" and provider_day("pacific-midnight", s1).isoformat() == "2026-07-01"
    assert next_reset("pacific-midnight", s0).astimezone(IST).strftime("%H:%M") == "12:30"
    # across the US clock change (8 Mar 2026): the midnight before is PST, the one after is PDT
    assert next_reset("pacific-midnight", datetime(2026, 3, 7, 12, 0, tzinfo=utc)) == datetime(2026, 3, 8, 8, 0, tzinfo=utc)
    assert next_reset("pacific-midnight", datetime(2026, 3, 8, 12, 0, tzinfo=utc)) == datetime(2026, 3, 9, 7, 0, tzinfo=utc)
    # Workers AI: 00:00 UTC, which is 05:30 IST
    w0, w1 = datetime(2026, 12, 6, 23, 59, 59, tzinfo=utc), datetime(2026, 12, 7, 0, 0, tzinfo=utc)
    assert w0.astimezone(IST).strftime("%d %H:%M:%S") == "07 05:29:59"
    assert provider_day("utc-midnight", w0).isoformat() == "2026-12-06" and provider_day("utc-midnight", w1).isoformat() == "2026-12-07"
    assert next_reset("utc-midnight", w0) == w1 and next_reset("utc-midnight", w0).astimezone(IST).strftime("%H:%M") == "05:30"
    # FinLit's own day, and header-reported providers counted per UTC day
    assert provider_day("ist-midnight", datetime(2026, 12, 6, 18, 29, tzinfo=utc)).isoformat() == "2026-12-06"
    assert provider_day("ist-midnight", datetime(2026, 12, 6, 18, 30, tzinfo=utc)).isoformat() == "2026-12-07"
    assert provider_day("headers", w0).isoformat() == "2026-12-06"
    assert set(providers.CLOCKS) == {"pacific-midnight", "utc-midnight", "ist-midnight", "headers"}


async def briefed_store(at=datetime(2026, 12, 7, 2, 20, tzinfo=timezone.utc)):
    """A fake store whose Redis says the morning brief ran at `at` (07:50 IST on 7 Dec by default)."""
    st = FakeStore()
    await Quota(st.redis).mark_brief(at)
    return st


@pytest.mark.asyncio
async def test_counters_turn_over_with_each_providers_own_day():
    rows = [row("gemini-light", "gemini", reset_clock="pacific-midnight", daily_cap=5), row("workers-ai", "workers-ai", daily_cap=5, priorities={"card": 2})]
    seen, clock = [], {"t": datetime(2026, 12, 7, 7, 55, tzinfo=timezone.utc)}           # 13:25 IST: Gemini's day of 6 Dec, Workers' of 7 Dec
    r = R(rows, store=await briefed_store(), http=http({HOST["gemini"]: GOOD, HOST["workers-ai"]: GOOD}, seen), now=lambda: clock["t"])

    async def run(n):
        return [(await r.call("card", PROMPT, spec())).provider for _ in range(n)]
    assert await run(11) == ["gemini-light"] * 5 + ["workers-ai"] * 5 + [None]        # both days spent (the brief ran in both, so no reserve)
    clock["t"] = datetime(2026, 12, 7, 8, 0, tzinfo=timezone.utc)                         # 13:30 IST: Gemini's new day; Workers' day goes on
    assert await run(5) == ["gemini-light"] * 4 + [None]                                  # its new day holds 1 of 5 for tomorrow's brief
    last = await r.call("card", PROMPT, spec())
    assert last.tried[0]["outcome"] == "reserve" and last.tried[1]["outcome"] == "exhausted"
    clock["t"] = datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc)                         # 05:30 IST on 8 Dec: Workers' new day
    assert (await r.call("card", PROMPT, spec())).provider == "workers-ai"


# ------------------------------------------------------------------------------------------------ next provider on a quota error
@pytest.mark.asyncio
async def test_exhausting_a_provider_moves_the_call_to_the_next():
    rows = chain()
    rows[0]["daily_cap"] = 3
    seen = []
    r = R(rows, store=await briefed_store(), http=http({HOST["groq"]: GOOD, HOST["gemini"]: GOOD}, seen),
          now=lambda: datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc))
    got = [await r.call("card", PROMPT, spec()) for _ in range(5)]
    assert [g.provider for g in got] == ["groq", "groq", "groq", "gemini-light", "gemini-light"]
    assert all(g.ok and not g.facts_only and g.label == AI_LABEL for g in got)
    assert got[3].tried[0] == {"provider": "groq", "outcome": "exhausted", "detail": got[3].tried[0]["detail"]}
    assert "All 3 calls of the day used" in got[3].tried[0]["detail"]
    assert hosts(seen).count(HOST["groq"]) == 3                       # the exhausted provider is not asked again
    u = await r.quota.usage(rows[0], datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc), None)
    assert u["used"] == 3 and u["left"] == 0 and u["outcomes"]["ok"] == 3


@pytest.mark.asyncio
async def test_a_429_moves_the_call_on_and_is_never_retried_on_the_same_provider():
    rows = chain()
    seen = []
    day429 = (429, {"error": {"message": "Rate limit reached for model on requests per day (RPD): Limit 1000, Used 1000"}}, {"retry-after": "120"})
    r = R(rows, http=http({HOST["groq"]: day429, HOST["gemini"]: GOOD}, seen), now=lambda: MORNING)
    first = await r.call("card", PROMPT, spec())
    assert first.provider == "gemini-light" and first.tried[0]["outcome"] == "quota" and "requests per day" in first.tried[0]["detail"]
    assert hosts(seen) == [HOST["groq"], HOST["gemini"]]               # one request to Groq: no retry
    second = await r.call("card", PROMPT, spec())
    assert second.provider == "gemini-light" and second.tried[0]["outcome"] == "exhausted"
    assert hosts(seen).count(HOST["groq"]) == 1                       # its day is marked spent until its reset
    # a per-minute 429 only rests the provider for Retry-After seconds
    rows2, seen2 = chain(), []
    r2 = R(rows2, http=http({HOST["groq"]: (429, {"error": {"message": "Rate limit reached: requests per minute"}}, {"retry-after": "30"}),
                              HOST["gemini"]: GOOD}, seen2), now=lambda: MORNING)
    assert (await r2.call("card", PROMPT, spec())).provider == "gemini-light"
    assert (await r2.call("card", PROMPT, spec())).tried[0]["outcome"] == "resting"
    assert r2.quota.redis.d.get(f"ai:x:groq:{MORNING.date().isoformat()}") is None


def test_quota_errors_are_told_apart_and_geminis_quota_value_is_read():
    gem = {"error": {"code": 429, "message": "You exceeded your current quota.", "status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                                                                                  "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier", "quotaValue": "500"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "33s"}]}}
    e = classify(429, {}, jsonx.dumps(gem).decode())
    assert isinstance(e, QuotaError) and e.daily and e.quota_value == 500 and e.retry_after == 33.0 and "500" in e.detail
    per_min = {"error": {"code": 429, "message": "Quota exceeded", "details": [{"violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "quotaValue": "15"}]}]}}
    m = classify(429, {"retry-after": "20"}, jsonx.dumps(per_min).decode())
    assert isinstance(m, QuotaError) and not m.daily and m.quota_value == 15 and m.retry_after == 20.0
    assert isinstance(classify(403, {}, '{"error": {"message": "Daily neurons quota exceeded"}}'), QuotaError)
    assert isinstance(classify(402, {}, '{"error": {"message": "Insufficient credits"}}'), QuotaError)
    other = classify(500, {}, '{"error": {"message": "internal"}}')
    assert not isinstance(other, QuotaError) and other.status == 500
    assert not isinstance(classify(400, {}, '{"error": {"message": "bad model"}}'), QuotaError)


# ------------------------------------------------------------------------------------------------ the floor
@pytest.mark.asyncio
async def test_every_provider_failing_gives_the_facts_only_result():
    rows = chain() + [row("workers-ai", "workers-ai", priorities={"card": 4}), row("sambanova", "sambanova", priorities={"card": 5})]
    seen = []
    plan = {HOST["groq"]: 500, HOST["gemini"]: (429, {"error": {"message": "quota"}}), HOST["openrouter"]: 503,
            HOST["workers-ai"]: (403, {"errors": [{"message": "daily neurons limit"}]}), HOST["sambanova"]: lambda req: (_ for _ in ()).throw(httpx.ConnectError("down"))}
    r = R(rows, http=http(plan, seen), now=lambda: MORNING)
    facts = {"move_pct": 3.1, "price": 78.4}
    res = await r.call("card", PROMPT, spec(), facts=facts)
    assert res.facts_only and not res.ok and res.data is None and res.text is None and res.provider is None
    assert res.label == FACTS_ONLY_NOTE == "Summary unavailable right now; the facts below are complete"
    assert res.facts == facts
    assert [t["outcome"] for t in res.tried] == ["error", "quota", "error", "quota", "error"]
    assert len(seen) == 5 and res.to_dict()["factsOnly"] is True


@pytest.mark.asyncio
async def test_a_failed_check_retries_once_on_the_next_provider_then_facts_only():
    rows = chain()
    seen = []
    r = R(rows, http=http({HOST["groq"]: ADVICE, HOST["gemini"]: {**GOOD, "entities": ["co:TCS"]}, HOST["openrouter"]: GOOD}, seen), now=lambda: MORNING)
    res = await r.call("card", PROMPT, spec())
    assert res.facts_only and [t["outcome"] for t in res.tried] == ["invalid", "invalid"]
    assert HOST["openrouter"] not in hosts(seen)                       # one retry only
    assert any("wording" in p and "should buy" in p for p in res.problems) and any("co:TCS" in p for p in res.problems)
    # one failure, then a pass on the next provider
    seen2 = []
    r2 = R(chain(), http=http({HOST["groq"]: "not json at all", HOST["gemini"]: GOOD}, seen2), now=lambda: MORNING)
    ok = await r2.call("card", PROMPT, spec())
    assert ok.ok and ok.provider == "gemini-light" and ok.data == GOOD and ok.tried[0]["outcome"] == "invalid"


# ------------------------------------------------------------------------------------------------ the data rule
@pytest.mark.asyncio
async def test_member_data_never_reaches_a_public_only_provider():
    rows = chain()
    rows[1]["data_class"] = "member"        # even a row wrongly marked for member data: the Gemini kind may never receive it
    rows[1]["priorities"] = {"card": 1, "ask": 1}
    rows[0]["priorities"] = {"card": 2, "ask": 2}
    seen = []
    plan = {HOST["groq"]: 500, HOST["gemini"]: GOOD, HOST["openrouter"]: GOOD}
    r = R(rows, http=http(plan, seen), now=lambda: MORNING)
    for res in (await r.call("ask", PROMPT, spec()), await r.call("card", PROMPT, spec(), member_data=True)):
        assert res.facts_only
        assert [(t["provider"], t["outcome"]) for t in res.tried] == [("gemini-light", "public-only"), ("groq", "error"), ("openrouter", "public-only")]
    assert set(hosts(seen)) == {HOST["groq"]}
    # the same call without member text may use them
    assert (await r.call("card", PROMPT, spec())).provider == "gemini-light"
    # and the Console cannot mark a public-only kind for member data
    for kind in ("gemini", "openrouter", "workers-ai", "sambanova"):
        assert providers.edit_problems({"provider": kind}, {"dataClass": "member"}), kind
    assert providers.edit_problems({"provider": "groq"}, {"dataClass": "member"}) == []
    assert providers.member_allowed({"provider": "groq", "data_class": "member"}) and not providers.member_allowed({"provider": "groq", "data_class": "public"})
    assert not providers.member_allowed({"provider": "gemini", "data_class": "member"})


# ------------------------------------------------------------------------------------------------ the reserve
def test_the_reserve_is_held_in_each_providers_day_until_the_brief():
    ist = lambda d, h, m: datetime(2026, 12, d, h, m, tzinfo=IST)     # noqa: E731
    brief = ist(7, 7, 50).astimezone(timezone.utc)
    # Gemini: its day of 7 Dec starts at 13:30 IST on 7 Dec, so the brief of 7 Dec 07:50 is in the day before; the next is 8 Dec 07:50
    assert reserve_held("pacific-midnight", ist(7, 14, 0), brief) and reserve_held("pacific-midnight", ist(8, 7, 0), brief)
    assert not reserve_held("pacific-midnight", ist(8, 8, 0), ist(8, 7, 50))           # the brief ran inside the day
    assert not reserve_held("pacific-midnight", ist(7, 12, 0), brief)                  # same day as the brief
    # Workers AI: day from 05:30 IST; held until the brief, or until 09:00 IST if no brief ran
    assert reserve_held("utc-midnight", ist(7, 6, 0), None) and reserve_held("utc-midnight", ist(7, 8, 59), None)
    assert not reserve_held("utc-midnight", ist(7, 9, 0), None) and not reserve_held("utc-midnight", ist(7, 7, 55), brief)
    assert quota.reserve_of(500) == 100 and quota.reserve_of(20) == 4 and quota.reserve_of(1) == 1 and quota.reserve_of(0) == 0


@pytest.mark.asyncio
async def test_the_morning_reserve_holds_until_the_brief_has_run():
    rows = [row("workers-ai", "workers-ai", daily_cap=10, priorities={"card": 1, "brief": 1})]
    seen, t = [], datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc)                    # 07:00 IST, no brief yet
    r = R(rows, http=http({HOST["workers-ai"]: GOOD}, seen), now=lambda: t)
    got = [await r.call("card", PROMPT, spec()) for _ in range(9)]
    assert [g.ok for g in got] == [True] * 8 + [False]
    assert got[8].tried == [{"provider": "workers-ai", "outcome": "reserve", "detail": "8 of 10 used; the last 2 are held for the morning brief"}]
    assert len(seen) == 8
    assert (await r.call("brief", PROMPT, spec())).ok                                   # the brief may use the reserve
    await brief_done(r.store, now=t + timedelta(minutes=5))
    assert (await r.call("card", PROMPT, spec())).ok                                    # released once the brief has run
    assert not (await r.call("card", PROMPT, spec())).ok                                # 10 of 10
    u = await r.quota.usage(rows[0], t, await r.quota.brief_last())
    assert u["used"] == 10 and u["left"] == 0 and not u["reserveHeld"]


@pytest.mark.asyncio
async def test_the_minute_cap_and_the_headers_a_provider_sends():
    rows = [row("groq", "groq", reset_clock="headers", minute_cap=2, priorities={"card": 1}), row("sambanova", "sambanova", priorities={"card": 2})]
    seen, t = [], MORNING
    left = {"n": 5}

    def groq(req):
        left["n"] -= 1
        return 200, answer(HOST["groq"], GOOD), {"x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": str(max(0, left["n"])),
                                                 "x-ratelimit-reset-requests": "2m59.56s"}
    r = R(rows, http=http({HOST["groq"]: groq, HOST["sambanova"]: GOOD}, seen), now=lambda: t)
    assert [(await r.call("card", PROMPT, spec())).provider for _ in range(3)] == ["groq", "groq", "sambanova"]
    assert (await r.call("card", PROMPT, spec())).tried[0]["outcome"] == "minute"
    t = MORNING + timedelta(minutes=1)
    left["n"] = 1
    assert (await r.call("card", PROMPT, spec())).provider == "groq"                   # the header now says 0 left
    res = await r.call("card", PROMPT, spec())
    assert res.provider == "sambanova" and res.tried[0]["outcome"] == "exhausted" and "no calls left" in res.tried[0]["detail"]
    st = header_state({"x-ratelimit-remaining-requests-day": "12", "x-ratelimit-limit-requests-day": "20", "x-ratelimit-reset-requests-day": "1765152000"}, MORNING)
    assert st["remaining"] == 12 and st["limit"] == 20 and st["resetAt"].startswith("2025-12-08")
    assert header_state({"x-ratelimit-remaining": "3", "x-ratelimit-reset": "1765152000000"}, MORNING)["remaining"] == 3
    assert header_state({}, MORNING) is None


@pytest.mark.asyncio
async def test_rows_that_cannot_be_called_are_passed_over_with_the_reason():
    rows = [row("off", "groq", enabled=False), row("nokey", "openrouter", priorities={"card": 2}), row("nomodel", "sambanova", model_id="", priorities={"card": 3}),
            row("bedrock", "bedrock", priorities={"card": 4}), row("demoted", "groq", demoted=True, priorities={"card": 0}),
            row("w", "workers-ai", priorities={"card": 5})]
    seen = []
    env = {k: v for k, v in ENV.items() if k != "OPENROUTER_API_KEY"}
    r = R(rows, http=http({HOST["workers-ai"]: GOOD, HOST["groq"]: GOOD}, seen), env=env, now=lambda: MORNING)
    res = await r.call("card", PROMPT, spec())
    assert [(t["provider"], t["outcome"]) for t in res.tried] == [("off", "off"), ("nokey", "no-key"), ("nomodel", "no-model"), ("bedrock", "not-built"), ("w", "ok")]
    assert res.provider == "w"                                         # the demoted row comes last: after the one that answered
    assert "OPENROUTER_API_KEY" in res.tried[1]["detail"]
    with pytest.raises(ValueError):
        await r.call("no-such-task", PROMPT)


# ------------------------------------------------------------------------------------------------ the validators
def test_only_candidates_keeps_offered_ids_and_returns_the_rest():
    assert validators.only_candidates(["cmd:brent", "co:TCS", "cmd:brent", "org:opec"], ["cmd:brent", "org:opec"]) == (["cmd:brent", "org:opec"], ["co:TCS", "cmd:brent"])

    class Part2Result:                                                 # Part 2's matcher result carries candidate_ids
        candidate_ids = ["co:ITC"]
    assert validators.only_candidates(["co:ITC", "co:TITAN"], Part2Result()) == (["co:ITC"], ["co:TITAN"])


def test_numbers_must_match_the_given_facts():
    facts = {"move": 3.14, "price": 78.4, "level": 25770, "crore": "1,23,456"}
    assert validators.number_problems("Brent rose 3.1% to $78.40; Nifty at 25,770; 1,23,456 crore.", facts) == []
    assert validators.number_problems("rose 3.14%", facts) == []
    assert validators.number_problems("rose 3.10%", facts) == ["the figure 3.10 is not in the given facts"]
    assert validators.number_problems("rose 4% in Q3 FY26 as the 10Y yield moved", facts) == ["the figure 4 is not in the given facts"]
    assert validators.number_problems("fell 3.1%", {"move": -3.1}) == []          # the sign is the direction check's job
    assert [n[0] for n in validators.numbers_in("₹1,200 crore and 0.25 pp")] == [1200.0, 0.25]


def test_schema_entities_numbers_direction_and_wording_together():
    s = spec()
    assert validators.check(jsonx.dumps(GOOD).decode(), s).problems == []
    assert validators.check("```json\n" + jsonx.dumps(GOOD).decode() + "\n```", s).problems == []
    assert validators.check("not json", s).problems == ["the answer is not JSON"]
    p = validators.check(jsonx.dumps({"summary": "Brent rose 5% to $90.", "direction": "down", "entities": ["co:TCS"]}).decode(), s).problems
    assert "entity not on the candidate list: co:TCS" in p and "expected direction = 'up' from FinLit's rule, got 'down'" in p
    assert sum(x.startswith("numbers:") for x in p) == 2
    assert validators.check(jsonx.dumps({"direction": "up", "entities": []}).decode(), s).problems == ["schema: $.summary: missing"]
    w = validators.check(jsonx.dumps(ADVICE).decode(), s).problems
    assert w and all(x.startswith("wording:") for x in w)
    assert validators.schema_problems([1, "a"], {"type": "array", "items": {"type": "integer"}, "maxItems": 1}) == ["$: more than 1 items", "$[1]: expected integer"]


# ------------------------------------------------------------------------------------------------ the canary (scoring without a database)
def test_the_canary_scores_and_demotes():
    right = {"items": [{"n": it["n"], **it["expect"], "entities": it["needs"], "summary": it["headline"]} for it in canary.SET]}
    assert canary.score(jsonx.dumps(right).decode())["score"] == 1.0
    wrong = {"items": [{**i, "direction": "flat"} if i["n"] in (1, 3, 4) else i for i in right["items"]]}
    w = canary.score(jsonx.dumps(wrong).decode())
    assert w["score"] == 0.4 and w["passed"] == 2 and "direction 'flat', expected 'up'" in w["detail"][0]["why"]
    invented = {"items": [{**right["items"][0], "entities": ["cmd:brent", "co:RELIANCE"]}] + right["items"][1:]}
    assert canary.score(jsonx.dumps(invented).decode())["detail"][0]["why"] == "not a candidate: co:RELIANCE"
    assert canary.score("sorry")["score"] == 0.0
    assert canary.standing({"canary_score": None}, 1.0) == {"demoted": False, "reason": ""}
    assert canary.standing({"canary_score": 1.0}, 0.4)["demoted"]
    assert canary.standing({"canary_score": 1.0}, 0.6) == {"demoted": True, "reason": "Canary score fell from 100% to 60%"}
    assert not canary.standing({"canary_score": 1.0}, 0.8)["demoted"]
    assert canary.standing({"canary_score": 0.6, "demoted": True, "demoted_reason": "x"}, 0.6)["demoted"]
    assert not canary.standing({"canary_score": 0.6, "demoted": True}, 0.8)["demoted"]
    for it in canary.SET:                                                   # the fixed set itself passes FinLit's own checks
        assert validators.number_problems(it["headline"], it["facts"]) == [] and not validators.wording.problems(it["headline"])
    assert canary.prompt().json and "Entity ids: cmd:brent" in canary.prompt().user


# ------------------------------------------------------------------------------------------------ the table, the cache, the canary job (database)
async def _fresh(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS ai_providers, ai_cards, ai_canary_runs")
        await conn.execute(MIGRATION.read_text())
    keys = [k async for k in store.redis.scan_iter("ai:*")]
    if keys:
        await store.redis.delete(*keys)


@pytest.mark.asyncio
async def test_the_provider_table_starts_without_model_ids(store):  # noqa: F811
    await _fresh(store)
    rows = await providers.load(store.pool)
    assert [r["id"] for r in rows] == ["bedrock", "finlit-ai", "gemini-card", "gemini-light", "groq", "openrouter", "sambanova", "workers-ai"]
    assert all(r["model_id"] == "" for r in rows)                         # model ids are Console data, never in code
    by = {r["id"]: r for r in rows}
    assert by["gemini-light"]["reset_clock"] == "pacific-midnight" and by["workers-ai"]["reset_clock"] == "utc-midnight" and by["groq"]["reset_clock"] == "headers"
    assert {r["id"] for r in rows if r["data_class"] == "member"} == {"groq", "finlit-ai", "bedrock"}
    assert all(providers.kind_of(r).member_ok for r in rows if r["data_class"] == "member")
    assert not by["finlit-ai"]["enabled"] and not by["bedrock"]["enabled"]
    assert [r["id"] for r in providers.order(rows, "card")][:3] == ["groq", "gemini-card", "workers-ai"]
    assert [r["id"] for r in providers.order(rows, "classify")][:2] == ["gemini-light", "workers-ai"]
    for t in providers.TASKS:                                               # at least three providers per task, as the plan asks (ask: the member-data ones)
        assert len(providers.order(rows, t)) >= (2 if t == "ask" else 3), t
    # no key set: nothing is ready, and the router falls to facts only without a single request
    seen = []
    r = Router(store, http=http({}, seen), env={})
    res = await r.call("card", PROMPT, spec(), facts={"price": 78.4})
    assert res.facts_only and {t["outcome"] for t in res.tried} <= {"no-key", "no-model", "off", "not-built"} and seen == []


@pytest.mark.asyncio
async def test_the_card_cache_is_keyed_by_story_version(store):  # noqa: F811
    await _fresh(store)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE ai_providers SET model_id = 'test-model' WHERE id = 'groq'")
    seen = []
    r = Router(store, http=http({HOST["groq"]: GOOD}, seen), env=ENV)
    a = await card(r, "story-1", "v1", PROMPT, spec())
    b = await card(r, "story-1", "v1", PROMPT, spec())
    assert a.ok and a.provider == "groq" and not a.cached and b.cached and b.data == a.data and b.label == AI_LABEL and len(seen) == 1
    c = await card(r, "story-1", "v2", PROMPT, spec())
    assert not c.cached and len(seen) == 2                                 # a new version is written once more
    # a facts-only card is served from the cache for the hour, then tried again
    seen.clear()
    r2 = Router(store, http=http({HOST["groq"]: 500}, seen), env=ENV)
    f = await card(r2, "story-2", "v1", PROMPT, spec(), facts={"price": 78.4})
    assert f.facts_only and (await card(r2, "story-2", "v1", PROMPT, spec())).cached and len(seen) == 1
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE ai_cards SET created_at = now() - interval '2 hours' WHERE story_id = 'story-2'")
    assert not (await card(r2, "story-2", "v1", PROMPT, spec())).cached and len(seen) == 2


@pytest.mark.asyncio
async def test_the_canary_with_no_key_records_no_provider_configured(store):  # noqa: F811
    await _fresh(store)
    out = await canary.run(store, env={})
    assert out["status"] == "ok" and out["note"] == "no provider configured" and out["providers"] == {}
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT provider_id, note FROM ai_canary_runs")
    assert r["provider_id"] is None and r["note"] == "no provider configured"


@pytest.mark.asyncio
async def test_the_canary_demotes_a_provider_whose_score_drops(store):  # noqa: F811
    await _fresh(store)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE ai_providers SET model_id = 'test-model' WHERE id IN ('groq', 'gemini-card', 'workers-ai')")
    right = {"items": [{"n": it["n"], **it["expect"], "entities": it["needs"], "summary": it["headline"]} for it in canary.SET]}
    worse = {"items": [{**i, "direction": "sideways"} for i in right["items"][:4]] + right["items"][4:]}
    answers = {HOST["groq"]: right, HOST["gemini"]: right, HOST["workers-ai"]: 500}
    seen = []
    out = await canary.run(store, http=http(answers, seen), env=ENV)
    assert out["status"] == "partial" and out["providers"]["groq"]["score"] == 1.0 and out["providers"]["workers-ai"]["outcome"] == "error"
    answers[HOST["gemini"]] = worse
    out = await canary.run(store, http=http(answers, seen), env=ENV)
    assert out["demoted"] == ["gemini-card"]
    rows = {r["id"]: r for r in await providers.load(store.pool)}
    assert rows["gemini-card"]["demoted"] and rows["gemini-card"]["canary_score"] == pytest.approx(0.2) and rows["gemini-card"]["canary_prev"] == pytest.approx(1.0)
    assert not rows["groq"]["demoted"] and rows["workers-ai"]["canary_score"] is None
    assert [r["id"] for r in providers.order(list(rows.values()), "card")][-1] == "gemini-card"        # moved to the end of the order
    assert [r.url.host for r in seen].count(HOST["groq"]) == 2                                       # one batched call per provider per run
    answers[HOST["gemini"]] = right
    await canary.run(store, http=http(answers, seen), env=ENV)
    assert not (await providers.load(store.pool))[2]["demoted"]                                      # restored at 0.8 or more


def test_the_canary_job_is_declared():
    job = next(j for j in build_jobs({}) if j.name == "ai-canary")
    assert job.args == ("run-ai-canary", "--max-minutes", "4") and job.max_runtime_min == 8 and job.daily_at == (14, 10) and job.gate is None
    assert job.sla.kind == "hours" and LIMIT_POLICY["ai-canary"].startswith("deadline:")
    assert "ai-canary" in (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()


# ------------------------------------------------------------------------------------------------ Console > AI quotas
@pytest.mark.asyncio
async def test_the_console_quota_panel_and_editor(app, anon):  # noqa: F811
    store = app.state.store
    await _fresh(store)
    member = await signed_in(app, "ai-member@example.com")
    for c in (anon, member):
        assert (await c.get("/api/admin/ai-router")).status_code in (401, 403)
        assert (await c.put("/api/admin/ai-router/providers/groq", json={"modelId": "x"})).status_code in (401, 403)
    admin = await _mfa_admin(app, "ai-console@example.com")
    v = (await admin.get("/api/admin/ai-router")).json()
    assert len(v["providers"]) == 8 and {t["task"] for t in v["tasks"]} == set(providers.TASKS)
    g = next(p for p in v["providers"] if p["id"] == "groq")
    assert g["keyEnv"] == ["GROQ_API_KEY"] and g["usage"]["cap"] == 1000 and g["usage"]["reserve"] == 200 and g["state"] in ("no-key", "no-model")
    assert "test-key" not in jsonx.dumps(v).decode()                                                   # names, never values
    ask = next(t for t in v["tasks"] if t["task"] == "ask")
    assert ask["memberData"] and [o["id"] for o in ask["order"]] == ["groq", "finlit-ai"]
    card_t = next(t for t in v["tasks"] if t["task"] == "card")
    assert [o["id"] for o in card_t["order"]][:2] == ["groq", "gemini-card"]
    # edit: model id, caps and priorities; kept in the audit log with before and after
    r = await admin.put("/api/admin/ai-router/providers/groq", json={"modelId": " test-model-a ", "dailyCap": 900, "priorities": {"card": 2, "ask": 1}, "reason": "drill"})
    assert r.status_code == 200 and r.json()["changed"] == ["dailyCap", "modelId", "priorities"]
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT model_id, daily_cap, priorities, updated_by FROM ai_providers WHERE id = 'groq'")
        ev = await conn.fetchrow("SELECT meta FROM audit_events WHERE action = 'ai_provider_edit' AND target = 'groq'")
    assert row["model_id"] == "test-model-a" and row["daily_cap"] == 900 and jsonx.loads(row["priorities"]) == {"card": 2, "ask": 1}
    meta = jsonx.loads(ev["meta"])
    assert meta["before"]["dailyCap"] == 1000 and meta["after"]["dailyCap"] == 900 and meta["reason"] == "drill"
    assert [o["id"] for o in next(t for t in r.json()["tasks"] if t["task"] == "card")["order"]][:2] == ["gemini-card", "groq"]
    # the data rule cannot be broken from the Console
    bad = await admin.put("/api/admin/ai-router/providers/gemini-light", json={"dataClass": "member"})
    assert bad.status_code == 422 and "public text only" in bad.json()["detail"]
    for body in ({"resetClock": "noon"}, {"priorities": {"card": 0}}, {"priorities": {"nope": 1}}, {"dailyCap": -1}, {"modelId": "a b"}):
        assert (await admin.put("/api/admin/ai-router/providers/groq", json=body)).status_code == 422, body
    assert (await admin.put("/api/admin/ai-router/providers/groq", json={"endpoint": "https://evil.example"})).status_code == 422   # address is code, not data
    assert (await admin.put("/api/admin/ai-router/providers/no-such", json={"enabled": False})).status_code == 404
    off = await admin.put("/api/admin/ai-router/providers/groq", json={"enabled": False})
    assert next(p for p in off.json()["providers"] if p["id"] == "groq")["state"] == "off"
    # run the canary now: with no key set it records "no provider configured"
    c = await admin.post("/api/admin/ai-router/canary")
    assert c.status_code == 200 and c.json()["result"]["note"] == "no provider configured"
    assert c.json()["canary"]["runs"]


@pytest.mark.asyncio
async def test_a_request_turned_down_unread_gives_its_call_back_and_others_stay_counted():
    """Task #798: a retired model id (HTTP 404) spent gemini-card's whole day (20 of 20) without one answer. A 400/401/403/404 that is not a
    quota error gives the call back to the day and the minute; a 5xx or a timeout stays counted (the provider may have run it)."""
    store = FakeStore()
    one = [row("gemini-card", "gemini", reset_clock="pacific-midnight", daily_cap=5, minute_cap=3, priorities={"card": 1})]   # 1 of 5 held for the brief
    retired = (404, {"error": {"message": "This model models/gemini-2.5-flash is no longer available to new users."}})
    for _ in range(7):          # more refusals than the day's cap: none of them spends it
        r = R(one, store=store, http=http({HOST["gemini"]: retired}, []), now=lambda: MORNING)
        res = await r.call("card", PROMPT, spec())
        assert res.facts_only and [t["outcome"] for t in res.tried] == ["error"]
    st = await Quota(store.redis).usage(one[0], MORNING, None)
    assert st["used"] == 0 and st["left"] == 5 and st["minuteUsed"] == 0 and st["outcomes"]["error"] == 7
    r = R(one, store=store, http=http({HOST["gemini"]: 500}, []), now=lambda: MORNING)
    await r.call("card", PROMPT, spec())
    r = R(one, store=store, http=http({HOST["gemini"]: lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("slow"))}, []), now=lambda: MORNING)
    await r.call("card", PROMPT, spec())
    st = await Quota(store.redis).usage(one[0], MORNING, None)
    assert st["used"] == 2 and st["left"] == 3
    r = R(one, store=store, http=http({HOST["gemini"]: GOOD}, []), now=lambda: MORNING)
    assert (await r.call("card", PROMPT, spec())).ok
    assert (await Quota(store.redis).usage(one[0], MORNING, None))["used"] == 3
