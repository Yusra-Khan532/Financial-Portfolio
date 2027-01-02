"""Task #899 (the coordinator, 22 Dec 2026): news-sentiment offloaded to GitHub's free machines, on the own-writer pattern.

The server exports the items its own news-sentiment job would score next (id, text hash and the text the model reads: public headlines and
filings, never a member's data); the runner rebuilds the server's model, checked by its file's SHA-256, and reads them for at most ten minutes;
the results route checks the shape, the model and each score's range, and stores each row exactly as the server's job would (the same gate,
routine list and event facts), only while the item's text is the one read; the same run twice is one write. The server's own job is the
fallback: it scores only when the offload's results are older than its 30-hour promise. The workflow passes the public-logs lint, runs at most
20 minutes and is sent from 00:30 IST.
"""
import gzip
import io
import json
import re
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import sentiment as S
from finlit.jobs import probes, registry
from finlit.world.offload import client, dispatch, ledger, lint, sentiment_runner as R, sentiment_tasks as ST, tasks
from finlit.world.offload.tasks import Rejected
from test_integration import store  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[3]
FLOW = ROOT / ".github" / "workflows" / "offload-news-sentiment.yml"
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = date.today()
SHA = "ab" * 32
MODEL = {"version": f"fake-1+{S.TEXT_RULES}", "sha256": SHA}
WIN = ("L&T Wins (Significant*) Order for Battery Energy Storage System in Gujarat. Two L&T verticals have jointly won an order worth Rs 1,500 "
       "crore to develop a 300 MW / 900 MWh Battery Energy Storage System at Khavda in Gujarat.")


class FakeModel:
    version = "fake-1"

    def __init__(self):
        self.seen = []

    def score(self, texts):
        self.seen.extend(texts)
        return [None if not t.strip() else S.Score(0.8, 0.85, 0.1, 0.05) if "won an order" in t else S.Score(-0.2, 0.1, 0.6, 0.3) for t in texts]


def _row(i, score=0.8, pos=0.85, neu=0.1, neg=0.05, h=None):
    return {"id": i, "h": h or f"{i:032x}", "score": score, "pos": pos, "neu": neu, "neg": neg}


def _payload(rows, items=None, **over):
    p = {"task": ST.TASK, "asOf": TODAY.isoformat(), "items": len(rows) if items is None else items, "model": MODEL["version"], "modelSha256": SHA,
         "rows": rows}
    p.update(over)
    return p


# ------------------------------------------------------------------------------------------------ the task, its job and its schedule
def test_the_task_is_registered_for_github_with_its_workflow_the_dispatch_job_and_a_fallback_that_stores_nothing():
    spec = tasks.TASKS[ST.TASK]
    assert spec.runner == "github" and spec.workflow == FLOW.name and FLOW.is_file() and spec.job == "offload-dispatch"
    assert spec.fallback_limit == 0 and spec.fresh_h == ST.OFFLOAD_PROMISE_H and spec.dispatch_from == (0, 30)
    names = list(tasks.TASKS)
    assert names.index(ST.TASK) > names.index("deep-writer")      # the fixed order: after the writers (own-embed-learn, #899, comes after it)
    assert client.COMPUTE[ST.TASK] is R.compute and "sentiment_runner.py" in lint.QUIET_FILES
    job = registry.by_name({})["news-sentiment"]
    assert job.sla.hours == ST.OFFLOAD_PROMISE_H                  # the offload's promise is the server job's own
    assert job.probe == "news-sentiment" and "news-sentiment" in probes.build(object())


@pytest.mark.parametrize("hm, day, want", [((23, 30), 0, False), ((0, 15), 1, False), ((0, 30), 1, True), ((4, 40), 1, True), ((23, 0), 0, False)])
def test_it_is_sent_only_from_half_past_midnight_inside_the_night(hm, day, want):
    spec = tasks.TASKS[ST.TASK]
    now = datetime(2026, 12, 22 + day, hm[0], hm[1], tzinfo=IST).astimezone(timezone.utc)
    assert dispatch.before_dispatch_from(spec, now) is (not want)
    assert dispatch.decide(spec, {"runs": []}, now, night=True) == ("dispatch" if want else "wait")
    other = tasks.TASKS["world-betas"]                            # the other tasks keep 23:00 IST
    assert dispatch.decide(other, {"runs": []}, now, night=True) == "dispatch"


def test_the_workflow_passes_the_lint_runs_at_most_20_minutes_and_needs_no_new_secret():
    text = FLOW.read_text()
    assert lint.check_workflow(FLOW) == [] and lint.check_all() == []
    assert re.search(r"^\s+timeout-minutes: 20$", text, re.M)
    assert set(re.findall(r"secrets\.([A-Z0-9_]+)", text)) == {"OFFLOAD_SECRET"} and set(re.findall(r"vars\.([A-Z0-9_]+)", text)) == {"FINLIT_SITE_URL"}
    assert '{cron: "5 23 * * *"}' in text                         # 04:35 IST, the backup inside the NIGHT window
    assert "client news-sentiment --runner github --skip-if-fresh-hours 20" in text
    assert "finlit-platform/backend/scripts" in text              # the model export script the Dockerfile uses
    req = (Path(R.__file__).parent / "runners" / "sentiment-requirements.txt").read_text()
    docker = (ROOT / "finlit-platform" / "Dockerfile").read_text()
    for pin in re.findall(r"^([a-z]+==[0-9.]+)$", req, re.M):    # the Dockerfile's sentiment stage pins, exactly
        assert pin in docker, pin


def test_the_runner_module_prints_nothing_of_its_own(tmp_path):
    assert lint.check_quiet(Path(R.__file__)) == []
    bad = tmp_path / "sentiment_runner.py"
    bad.write_text(Path(R.__file__).read_text() + "\nprint('a headline')\n")
    assert lint.check_quiet(bad)


# ------------------------------------------------------------------------------------------------ the runner's part
def test_the_runner_scores_the_texts_in_order_and_leaves_items_without_text_unscored():
    m = FakeModel()
    export = {"asOf": "2026-12-22", "model": MODEL["version"], "modelSha256": SHA,
              "items": [{"id": 1, "h": "a" * 32, "t": WIN}, {"id": 2, "h": "b" * 32, "t": ""}, {"id": 3, "h": "c" * 32, "t": "Results declared"}]}
    out = R.compute(export, scorer=m.score)
    assert m.seen == [WIN, "Results declared"]                    # an item with no text never reaches the model
    by = {r["id"]: r for r in out["rows"]}
    assert by[2] == {"id": 2, "h": "b" * 32, "score": None} and by[1]["score"] == 0.8 and by[3]["neg"] == 0.3
    assert out["items"] == 3 and out["scored"] == 2 and out["modelSha256"] == SHA and out["budgetHit"] is False
    rows, _, scope = _validate_with_model(out, 3)
    assert scope == "full" and len(rows) == 3


def test_the_runner_stops_at_its_time_budget_and_the_rest_waits_for_the_next_run():
    ticks = iter([0.0, 0.0, 700.0, 700.0])
    items = [{"id": i, "h": f"{i:032x}", "t": f"text {i}"} for i in range(1, R.CHUNK * 2 + 1)]
    out = R.compute({"asOf": "2026-12-22", "items": items, "modelSha256": SHA}, scorer=FakeModel().score, clock=lambda: next(ticks), budget_s=600)
    assert out["budgetHit"] is True and out["scored"] == R.CHUNK and len(out["rows"]) == R.CHUNK and out["items"] == len(items)


def test_the_runner_refuses_a_model_file_other_than_the_servers(tmp_path):
    (tmp_path / "model.onnx").write_bytes(b"not the server's model")
    with pytest.raises(ValueError, match="does not match"):
        R.ready(tmp_path, SHA)


def test_the_servers_own_fallback_computes_nothing_and_is_a_reduced_run(monkeypatch):
    out = R.compute({"asOf": "2026-12-22", "items": [], "nothing": "x"})
    assert out["rows"] == [] and out["fallback"] is True
    monkeypatch.setattr(ST, "server_model", lambda: None)         # no model on the server: still a clean, empty reduced run
    assert ST.validate_news_sentiment(out, 0) == ([], date(2026, 12, 22), "reduced")
    with pytest.raises(Rejected, match="stores nothing"):
        ST.validate_news_sentiment(dict(out, rows=[_row(1)]), 0)


def test_the_client_log_holds_counts_only_never_a_headline(monkeypatch):
    export = {"task": ST.TASK, "asOf": "2026-12-22", "model": MODEL["version"], "modelSha256": SHA, "items": [{"id": 7, "h": "d" * 32, "t": WIN}]}
    posted = []
    monkeypatch.setattr(client, "fetch_export", lambda base, key, task, rid, sleep=None: export)
    monkeypatch.setattr(client, "post", lambda base, key, task, rid, payload, sleep=None: posted.append(payload) or {"status": "stored", "rows": 1})
    monkeypatch.setitem(client.COMPUTE, ST.TASK, lambda e: R.compute(e, scorer=FakeModel().score))
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert client.run(ST.TASK, "github", run_id="github-1-1", env={"OFFLOAD_SECRET": "k" * 40}) == 0
    log = buf.getvalue()
    assert "items=1" in log and "stored rows=1" in log
    assert "L&T" not in log and "order" not in log.lower() and "dddd" not in log
    assert posted[0]["rows"][0]["score"] == 0.8


# ------------------------------------------------------------------------------------------------ the results route's checks
def _validate_with_model(p, n):
    old = ST.server_model
    ST.server_model = lambda: MODEL
    try:
        return ST.validate_news_sentiment(p, n)
    finally:
        ST.server_model = old


@pytest.mark.parametrize("p, n, why", [
    (_payload([_row(1)], model="fake-2+v1.1"), 1, "another model"),
    (_payload([_row(1)], modelSha256="cd" * 32), 1, "another model"),
    (_payload([_row(1)]), 5, "items answered"),
    (_payload([_row(1), _row(1)]), 2, "repeated"),
    (_payload([_row(0)]), 1, "id"),
    (_payload([_row(True)]), 1, "id"),
    (_payload([_row(1, h="XYZ")]), 1, "hash"),
    (_payload([_row(1, score=1.5)]), 1, "out of range"),
    (_payload([_row(1, pos=-0.1)]), 1, "out of range"),
    (_payload([_row(1, score=0.5)]), 1, "do not make the score"),
    (_payload([_row(1, pos=0.5, neu=0.1, neg=0.05, score=0.45)]), 1, "do not make the score"),
    (_payload(["x"]), 1, "not an object"),
    (_payload([_row(1)], asOf="soon"), 1, "asOf"),
    (_payload("rows"), 1, "rows must be a list"),
])
def test_results_of_the_wrong_shape_or_another_model_are_refused_whole(p, n, why):
    with pytest.raises(Rejected, match=why):
        _validate_with_model(p, n)


def test_good_results_pass_with_unscored_items_and_nothing_is_accepted_without_a_server_model(monkeypatch):
    rows, as_of, scope = _validate_with_model(_payload([_row(1), {"id": 2, "h": "e" * 32, "score": None}]), 2)
    assert rows == [(1, f"{1:032x}", 0.8, 0.85, 0.1, 0.05), (2, "e" * 32, None, None, None, None)] and as_of == TODAY and scope == "full"
    monkeypatch.setattr(ST, "server_model", lambda: None)
    with pytest.raises(Rejected, match="no sentiment model"):
        ST.validate_news_sentiment(_payload([_row(1)]), 1)


# ------------------------------------------------------------------------------------------------ against Postgres
async def _clean(conn):
    await conn.execute("DELETE FROM feed_sentiment")
    await conn.execute("DELETE FROM feed_items")
    await conn.execute("DELETE FROM offload_runs WHERE task = $1", ST.TASK)


async def _item(conn, kind, category, title, days=1, lead=None, lead_src=None):
    return await conn.fetchval(
        "INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, lead, lead_src) "
        "VALUES ($1, $2, 'LT', 'LT', 'Exchange filing', 'https://example.invalid/' || md5(random()::text), $3, $4, true, md5(random()::text), $5, $6) "
        "RETURNING id", kind, title, TODAY - timedelta(days=days), category, lead, lead_src)


async def _seed(conn):
    return {
        "win": await _item(conn, "document", "Awarding of order(s)", "Order win", lead=WIN, lead_src="pdf"),
        "bare": await _item(conn, "document", "Updates", "Updates"),                                  # no content of its own: 'empty'
        "routine": await _item(conn, "document", "Trading Window", "Closure of Trading Window"),     # routine: never read
        "news": await _item(conn, "news", None, "Larsen shares slip after weak quarterly margins guidance from management", days=2,
                            lead="Larsen & Toubro shares slipped two per cent after the company guided to weaker margins for the coming quarters."),
    }


def _export(raw):
    return json.loads(gzip.decompress(raw))


async def _stored(conn):
    return {r["feed_id"]: (r["score"], r["pos"], r["neu"], r["neg"], r["model"], r["state"], r["text_hash"], r["content_source"], r["content_chars"],
                           r["parser_version"], r["facts"])
            for r in await conn.fetch("SELECT * FROM feed_sentiment")}


async def test_the_export_holds_public_text_only_and_the_offload_stores_what_the_servers_job_would(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ST, "server_model", lambda: MODEL)
    fake = FakeModel()
    monkeypatch.setattr(S, "model", lambda: fake)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        ids = await _seed(conn)
        raw, counts = await ST.export_news_sentiment(conn, meta={"runId": "github-1-1"})
        e = _export(raw)
        # exactly what the server's job would read next, and nothing more: id, text hash, the gated text; counts only besides
        assert sorted(i["id"] for i in e["items"]) == sorted(ids.values()) and counts == {"symbols": 4, "days": 1}
        assert all(set(i) == {"id", "h", "t"} for i in e["items"])
        assert set(e) == {"task", "asOf", "runId", "model", "modelSha256", "items", "symbols", "toScore"}
        by = {i["id"]: i for i in e["items"]}
        assert by[ids["routine"]]["t"] == "" and by[ids["bare"]]["t"] == "" and "won an order" in by[ids["win"]]["t"] and e["modelSha256"] == SHA
        assert e["toScore"] == sum(1 for i in e["items"] if i["t"]) >= 1

        # the offload's way: runner -> results route -> write
        out = R.compute(e, scorer=FakeModel().score)
        out.update(runId="github-1-1", runner="github", status="ok")
        await ledger.record_export(conn, tasks.TASKS[ST.TASK], "github-1-1", counts["symbols"])
        code, ans = await ledger.apply(conn, tasks.TASKS[ST.TASK], "github-1-1", out)
        assert (code, ans["status"], ans["rows"], ans["scope"]) == (200, "stored", 4, "full")
        offload = await _stored(conn)
        assert {v[5] for v in offload.values()} == {"read", "empty", "routine"}
        assert offload[ids["win"]][0] == pytest.approx(0.8) and offload[ids["win"]][5] == "read" and json.loads(offload[ids["win"]][10])

        # the same run sent again: one write
        code, ans = await ledger.apply(conn, tasks.TASKS[ST.TASK], "github-1-1", out)
        assert ans["status"] == "duplicate" and await _stored(conn) == offload
        # and nothing is left for the server's job, which would have stored the same rows
        assert _export((await ST.export_news_sentiment(conn))[0])["items"] == []
        await conn.execute("DELETE FROM feed_sentiment")
    res = await S.score_pending(store, limit=100, max_minutes=1)
    assert res["scored"] == 4
    async with store.pool.acquire() as conn:
        server = await _stored(conn)
        assert server == offload                                  # the same rows, field for field
        await _clean(conn)


async def test_a_score_is_kept_only_while_the_items_text_is_the_one_read(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ST, "server_model", lambda: MODEL)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        ids = await _seed(conn)
        e = _export((await ST.export_news_sentiment(conn))[0])
        out = R.compute(e, scorer=FakeModel().score)
        await conn.execute("UPDATE feed_items SET lead = $2 WHERE id = $1", ids["news"], "A new, longer lead arrived after the export was taken, so the "
                           "text the model read is no longer the item's text.")
        await conn.execute("DELETE FROM feed_items WHERE id = $1", ids["bare"])
        rows, as_of, scope = ST.validate_news_sentiment(dict(out, runId="r"), len(e["items"]))
        assert await ST.write_news_sentiment(conn, rows, as_of, "r", scope) == 2
        assert set(await _stored(conn)) == {ids["win"], ids["routine"]}
        assert [i["id"] for i in _export((await ST.export_news_sentiment(conn))[0])["items"]] == [ids["news"]]   # read again next run
        await _clean(conn)


async def test_nothing_is_exported_for_the_dispatch_fallback_or_without_a_server_model(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed(conn)
        monkeypatch.setattr(ST, "server_model", lambda: MODEL)
        e = _export((await ST.export_news_sentiment(conn, limit=0))[0])
        assert e["items"] == [] and e["nothing"]
        monkeypatch.setattr(ST, "server_model", lambda: None)
        e = _export((await ST.export_news_sentiment(conn))[0])
        assert e["items"] == [] and "no sentiment model" in e["nothing"]
        await _clean(conn)


async def _offload_run(store, rid, runner, scope, age_h, status="ok", now=None):
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO offload_runs (run_id, task, runner, scope, status, created_at, finished_at, rows) "
                           "VALUES ($1, $2, $3, $4, $5, $6, $6, 1)", rid, ST.TASK, runner, scope, status, now - timedelta(hours=age_h))


async def test_the_servers_job_is_the_fallback_it_scores_only_once_the_offload_is_older_than_its_promise(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ST, "server_model", lambda: MODEL)       # nothing waits (no feed items): only the promise decides here
    now = datetime.now(timezone.utc)

    async def run(rid, runner, scope, age_h, status="ok"):
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO offload_runs (run_id, task, runner, scope, status, created_at, finished_at, rows) "
                               "VALUES ($1, $2, $3, $4, $5, $6, $6, 1)", rid, ST.TASK, runner, scope, status, now - timedelta(hours=age_h))

    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs WHERE task = $1", ST.TASK)
    assert await ST.offload_fresh(store, now) is None and await ST.server_job_skip(store, now) is None
    await run("server-1", "server", "reduced", 1)                 # the server's own empty fallback never counts
    await run("github-2", "github", "full", 2, status="failed")   # nor a failed run
    assert await ST.server_job_skip(store, now) is None
    fn = probes.build(store)["news-sentiment"]
    assert await fn() is None                                     # not fresh: the job follows its clock
    await run("github-3", "github", "full", ST.OFFLOAD_PROMISE_H + 1)
    assert await ST.server_job_skip(store, now) is None           # older than the promise: the server scores
    await run("github-4", "github", "full", ST.OFFLOAD_PROMISE_H - 1)
    skip = await ST.server_job_skip(store, now)
    assert skip["scored"] == 0 and skip["status"] == "ok" and "30-hour promise" in skip["skipped"]
    assert await fn() is False                                    # fresh: its every-3-hours runs are held
    assert (await ST.server_job_plan(store, now + timedelta(hours=2)))["oldestFirst"] is False   # past the promise: newest first, as before
    assert await ST.server_job_skip(store, now + timedelta(hours=2)) is None   # the promise runs out: the server scores again
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs WHERE task = $1", ST.TASK)


async def test_a_fault_reads_as_not_fresh_so_the_server_scores():
    class Broken:
        @property
        def pool(self):
            raise RuntimeError("down")
    assert await ST.offload_fresh(Broken()) is None


async def test_the_dispatch_job_sends_it_from_half_past_midnight_and_its_own_fallback_stores_nothing(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ST, "server_model", lambda: MODEL)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed(conn)
    early = datetime(2026, 12, 22, 23, 40, tzinfo=IST).astimezone(timezone.utc)
    res = await dispatch.run(store, now=early, env={"OFFLOAD_SECRET": "k" * 40}, only=ST.TASK)
    assert res["tasks"][ST.TASK]["action"] == "wait"
    late = datetime(2026, 12, 23, 0, 31, tzinfo=IST).astimezone(timezone.utc)
    res = await dispatch.run(store, now=late, env={"OFFLOAD_SECRET": "k" * 40}, only=ST.TASK)   # no GitHub key: not sent, the empty fallback
    t = res["tasks"][ST.TASK]
    assert t["sent"] is False and t["why"].startswith("no-key") and t["fallback"]["status"] == "stored" and t["fallback"]["rows"] == 0
    async with store.pool.acquire() as conn:
        runs = await conn.fetch("SELECT runner, scope, status FROM offload_runs WHERE task = $1 ORDER BY created_at, (runner = 'server')", ST.TASK)
        assert [(r["runner"], r["status"]) for r in runs] == [("github", "not-sent"), ("server", "ok")] and runs[1]["scope"] == "reduced"
        assert await conn.fetchval("SELECT count(*) FROM feed_sentiment") == 0
    assert await ST.server_job_skip(store, late) is None          # the empty fallback never stands in: the server's job scores
    res = await dispatch.run(store, now=late + timedelta(minutes=30), env={"OFFLOAD_SECRET": "k" * 40}, only=ST.TASK)
    assert res["tasks"][ST.TASK]["action"] == "wait"              # one attempt a night
    async with store.pool.acquire() as conn:
        await _clean(conn)


async def test_with_more_waiting_than_one_offload_run_the_servers_job_scores_too_oldest_first(store, monkeypatch):  # noqa: F811
    """The coordinator's rule (22 Dec 2026): skip only while the offload is inside its promise AND at most one of its runs waits."""
    monkeypatch.setattr(ST, "server_model", lambda: MODEL)
    fake = FakeModel()
    monkeypatch.setattr(S, "model", lambda: fake)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        ids = await _seed(conn)                                   # 4 items wait; the news item (2 days old) and the filings (1 day)
        oldest = await _item(conn, "news", None, "An older headline about steady quarterly volumes reported by the company", days=40,
                             lead="The company reported steady volumes for the quarter, in line with the guidance it gave three months earlier.")
    await _offload_run(store, "github-9", "github", "full", 2)    # fresh results
    monkeypatch.setattr(ST, "MAX_ITEMS", 5)
    assert await ST.pending_count(store) == 5
    plan = await ST.server_job_plan(store)
    assert plan["action"] == "skip" and plan["result"]["left"] == 5                     # 5 waiting fit in one run: skipped
    assert await probes.build(store)["news-sentiment"]() is False
    monkeypatch.setattr(ST, "MAX_ITEMS", 4)
    plan = await ST.server_job_plan(store)
    assert plan == {"action": "score", "oldestFirst": True, "left": 5, "why": plan["why"]} and "oldest first" in plan["why"]
    assert await ST.server_job_skip(store) is None and await probes.build(store)["news-sentiment"]() is None
    # the server's job scores from the oldest end
    res = await S.score_pending(store, limit=1, max_minutes=1, oldest_first=plan["oldestFirst"])
    assert res["scored"] == 1 and res["order"] == "oldest first"
    async with store.pool.acquire() as conn:
        assert [r["feed_id"] for r in await conn.fetch("SELECT feed_id FROM feed_sentiment")] == [oldest]
        # the offload reads from the newest end; an item both read is stored once, the same row (the text-hash check and the upsert)
        e = _export((await ST.export_news_sentiment(conn))[0])
        assert e["items"][0]["id"] != oldest and oldest not in {i["id"] for i in e["items"]}
        before = dict((await conn.fetchrow("SELECT score, state, text_hash, model FROM feed_sentiment WHERE feed_id = $1", oldest)))
        h = await conn.fetchval("SELECT text_hash FROM feed_sentiment WHERE feed_id = $1", oldest)
        rows, as_of, scope = ST.validate_news_sentiment(_payload([_row(oldest, score=-0.2, pos=0.1, neu=0.6, neg=0.3, h=h)]), 1)
        assert await ST.write_news_sentiment(conn, rows, as_of, "r2", scope) == 1
        after = dict((await conn.fetchrow("SELECT score, state, text_hash, model FROM feed_sentiment WHERE feed_id = $1", oldest)))
        assert after == before and await conn.fetchval("SELECT count(*) FROM feed_sentiment WHERE feed_id = $1", oldest) == 1
        assert ids                                                # (seeded items still wait for either side)
        await _clean(conn)
    # a count that cannot be read never makes the job skip
    monkeypatch.setattr(ST, "server_model", lambda: None)
    await _offload_run(store, "github-10", "github", "full", 1)
    assert (await ST.server_job_plan(store))["action"] == "score"
