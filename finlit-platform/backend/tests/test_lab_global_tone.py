"""Trading Lab > Global > Market mood > World news tone (lab/gtone.py): the GDELT Project's machine tone of English news for the world economy,
nine market topics and four Indian ones. Real GDELT answers (recorded 27 Nov 2026, tests/fixtures/global/gdelt_*.json) are parsed; the
24-hour and 7-day tone, its percentile in the topic's own 90 days and the article volume are worked out from them; a missing part is said,
never filled. The hourly `global-tone` job paces itself well under GDELT's one request every five seconds and stops at its own deadline."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import orjson
import pytest

from finlit import worker
from finlit.jobs.registry import build_jobs, limit_policy
from finlit.lab import gtone as G
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_lab_access import admin_with_mfa

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures/global"
RAW = json.loads((FIX / "gdelt_oil.json").read_text())        # GDELT's six real answers for the oil topic, 27 Nov 2026 (the article list trimmed to 30)
KEPT = json.loads((FIX / "gdelt_stored.json").read_text())    # the job's real store of 27 Nov 2026 after a load of all fourteen topics
NOW = datetime.fromisoformat(RAW["at"])
BANNED = re.compile(r"\b(buy|sell|hold|target|best|top pick|recommended|forecast|likely|will rise|will fall|bullish|bearish|signal)s?\b", re.I)


class FakeRedis:
    def __init__(self, kept=None):
        self.v = orjson.dumps(kept) if kept else None
        self.sets = 0

    async def get(self, _k):
        return self.v

    async def set(self, _k, v, ex=None):
        self.v, self.sets, self.ex = v, self.sets + 1, ex


class Box:
    def __init__(self, kept=None):
        self.redis = FakeRedis(kept)


def answer(part: str) -> str:
    return RAW["answers"][part]


# ------------------------------------------------------------------------------------------------------------------ parsing real answers
def test_real_timelines_join_tone_and_article_counts_per_step():
    days = G.join(G.parse_json(answer("tone3m")), G.parse_json(answer("vol3m")), daily=True)
    assert len(days) >= 80 and all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d, _t, _n in days)
    assert [d for d, _t, _n in days] == sorted(d for d, _t, _n in days)
    assert all(-100 <= t <= 100 for _d, t, _n in days if t is not None) and all(isinstance(n, int) and n > 0 for _d, _t, n in days)
    hours = G.join(G.parse_json(answer("tone7d")), G.parse_json(answer("vol7d")), daily=False)
    assert len(hours) > 100 and all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:00Z", h) for h, _t, _n in hours)
    first, last = (datetime.strptime(hours[i][0], "%Y-%m-%dT%H:%MZ") for i in (0, -1))
    assert timedelta(days=6) < last - first <= timedelta(days=7)


def test_the_real_tone_chart_gives_each_listed_article_its_tone_step_and_the_article_list_its_domain_and_time():
    bins, tones = G.parse_chart(G.parse_json(answer("chart")))
    assert bins == sorted(bins) and all(isinstance(b, int) and n >= 0 for b, n in bins) and sum(n for _b, n in bins) > 20
    assert tones and all(isinstance(v, int) for v in tones.values())
    heads = G.parse_arts(G.parse_json(answer("arts")), tones)
    assert 10 <= len(heads) <= G.HEADS and all(h["url"].startswith("http") and h["domain"] and h["seen"] for h in heads)
    assert sum(1 for h in heads if h["tone"] is not None) >= len(heads) - 2      # the most relevant articles are the ones the tone chart lists
    assert len({h["title"].lower() for h in heads}) == len(heads)                  # a syndicated title is shown once


def test_gdelt_text_answers_and_broken_json_are_no_data_never_a_crash():
    assert G.parse_json("Please limit requests to one every 5 seconds or contact kalev.leetaru5@gmail.com for larger queries.") is None
    assert G.parse_json("The specified phrase is too short.") is None and G.parse_json("{not json") is None and G.parse_json("") is None
    assert G.parse_json('{"articles": [{"title": "a\tb"}]}')["articles"][0]["title"] == "a\tb"                     # raw control characters
    assert G.join(None, None, daily=True) == [] and G.parse_chart(None) == ([], {}) and G.parse_arts(None, {}) == []
    # a step with a tone but no count keeps its tone with no count; a zero-count step without tone is dropped
    tone = {"timeline": [{"data": [{"date": "20261126T000000Z", "value": -1.5}]}]}
    vol = {"timeline": [{"data": [{"date": "20261125T000000Z", "value": 0, "norm": 9}, {"date": "20261127T000000Z", "value": 4, "norm": 9}]}]}
    assert G.join(tone, vol, daily=True) == [["2026-11-26", -1.5, None], ["2026-11-27", None, 4]]


# ------------------------------------------------------------------------------------------------------------------ the maths
def test_weighted_tone_percentile_and_seven_day_stretches():
    assert G.weighted([["a", -2.0, 1], ["b", 1.0, 3], ["c", None, 5]]) == (0.25, 9)              # weighted by articles; a tone-less step still counts articles
    assert G.weighted([]) == (None, 0)
    assert G.percentile(5, [1, 2, 3, 4]) == 100 and G.percentile(0, [1, 2, 3, 4]) == 0 and G.percentile(2, [1, 2, 3, 4]) == 38   # ties count half
    assert G.percentile(None, [1]) is None and G.percentile(1, []) is None
    days = [[f"2026-10-{d:02d}", float(d), 10] for d in range(1, 11)]
    w = G.week_stretches(days)
    assert len(w) == 4 and w[0] == 4.0 and w[-1] == 7.0                                         # 1-7, 2-8, 3-9, 4-10
    gappy = [r for r in days if r[0] not in ("2026-10-03", "2026-10-04", "2026-10-05", "2026-10-06")]
    assert G.week_stretches(gappy) == [8.5]                                                     # stretches with fewer than 4 days are left out


def _rec(n_days=60, tone=-2.0, n=50, hours_tone=-3.0, hours_n=4):
    end = NOW.date()
    days = [[(end - timedelta(days=k)).isoformat(), tone + (k % 7) * 0.1, n] for k in range(n_days, -1, -1)]   # the last one is today (partial)
    hours = [[(NOW - timedelta(hours=k)).replace(minute=0).strftime("%Y-%m-%dT%H:%MZ"), hours_tone, hours_n] for k in range(167, -1, -1)]
    return {"days": days, "daysAt": NOW.isoformat(timespec="minutes"), "hours": hours, "hoursAt": NOW.isoformat(timespec="minutes"),
            "chart": [[-3, 5]], "heads": [], "headsAt": NOW.isoformat(timespec="minutes")}


def test_a_topic_against_its_own_90_days():
    v = G.topic_view(_rec(), NOW)
    assert v["day"]["tone"] == -3.0 and v["day"]["articles"] == 24 * 4 and v["day"]["pct"] == 0          # below every one of its days
    assert v["range"]["days"] == 60 and v["range"]["to"] < NOW.date().isoformat()                       # today, a partial day, is not compared
    assert v["range"]["low"] == -2.0 and v["range"]["high"] == pytest.approx(-1.4)
    assert v["volume"] == {"day": 96, "medianDay": 50, "ratio": 1.92, "pct": 100}
    assert v["week"]["articles"] == 168 * 4 and v["week"]["pct"] == 0 and v["week"]["stretches"] > 40
    assert len(v["spark"]) == 60 and v["missing"] == []
    high = G.topic_view(_rec(hours_tone=0.5), NOW)
    assert high["day"]["pct"] == 100
    # the window is the hourly steps that end inside the last 24 hours, and says so
    assert v["day"]["from"] == (NOW - timedelta(hours=23)).replace(minute=0).strftime("%Y-%m-%dT%H:%MZ") and v["day"]["to"] == NOW.strftime("%Y-%m-%dT%H:%MZ")


def test_missing_data_is_said_never_filled():
    v = G.topic_view(None, NOW)
    assert v["day"]["tone"] is None and v["day"]["pct"] is None and v["volume"]["ratio"] is None and v["spark"] == []
    assert "the hourly series of the last 7 days has not loaded yet" in v["missing"] and "the 90-day history has not loaded yet" in v["missing"]
    thin = G.topic_view(_rec(n_days=10), NOW)                                                     # 10 days: too few to compare
    assert thin["day"]["tone"] == -3.0 and thin["day"]["pct"] is None and thin["range"]["low"] is None and thin["volume"]["medianDay"] is None
    assert any("only 10 days" in m for m in thin["missing"])
    few = _rec()
    few["days"] = [[d, t, 2 if i % 2 else n] for i, (d, t, n) in enumerate(few["days"])]              # days with fewer than 3 articles do not count
    assert G.topic_view(few, NOW)["range"]["days"] == 30
    quiet = _rec()
    quiet["hours"] = [h for h in quiet["hours"] if h[0] < (NOW - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%MZ")]
    q = G.topic_view(quiet, NOW)
    assert q["day"]["tone"] is None and q["day"]["articles"] == 0 and "no article in the last 24 hours" in q["missing"]
    old = _rec()
    old["daysAt"] = (NOW - timedelta(days=2)).isoformat(timespec="minutes")                         # history read two days ago: its own day was partial
    assert G.topic_view(old, NOW)["range"]["to"] < (NOW - timedelta(days=2)).date().isoformat()


def test_the_real_store_gives_every_topic_its_figures_or_its_reason():
    v = G.view(KEPT, datetime.fromisoformat(KEPT["at"]))
    assert v["ready"] and [t["key"] for t in v["topics"]] == [k for k, *_ in G.TOPICS] and {t["group"] for t in v["topics"]} == {"world", "markets", "india"}
    for t in v["topics"]:
        assert (t["day"]["tone"] is not None) or t["missing"], t["key"]
        assert (t["day"]["pct"] is not None) or t["missing"], t["key"]
        if t["day"]["pct"] is not None:
            assert 0 <= t["day"]["pct"] <= 100 and t["range"]["days"] >= 20 and t["range"]["low"] <= t["range"]["median"] <= t["range"]["high"]
        assert all(h["url"].startswith("http") for h in t["headlines"]) and len(t["headlines"]) <= G.HEADS
    oil = next(t for t in v["topics"] if t["key"] == "oil")
    assert oil["day"]["articles"] > 20 and oil["volume"]["medianDay"] > 0 and len(oil["spark"]) >= 60
    assert G.view(None, NOW)["ready"] is False and "nothing is stored yet" in G.view(None, NOW)["notes"][0]
    stale = G.view(KEPT, datetime.fromisoformat(KEPT["at"]) + timedelta(hours=5))
    assert any("Not refreshed in the last 3 hours" in n for n in stale["notes"])


# ------------------------------------------------------------------------------------------------------------------ the job
def _gdelt(calls, fail=None):
    by_mode = {"timelinetone": {"7d": "tone7d", "3m": "tone3m"}, "timelinevolraw": {"7d": "vol7d", "3m": "vol3m"}, "tonechart": {"24h": "chart"}, "artlist": {"24h": "arts"}}

    def h(req):
        p = req.url.params
        part = by_mode[p["mode"]][p["timespan"]]
        calls.append((p["query"], part, req.headers.get("user-agent")))
        if fail and fail(part, len(calls)):
            return httpx.Response(429, text="Please limit requests to one every 5 seconds")
        return httpx.Response(200, text=answer(part))
    return h


async def _no_sleep(_s):
    return None


async def test_a_run_reads_every_topic_paced_with_history_once_a_day(monkeypatch):
    monkeypatch.setattr(G.asyncio, "sleep", _no_sleep)
    calls = []
    box = Box()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls)), headers=G.UA) as c:
        out = await G.refresh(box, client=c, now=NOW)
    assert out["status"] == "ok" and out["topics"] == 14 and out["left"] == [] and out["refused"] == 0
    assert out["calls"] == len(calls) == 14 * 4 + G.HISTORY_PER_RUN * 2 and len(out["history"]) == G.HISTORY_PER_RUN
    assert all(q.endswith(" sourcelang:english") for q, _p, _u in calls) and all("FinLit" in u for _q, _p, u in calls)
    kept = orjson.loads(box.redis.v)
    assert box.redis.ex == G.TTL and box.redis.sets == 14
    assert sum(1 for t in kept["topics"].values() if t.get("daysAt")) == G.HISTORY_PER_RUN
    calls.clear()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls)), headers=G.UA) as c:
        out = await G.refresh(box, client=c, now=NOW + timedelta(hours=1))
    assert out["calls"] == 14 * 4 + (14 - G.HISTORY_PER_RUN) * 2                                   # the rest of the history next run
    calls.clear()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls)), headers=G.UA) as c:
        out = await G.refresh(box, client=c, now=NOW + timedelta(hours=2))
    assert out["calls"] == 14 * 4 and out["history"] == []                                         # read today already: none


async def test_the_pace_is_well_under_gdelts_limit_and_a_refusal_waits_then_stops_the_run(monkeypatch):
    waits = []

    async def sleep(s):
        waits.append(s)
    monkeypatch.setattr(G.asyncio, "sleep", sleep)
    assert G.PACE >= 5 * 1.4 and G.BACKOFF >= 30
    calls = []
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls, fail=lambda part, n: n > 5)), headers=G.UA) as c:
        out = await G.refresh(Box(), client=c, now=NOW)
    assert out["refused"] == G.LIMITED_STOP and "three times in a row" in out["why"] and len(out["left"]) == 12 and out["failed"] == ["inflation"]
    assert G.BACKOFF in waits and all(w <= G.PACE for w in waits if w != G.BACKOFF)
    assert out["calls"] == 5 + G.LIMITED_STOP and out["status"] == "ok" and out["topics"] == 1


async def test_a_failed_part_keeps_the_last_good_load_and_says_why(monkeypatch):
    monkeypatch.setattr(G.asyncio, "sleep", _no_sleep)
    calls = []
    box = Box()
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls)), headers=G.UA) as c:
        await G.refresh(box, client=c, only=["oil"], now=NOW)
    before = orjson.loads(box.redis.v)["topics"]["oil"]

    def h(req):
        return httpx.Response(200, text="The specified phrase is too short.") if req.url.params["mode"] == "artlist" else httpx.Response(200, text=answer(
            {"timelinetone": "tone7d", "timelinevolraw": "vol7d", "tonechart": "chart"}[req.url.params["mode"]]))
    async with httpx.AsyncClient(transport=httpx.MockTransport(h), headers=G.UA) as c:
        out = await G.refresh(box, client=c, only=["oil"], now=NOW + timedelta(hours=1))
    after = orjson.loads(box.redis.v)["topics"]["oil"]
    assert out["status"] == "ok" and after["heads"] == before["heads"] and after["headsAt"] == before["headsAt"]
    assert after["errors"] == {"arts": "GDELT answered: The specified phrase is too short."} and after["hoursAt"] > before["hoursAt"]
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503, text="down")), headers=G.UA) as c:
        out = await G.refresh(box, client=c, only=["oil"], now=NOW + timedelta(hours=2))
    assert out["status"] == "failed" and out["failed"] == ["oil"] and "no topic" in out["error"]
    assert orjson.loads(box.redis.v)["topics"]["oil"]["hours"] == after["hours"]


async def test_the_deadline_stops_new_calls_and_the_oldest_go_first_next_time(monkeypatch):
    monkeypatch.setattr(G.asyncio, "sleep", _no_sleep)
    calls = []
    kept = {"topics": {"oil": {"hoursAt": "2026-11-27T00:00+00:00", "daysAt": NOW.isoformat()}, "rbi": {"hoursAt": "2026-11-26T00:00+00:00", "daysAt": NOW.isoformat()}}}
    async with httpx.AsyncClient(transport=httpx.MockTransport(_gdelt(calls)), headers=G.UA) as c:
        out = await G.refresh(Box(kept), client=c, only=["oil", "rbi", "world"], max_minutes=1e-9, now=NOW)
    assert calls == [] and out["left"] == ["world", "rbi", "oil"] and out["status"] == "failed"          # never read, then read longest ago


def test_the_hourly_job_its_limit_and_its_command():
    job = {j.name: j for j in build_jobs({})}["global-tone"]
    assert job.args == ("refresh-global-tone", "--max-minutes", "12") and job.interval_min == 60 and job.catchup
    assert limit_policy(job).startswith("deadline:") and job.max_runtime_min - 12 >= 3
    # the worst run fits: 70 calls at the pace, each a few seconds, inside the deadline
    assert (14 * 4 + G.HISTORY_PER_RUN * 2) * (G.PACE + 2) < 12 * 60
    assert worker.build_parser().parse_args(list(job.args)).max_minutes == 12.0


@pg
async def test_the_worker_command_records_the_run_and_a_stop_is_partial(store, monkeypatch):  # noqa: F811
    from finlit.jobs.reasons import PARTIAL_EXIT
    from finlit.mf import _meta as get_meta
    seen = []

    async def full(_store, max_minutes=None, **kw):
        seen.append(max_minutes)
        return {"status": "ok", "topics": 14, "failed": [], "left": [], "calls": 70, "refused": 0, "history": []}
    monkeypatch.setattr(G, "refresh", full)
    assert await worker.main(["refresh-global-tone", "--max-minutes", "12"], settings=make_settings()) == 0
    assert seen == [12.0]

    async def stopped(_store, max_minutes=None, **kw):
        return {"status": "ok", "topics": 5, "failed": [], "left": ["rbi", "rupee"], "calls": 23, "refused": 3, "history": [],
                "why": "GDELT asked for fewer requests three times in a row"}
    monkeypatch.setattr(G, "refresh", stopped)
    assert await worker.main(["refresh-global-tone"], settings=make_settings()) == PARTIAL_EXIT
    async with store.pool.acquire() as conn:
        rec = await get_meta(conn, "run:refresh-global-tone")
    assert rec["status"] == "partial" and rec["left"] == ["rbi", "rupee"] and "2 topics left (GDELT asked" in rec["why"]

    async def none(_store, max_minutes=None, **kw):
        return {"status": "failed", "topics": 0, "failed": ["oil"], "left": [], "calls": 6, "refused": 0, "history": [], "error": "GDELT answered for no topic"}
    monkeypatch.setattr(G, "refresh", none)
    assert await worker.main(["refresh-global-tone"], settings=make_settings()) == 1


# ------------------------------------------------------------------------------------------------------------------ the route and the words
@pg
async def test_the_route_is_for_lab_members_only_and_never_cached(app):  # noqa: F811
    redis = app.state.store.redis
    await redis.delete(G.KEY)
    async with new_client(app) as anon:
        assert (await anon.get("/api/lab/mood/tone")).status_code == 401
    member = await signed_in(app, "gtone-member@example.com", plan="gold")
    assert (await member.get("/api/lab/mood/tone")).status_code == 403
    admin = await admin_with_mfa(app, "gtone-boss@example.com")
    r = await admin.get("/api/lab/mood/tone")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and r.json()["ready"] is False
    await redis.set(G.KEY, orjson.dumps(KEPT))
    r = await admin.get("/api/lab/mood/tone")
    body = r.json()
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and body["ready"] and len(body["topics"]) == 14 and "GDELT" in body["source"]
    assert {"day", "week", "range", "volume", "spark", "headlines", "missing", "about"} <= set(body["topics"][0])
    await redis.delete(G.KEY)


def test_nothing_in_the_module_or_its_answer_reads_as_advice():
    src = Path(G.__file__).read_text()
    strings = re.findall(r'"[^"\n]*"', src) + re.findall(r'"""[\s\S]*?"""', src)
    assert [s for s in strings if BANNED.search(s)] == []
    for kept, at in ((KEPT, datetime.fromisoformat(KEPT["at"])), (None, NOW), ({"topics": {"oil": _rec(n_days=5)}}, NOW)):
        v = G.view(kept, at + timedelta(hours=5))
        words = json.dumps({"notes": v["notes"], "source": v["source"], "missing": [t["missing"] for t in v["topics"]],
                            "names": [[t["name"], t["about"]] for t in v["topics"]], "errors": [t["errors"] for t in v["topics"]]})
        assert not BANNED.search(words)
