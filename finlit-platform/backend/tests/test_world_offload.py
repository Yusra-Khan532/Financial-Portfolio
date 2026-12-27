"""Global Desk Part 24 (docs/WORLD.md): offload compute. The contract (signed, expiring exports; signed results in a five-minute window), the first
task's arithmetic (world betas), the public-logs lint, the results route (idempotent by run id, schema-checked, atomic: a failed or partial run
leaves the previous results in place), the offload-dispatch job (NIGHT window, no-key, deadline, the on-box reduced fallback), and the ledger in
/api/jobs/status, the freshness report and the admin alerts."""
import gzip
import json
import math
import random
import time
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.api import create_app
from finlit.auth import crypto
from finlit.jobs import status as jobs_status
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world.offload import betas, client, contract, dispatch, ledger, lint, tasks
from test_auth import ORIGIN, login, signup  # noqa: F401
from test_integration import make_settings, store  # noqa: F401  (fixture)

KEY = "k" * 40
ROOT = Path(__file__).resolve().parents[3]


# ------------------------------------------------------------------------------------------------ the contract
def test_export_addresses_are_signed_expiring_and_tamper_proof():
    k, now = KEY.encode(), 1_800_000_000
    exp = now + 900
    sig = contract.export_sig(k, "world-betas", "github-1234567-1", exp)
    assert contract.check_export(k, "world-betas", "github-1234567-1", str(exp), sig, now) is None
    assert contract.check_export(k, "world-betas", "github-1234567-1", str(exp), sig, now + 901)[0] == 410          # expired
    assert contract.check_export(k, "world-betas", "github-1234567-2", str(exp), sig, now)[0] == 403                # another run
    assert contract.check_export(k, "world-betaz", "github-1234567-1", str(exp), sig, now)[0] == 403                # another task
    assert contract.check_export(k, "world-betas", "github-1234567-1", str(exp + 3600), sig, now)[0] == 403         # a longer life
    assert contract.check_export(b"x" * 40, "world-betas", "github-1234567-1", str(exp), sig, now)[0] == 403        # another secret
    far = now + contract.EXPORT_MAX_S + 3600
    assert contract.check_export(k, "world-betas", "github-1234567-1", str(far), contract.export_sig(k, "world-betas", "github-1234567-1", far), now)[0] == 403
    assert contract.check_export(k, "world-betas", "BAD RUN", str(exp), sig, now)[0] == 400
    assert "sig=" in contract.export_query(k, "world-betas", "github-1234567-1", exp) and "fmt=csv" in contract.export_query(k, "world-betas", "github-1234567-1", exp, "csv")


def test_results_are_signed_over_the_body_and_the_time_in_a_five_minute_window():
    k, body, now = KEY.encode(), b'{"a":1}', 1_800_000_000
    h = contract.results_headers(k, "world-betas", "github-1234567-1", body, now)
    assert contract.check_results(k, "world-betas", "github-1234567-1", h[contract.H_TIME], h[contract.H_SIG], body)
    assert not contract.check_results(k, "world-betas", "github-1234567-1", h[contract.H_TIME], h[contract.H_SIG], body + b" ")    # body changed
    assert not contract.check_results(k, "world-betas", "github-1234567-2", h[contract.H_TIME], h[contract.H_SIG], body)          # run changed
    assert not contract.check_results(k, "world-betas", "github-1234567-1", str(now + 1), h[contract.H_SIG], body)                # time changed
    assert contract.check_time(str(now), now + 299) is None and contract.check_time(str(now), now + 301) and contract.check_time("x", now)
    assert contract.secret({"OFFLOAD_SECRET": "short"}) is None and contract.secret({}) is None and contract.secret({"OFFLOAD_SECRET": KEY}) == KEY.encode()


# ------------------------------------------------------------------------------------------------ the arithmetic
def _weekdays(n, end=None):
    d, out = end or date.today() - timedelta(days=1), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def synthetic(n_days=260, symbols=None, noise=0.0, seed=7):
    """Brent moves at random; each company moves `beta` times the Brent move of the US session BEFORE its own session (lag 1)."""
    rnd = random.Random(seed)
    days = _weekdays(n_days)
    brent = [80.0]
    for _ in days[1:]:
        brent.append(brent[-1] * math.exp(rnd.gauss(0, 0.02)))
    symbols = symbols or {"AAA": 1.5, "BBB": -0.5, "CCC": 0.0}
    closes = {}
    for s, b in symbols.items():
        c = [100.0, 100.0]
        for i in range(2, len(days)):
            step = b * math.log(brent[i - 1] / brent[i - 2]) + (rnd.gauss(0, 0.01) if (noise or b == 0.0) else 0.0)
            c.append(c[-1] * math.exp(step))
        closes[s] = c
    return days, brent, closes


def test_betas_pair_each_session_with_the_world_move_before_it_and_recover_known_betas():
    days, brent, closes = synthetic()
    export = {"days": [d.isoformat() for d in days], "windows": [60, 250], "scope": "full", "closes": closes,
              "factors": {"brent": {"kind": "logret", "lag": 1, "points": [[d.isoformat(), v] for d, v in zip(days, brent)]}}}
    out = betas.compute(export)
    got = {(r[0], r[2]): r for r in out["rows"]}
    assert got[("AAA", 250)][3] == pytest.approx(1.5, abs=1e-6) and got[("AAA", 250)][4] == pytest.approx(1.0, abs=1e-6)
    assert got[("BBB", 60)][3] == pytest.approx(-0.5, abs=1e-6) and got[("BBB", 60)][4] == pytest.approx(-1.0, abs=1e-6)
    assert abs(got[("CCC", 250)][4]) < 0.3                         # unrelated noise: a weak correlation, never forced
    assert got[("AAA", 60)][5] == 60 and got[("AAA", 250)][5] == 250 and out["asOf"] == days[-1].isoformat()
    assert out["inputs"] == {"symbols": 3, "days": 260, "factors": 1} and out["columns"] == list(betas.COLUMNS)
    # paired with the SAME day instead (lag 0) the relation is gone: the alignment is what the numbers rest on
    export["factors"]["brent"]["lag"] = 0
    assert abs({(r[0], r[2]): r for r in betas.compute(export)["rows"]}[("AAA", 250)][4]) < 0.3


def test_a_world_holiday_is_left_out_not_counted_as_no_change():
    days = [date(2026, 11, d) for d in (2, 3, 4, 5, 6)]
    pts = [["2026-11-01", 4.0], ["2026-11-02", 4.1], ["2026-11-04", 4.3]]     # no observation on the 3rd (a US holiday)
    steps = betas.factor_steps([d.isoformat() for d in days], pts, "diff", 1)
    # the 4th's session has no new US move (the 3rd was a holiday); the 2nd -> 4th move reaches India on the 5th; nothing new for the 6th
    assert steps[0] is None and steps[1] == pytest.approx(0.1) and steps[2] is None and steps[3] == pytest.approx(0.2) and steps[4] is None
    assert betas.min_n(60) == 30 and betas.min_n(250) == 125


# ------------------------------------------------------------------------------------------------ the public-logs lint
def test_every_offload_workflow_passes_the_lint_and_one_exists():
    flows = sorted((ROOT / ".github" / "workflows").glob("offload-*.yml"))
    # Part 14a added factor-betas, 14b analog-stats, task #814 (FinLit AI F6) own-writer, task #899 news-sentiment and own-embed
    assert [f.name for f in flows] == ["offload-analog-stats.yml", "offload-deep-writer.yml", "offload-factor-betas.yml", "offload-news-sentiment.yml",
                                       "offload-own-embed.yml",
                                       "offload-own-writer.yml", "offload-world-betas.yml"]
    assert lint.check_all(ROOT) == []
    for f in flows:
        text = f.read_text()
        assert "python -m finlit.world.offload.lint" in text and "workflow_dispatch" in text and "OFFLOAD_SECRET: ${{ secrets.OFFLOAD_SECRET }}" in text
    assert tasks.TASKS["world-betas"].workflow == flows[6].name and tasks.TASKS["factor-betas"].workflow == flows[2].name
    assert tasks.TASKS["own-writer"].workflow == flows[5].name and tasks.TASKS["deep-writer"].workflow == flows[1].name
    assert tasks.TASKS["news-sentiment"].workflow == flows[3].name and tasks.TASKS["own-embed-learn"].workflow == flows[4].name
    assert tasks.TASKS["analog-stats"].workflow == flows[0].name


GOOD = (ROOT / ".github" / "workflows" / "offload-world-betas.yml").read_text()


@pytest.mark.parametrize("bad, why", [
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: echo \"$ROWS\""), "not an allowed command"),
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: |\n          python -m finlit.world.offload.lint\n          cat results.json"), "not an allowed command"),
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: python -c 'print(open(\"r\").read())'"), "not an allowed command"),
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: curl -s https://finlitventures.com/x | jq ."), "not an allowed command"),
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: python -m finlit.world.offload.client world-betas --run-id ${{ inputs.run_id }}"), "expression inside a command"),
    (GOOD + "      - uses: actions/upload-artifact@v4\n        with: {name: rows, path: rows.json}\n", "uploads an artifact"),
    (GOOD.replace("permissions:\n  contents: read", "permissions:\n  contents: write"), "permissions must be contents: read"),
    (GOOD.replace("OFFLOAD_SECRET: ${{ secrets.OFFLOAD_SECRET }}", "OFFLOAD_SECRET: x${{ secrets.OFFLOAD_SECRET }}"), "a secret used other than"),
    (GOOD.replace("    steps:", "    env: {ACTIONS_STEP_DEBUG: true}\n    steps:"), "step debug"),
    (GOOD.replace("run: python -m finlit.world.offload.lint", "run: set -x"), "traces shell commands"),
])
def test_the_lint_fails_a_workflow_that_could_print_rows(bad, why, tmp_path):
    problems = lint.check_workflow(tmp_path / "offload-bad.yml", bad)
    assert problems and any(why in p for p in problems), problems


def test_the_lint_reads_commands_token_by_token_and_a_hostile_line_is_answered_at_once(tmp_path):
    ok = lint.ALLOWED[0]
    assert ok("python -m finlit.world.offload.client world-betas --runner github --skip-if-fresh-hours 20")
    assert ok("python3 -m finlit.world.offload.client world-betas --dry-run --runner kaggle")
    for bad in ("python -m finlit.world.offload.client world-betas --runner github extra",       # a value with no flag before it
                "python -m finlit.world.offload.client world-betas --runner -x",                  # a value that reads as a flag
                "python -m finlit.world.offload.client world-betas  --runner github",             # a double space
                "python -m finlit.world.offload.client world-betas --runner $(cat rows)",
                "python -m finlit.world.offload.client world-betas; cat rows.json",
                "python -m finlit.world.offload.client"):
        assert not ok(bad), bad
    # the string the code scanner named: under the earlier single regex this took exponential time
    hostile = ["python -m finlit.world.offload.client a- ---" + " --- ---" * n + suffix for n in (25, 5_000) for suffix in ("", " !", "\x00")]
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    t0 = time.thread_time()
    for h in hostile:
        assert not ok(h)
        assert lint.check_workflow(tmp_path / "offload-x.yml", f"on: workflow_dispatch\npermissions:\n  contents: read\njobs:\n  r:\n    steps:\n      - run: {h}\n")
    assert time.thread_time() - t0 < 1.0


def test_the_client_prints_counts_only():
    assert lint.check_client(Path(client.__file__)) == []
    bad = Path(client.__file__).read_text().replace("def run(", "def other():\n    print(1)\n\n\ndef run(", 1)
    p = Path(client.__file__).parent / "_lint_probe.py"
    try:
        p.write_text(bad)
        assert lint.check_client(p)
    finally:
        p.unlink()
    with pytest.raises(ValueError):
        client.say("export", symbol="RELIANCE")                      # a text value that is not one of the fixed words
    with pytest.raises(ValueError):
        client.say("a row: RELIANCE 1.5")
    with pytest.raises(ValueError):
        client.say("compute", rows=[1, 2])
    client.say("compute", rows=3, seconds=0.5, runner="github")


def test_the_client_names_its_run_and_refuses_an_unsafe_address():
    assert client.make_run_id("github", None, {"GITHUB_RUN_ID": "987654", "GITHUB_RUN_ATTEMPT": "2"}) == "github-987654-2"
    assert client.make_run_id("github", None, {"OFFLOAD_RUN_ID": "github-202612072300-abcdef"}) == "github-202612072300-abcdef"
    assert contract.RUN_ID.match(client.make_run_id("kaggle", None, {}))
    with pytest.raises(ValueError):
        client.make_run_id("github", "../etc", {})
    with pytest.raises(SystemExit):
        client.base_url({"OFFLOAD_BASE_URL": "http://finlitventures.com"})
    assert client.base_url({}) == "https://finlitventures.com" and client.base_url({"OFFLOAD_BASE_URL": "http://127.0.0.1:8124/"}) == "http://127.0.0.1:8124"
    assert client.run("world-betas", "github", env={}) == 2           # no secret: not set up, nothing fetched


# ------------------------------------------------------------------------------------------------ the server side (database)
SYMS = {"RELIANCE": 1.2, "TCS": -0.4, "INFY": 0.8, "HDFCBANK": 0.3, "SBIN": 0.0}


async def seed(store, n_days=270):
    days, brent, closes = synthetic(n_days, SYMS)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
        await conn.execute("DELETE FROM world_betas")
        await conn.execute("DELETE FROM macro_points WHERE series = ANY($1)", [f[0] for f in betas.FACTORS.values()])
        await conn.execute("DELETE FROM listing_quotes")
        await conn.copy_records_to_table("price_daily", columns=["symbol", "day", "close"],
                                         records=[(s, d, round(c, 2)) for s, cs in closes.items() for d, c in zip(days, cs)])
        rnd = random.Random(3)
        recs = [("glob.dcoilbrenteu", d, v) for d, v in zip(days, brent)]
        recs += [("glob.dgs10", d, 4 + rnd.gauss(0, .05)) for d in days] + [("glob.dtwexbgs", d, 120 + rnd.gauss(0, .5)) for d in days]
        recs += [("usdinr_d", d, 84 + rnd.gauss(0, .2)) for d in days]
        await conn.copy_records_to_table("macro_points", columns=["series", "d", "v"], records=recs)
        for i, s in enumerate(SYMS):
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2)", s, 1_000_000 - i * 1000)
    return days


@pytest.fixture
async def oapp(store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OFFLOAD_SECRET", KEY)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        yield app


def http(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def export_url(task="world-betas", run="github-1111111-1", exp=None, fmt="json", key=KEY):
    exp = exp or int(time.time()) + 600
    return f"/api/world/offload/export/{task}?{contract.export_query(key.encode(), task, run, exp, fmt)}"


async def post(c, payload, run=None, task="world-betas", key=KEY, ts=None, raw=None):
    run = run or payload["runId"]
    body = raw if raw is not None else gzip.compress(json.dumps(payload).encode())
    h = contract.results_headers(key.encode(), task, run, body, ts)
    enc = {"Content-Encoding": "gzip"} if body[:2] == b"\x1f\x8b" else {}
    return await c.post(f"/api/world/offload/results/{task}", content=body, headers={**h, "Content-Type": "application/json", **enc})


async def computed(c, run):
    r = await c.get(export_url(run=run))
    assert r.status_code == 200 and r.headers["content-type"] == "application/gzip", r.text[:200]
    out = betas.compute(json.loads(gzip.decompress(r.content)))
    out.update(runId=run, runner="github", status="ok", computeSeconds=0.4)
    return out


async def table(store):
    async with store.pool.acquire() as conn:
        return [tuple(r) for r in await conn.fetch("SELECT symbol, factor, win, beta, run_id, computed_at FROM world_betas ORDER BY 1, 2, 3")]


async def ledger_row(store, run):
    async with store.pool.acquire() as conn:
        return dict(await conn.fetchrow("SELECT * FROM offload_runs WHERE run_id = $1", run))


@pytest.mark.asyncio
async def test_the_export_is_signed_gzip_with_every_input_and_enters_the_run(oapp, monkeypatch):
    store = oapp.state.store
    days = await seed(store)
    async with http(oapp) as c:
        r = await c.get(export_url())
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        e = json.loads(gzip.decompress(r.content))
        assert e["task"] == "world-betas" and e["scope"] == "full" and set(e["closes"]) == set(SYMS) and len(e["days"]) == 251
        assert e["days"][-1] == days[-1].isoformat() and set(e["factors"]) == set(betas.FACTORS) and e["runId"] == "github-1111111-1"
        assert all(len(v) == 251 for v in e["closes"].values()) and len(e["factors"]["brent"]["points"]) > 251 and e["lastOkAt"] is None
        row = await ledger_row(store, "github-1111111-1")
        assert row["status"] == "running" and row["inputs_n"] == 5 and row["runner"] == "github" and row["deadline_at"] > row["created_at"]
        csv = gzip.decompress((await c.get(export_url(fmt="csv"))).content).decode().splitlines()
        assert csv[0] == "kind,key,day,value" and any(line.startswith("close,RELIANCE,") for line in csv) and any(line.startswith("factor,brent,") for line in csv)
        # refused: tampered, expired, a secret not set
        assert (await c.get(export_url().replace("github-1111111-1", "github-2222222-1", 1))).status_code == 403
        assert (await c.get(export_url(key="z" * 40))).status_code == 403
        assert (await c.get(export_url(exp=int(time.time()) - 5))).status_code == 410
        assert (await c.get(export_url(task="no-such-task"))).status_code == 404
        monkeypatch.delenv("OFFLOAD_SECRET")
        r = await c.get(export_url())
        assert r.status_code == 503 and "OFFLOAD_SECRET" in r.json()["detail"]


@pytest.mark.asyncio
async def test_results_are_stored_once_per_run_and_a_bad_or_failed_run_leaves_the_previous_results(oapp, monkeypatch):
    store = oapp.state.store
    await seed(store)
    async with http(oapp) as c:
        first = await computed(c, "github-1111111-1")
        r = await post(c, first)
        assert r.status_code == 200 and r.json()["status"] == "stored" and r.json()["rows"] == len(first["rows"]) == 5 * 4 * 2
        before = await table(store)
        assert {x[0] for x in before} == set(SYMS) and {x[4] for x in before} == {"github-1111111-1"}
        row = await ledger_row(store, "github-1111111-1")
        assert row["status"] == "ok" and row["rows"] == 40 and row["compute_s"] == pytest.approx(0.4) and row["scope"] == "full"
        # the same run id again: one write (the rows, their run and their time are unchanged)
        r = await post(c, first)
        assert r.status_code == 200 and r.json()["status"] == "duplicate" and await table(store) == before
        # a second run whose results fail the schema: refused, recorded, nothing changes
        second = await computed(c, "github-2222222-1")
        bad = {**second, "rows": second["rows"][:-1] + [["TCS", "brent", 250, 0.5, 1.7, 250]]}
        r = await post(c, bad)
        assert r.status_code == 422 and "corr" in r.json()["detail"] and await table(store) == before
        assert (await ledger_row(store, "github-2222222-1"))["status"] == "rejected"
        for broken, word in (({**second, "columns": ["a"]}, "columns"), ({**second, "rows": []}, "no rows"),
                             ({**second, "rows": second["rows"] + [second["rows"][0]]}, "duplicate"),
                             ({**second, "rows": [["RELIANCE; DROP", "brent", 60, 1, 0.5, 60]]}, "symbol"),
                             ({**second, "rows": [["TCS", "gold", 60, 1, 0.5, 60]]}, "factor"),
                             ({**second, "rows": [["TCS", "brent", 60, float("nan"), 0.5, 60]]}, "beta"),
                             ({**second, "asOf": "2099-01-01"}, "future")):
            r = await post(c, broken)
            assert r.status_code == 422 and word in r.json()["detail"], (word, r.text)
        assert await table(store) == before
        # partial: a full run that covers too few of the companies it was given
        part = {**second, "rows": [r_ for r_ in second["rows"] if r_[0] == "TCS"]}
        r = await post(c, part)
        assert r.status_code == 422 and "partial: 1 of 5" in r.json()["detail"] and await table(store) == before
        # the runner reports a failure: recorded, nothing written
        r = await post(c, {"task": "world-betas", "runId": "github-3333333-1", "runner": "github", "status": "failed", "error": "compute failed: MemoryError"})
        assert r.json()["status"] == "recorded" and (await ledger_row(store, "github-3333333-1"))["status"] == "failed" and await table(store) == before
        # a write that fails half-way is rolled back: every previous row stays
        real = tasks.write_betas

        async def half(conn, rows, as_of, run_id, scope):
            await real(conn, rows[:3], as_of, run_id, scope)
            raise RuntimeError("disk full")
        spec = tasks.TASKS["world-betas"]
        monkeypatch.setitem(tasks.TASKS, "world-betas", replace(spec, write=half))
        r = await post(c, second)
        monkeypatch.setitem(tasks.TASKS, "world-betas", spec)
        assert r.status_code == 500 and await table(store) == before
        assert "previous results stay" in (await ledger_row(store, "github-2222222-1"))["error"]
        # then the good results of the same run: stored, replacing the table in one go
        r = await post(c, second)
        assert r.json()["status"] == "stored" and {x[4] for x in await table(store)} == {"github-2222222-1"}
        # an older run arriving after a newer one's results: refused
        third = {**first, "runId": "github-0000001-1"}
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO offload_runs (run_id, task, runner, status, created_at) VALUES ('github-0000001-1', 'world-betas', 'github', 'expired', now() - interval '2 days')")
        r = await post(c, third)
        assert r.status_code == 409 and {x[4] for x in await table(store)} == {"github-2222222-1"}


@pytest.mark.asyncio
async def test_the_results_route_refuses_unsigned_replayed_and_mismatched_posts(oapp, monkeypatch):
    store = oapp.state.store
    await seed(store)
    async with http(oapp) as c:
        good = await computed(c, "github-1111111-1")
        assert (await post(c, good, key="z" * 40)).status_code == 401
        r = await post(c, good, ts=time.time() - 400)
        assert r.status_code == 401 and "five-minute" in r.json()["detail"]
        assert (await post(c, good, run="github-9999999-1")).status_code == 400               # signed for one run, the body names another
        assert (await post(c, {**good, "task": "other"})).status_code == 400
        r = await c.post("/api/world/offload/results/world-betas", content=b"{}")
        assert r.status_code == 401
        assert (await post(c, good, raw=b"not json at all")).status_code == 400
        assert await table(store) == []
        # a large signed post passes the API's 64 KB body limit (the route's own limit is 8 MB)
        big = {**good, "pad": "x" * 300_000}
        r = await post(c, big, raw=json.dumps(big).encode())
        assert r.status_code == 200 and r.json()["status"] == "stored"
        monkeypatch.delenv("OFFLOAD_SECRET")
        assert (await post(c, good)).status_code == 503


# ------------------------------------------------------------------------------------------------ the dispatcher
# Fixed clocks: nothing below reads the wall clock (CI ran at 00:00 UTC on 7 Dec 2026 while an earlier version of the dispatch test took
# today at 17:40 UTC; the ledger then stamped created_at with the database's clock, so the expired run looked 18 hours old and was dispatched again).
NIGHT = datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc)     # 02:30 IST on 8 Dec; tonight began at 23:00 IST (17:30 UTC)
DAY = datetime(2026, 12, 8, 6, 30, tzinfo=timezone.utc)       # 12:00 IST, the day after that night
NEXT_NIGHT = datetime(2026, 12, 8, 17, 31, tzinfo=timezone.utc)   # 23:01 IST on 8 Dec


def _f(runs=(), now=NIGHT):
    rs = sorted(runs, key=lambda r: r["created_at"], reverse=True)
    ok = [r for r in rs if r["status"] == "ok"]
    return {"runs": rs, "lastOk": ok[0] if ok else None, "lastFull": next((r for r in ok if r["scope"] == "full"), None),
            "open": next((r for r in rs if r["status"] in ledger.OPEN), None)}


def _r(status, hours_ago, runner="github", scope="full", deadline_h=None, now=NIGHT):
    t = now - timedelta(hours=hours_ago)
    return {"run_id": f"{runner}-x{hours_ago}", "status": status, "runner": runner, "scope": scope, "created_at": t, "finished_at": t,
            "deadline_at": (now + timedelta(hours=deadline_h)) if deadline_h is not None else None}


def test_dispatch_only_in_the_night_window_once_a_night_and_fallback_after_the_runner_had_its_chance():
    spec = tasks.TASKS["world-betas"]
    assert dispatch.night_start(NIGHT) == datetime(2026, 12, 7, 17, 30, tzinfo=timezone.utc) == dispatch.night_start(DAY)
    assert dispatch.night_start(NEXT_NIGHT) == datetime(2026, 12, 8, 17, 30, tzinfo=timezone.utc)
    assert dispatch.decide(spec, _f(), NIGHT, night=True) == "dispatch"
    assert dispatch.decide(spec, _f(), DAY, night=False) == "wait"                                   # never by day
    assert dispatch.decide(spec, _f([_r("ok", 4)]), NIGHT, True) == "fresh"
    assert dispatch.decide(spec, _f([_r("ok", 26)]), NIGHT, True) == "dispatch"                      # yesterday's: send tonight's
    assert dispatch.decide(spec, _f([_r("dispatched", 0.5, deadline_h=2)]), NIGHT, True) == "outstanding"
    assert dispatch.decide(spec, _f([_r("expired", 3)]), NIGHT, True) == "fallback"
    assert dispatch.decide(spec, _f([_r("not-sent", 0.1)]), NIGHT, True) == "fallback"
    assert dispatch.decide(spec, _f([_r("ok", 2, runner="server", scope="reduced"), _r("expired", 3)]), NIGHT, True) == "wait"   # fallback done
    assert dispatch.decide(spec, _f([_r("skipped", 1)]), NIGHT, True) == "dispatch"                  # a skipped backup run is no attempt
    assert dispatch.decide(spec, _f([_r("expired", 4)]), NIGHT, True) == "dispatch"                  # 22:30 IST: last night's attempt
    # the day after: last night's miss still gets its reduced version, and nothing is dispatched until 23:00 IST
    missed = _r("expired", 3)
    assert dispatch.decide(spec, _f([missed], DAY), DAY, False) == "fallback"
    reduced = {**_r("ok", 0, runner="server", scope="reduced", now=DAY), "run_id": "server-x"}
    assert dispatch.decide(spec, _f([reduced, missed], DAY), DAY, False) == "wait"
    assert dispatch.decide(spec, _f([reduced, missed], NEXT_NIGHT), NEXT_NIGHT, True) == "dispatch"   # the next night: the runner again
    assert dispatch.decide(spec, _f(), DAY, False, force="dispatch") == "dispatch"


@pytest.mark.parametrize("start", [
    datetime(2026, 12, 7, 17, 30, tzinfo=timezone.utc),    # 23:00 IST, the window opens
    datetime(2026, 12, 7, 18, 29, tzinfo=timezone.utc),    # 23:59 IST
    datetime(2026, 12, 7, 18, 31, tzinfo=timezone.utc),    # 00:01 IST
    datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc),     # 02:30 IST: the deadline falls just after 00:00 UTC
    datetime(2026, 12, 7, 23, 29, tzinfo=timezone.utc),    # 04:59 IST: the last minute of the window
    datetime(2027, 3, 1, 18, 0, tzinfo=timezone.utc),      # another month, far from the clock the suite runs at
], ids=["2300ist", "2359ist", "0001ist", "0230ist", "0459ist", "march"])
def test_a_missed_deadline_falls_back_once_and_the_runner_is_not_sent_again_that_night(start):
    from finlit.jobs.schedule import window_open
    spec = tasks.TASKS["world-betas"]
    runs = []
    assert window_open("NIGHT", start) and dispatch.decide(spec, _f(runs, start), start, True) == "dispatch"
    sent = {"run_id": "github-1", "status": "dispatched", "runner": "github", "scope": "full", "created_at": start, "finished_at": None,
            "deadline_at": start + timedelta(minutes=spec.deadline_min)}
    runs.append(sent)
    for later in (30, 179):
        t = start + timedelta(minutes=later)
        assert dispatch.decide(spec, _f(runs, t), t, window_open("NIGHT", t)) == "outstanding"
    t = start + timedelta(minutes=spec.deadline_min + 1)
    runs[0] = {**sent, "status": "expired", "finished_at": t}
    assert dispatch.decide(spec, _f(runs, t), t, window_open("NIGHT", t)) == "fallback"
    runs.append({"run_id": "server-1", "status": "ok", "runner": "server", "scope": "reduced", "created_at": t, "finished_at": t, "deadline_at": None})
    nxt = dispatch.night_start(start) + timedelta(days=1)            # 23:00 IST the next evening
    u = t
    while u < nxt:                                                   # every job run until then: nothing more
        assert dispatch.decide(spec, _f(runs, u), u, window_open("NIGHT", u)) == "wait", u
        u += timedelta(minutes=30)
    assert dispatch.decide(spec, _f(runs, nxt), nxt, True) == "dispatch"


def test_the_job_is_registered_with_its_limit_policy_and_command():
    job = next(j for j in build_jobs({}) if j.name == "offload-dispatch")
    assert job.args == ("offload-dispatch", "--max-minutes", "3") and job.max_runtime_min == 8 and job.interval_min == 30 and job.cls == "light"
    assert job.gate is None and LIMIT_POLICY["offload-dispatch"].startswith("deadline:") and job.deploy_hold_exempt
    from finlit import worker
    assert worker.build_parser().parse_args(["offload-dispatch", "--max-minutes", "3"]).cmd == "offload-dispatch"


class FakeGitHub:
    def __init__(self, code=204):
        self.code, self.calls = code, []

    def transport(self):
        def handle(req):
            self.calls.append((str(req.url), dict(req.headers), json.loads(req.content)))
            return httpx.Response(self.code)
        return httpx.AsyncClient(transport=httpx.MockTransport(handle))


@pytest.mark.asyncio
async def test_no_key_is_reported_cleanly_and_the_server_runs_the_reduced_version(store, monkeypatch):  # noqa: F811
    await seed(store)
    # own-embed-learn first: monkeypatch puts them back last-deleted first, so ORDER stays news-sentiment, own-embed-learn for later tests
    monkeypatch.delitem(tasks.TASKS, "own-embed-learn")                  # the same job's other task (task #899) has its own test
    monkeypatch.delitem(tasks.TASKS, "news-sentiment")                   # the same job's other task (task #899) has its own test
    monkeypatch.setitem(tasks.TASKS, "world-betas", replace(tasks.TASKS["world-betas"], fallback_limit=2))
    res = await dispatch.run(store, now=NIGHT, env={"OFFLOAD_SECRET": KEY}, job="offload-dispatch")
    t = res["tasks"]["world-betas"]
    assert res["status"] == "partial" and t["sent"] is False and t["why"].startswith("no-key: OFFLOAD_GH_TOKEN is not set")
    assert "no-key" in res["error"] and "the server computed" in res["error"]
    assert t["fallback"]["status"] == "stored" and t["fallback"]["rows"] == 2 * 4 * 2
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT runner, scope, status, error FROM offload_runs ORDER BY created_at, (runner = 'server'), run_id")
        held = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM world_betas")}
    assert [(r["runner"], r["status"]) for r in rows] == [("github", "not-sent"), ("server", "ok")] and rows[1]["scope"] == "reduced"
    assert held == {"RELIANCE", "TCS"}                                    # the two largest by market value
    # the public jobs page says so as degraded, without the setting's name (the Console and the admin alert name it)
    body = await jobs_status.build(store, store.redis, NIGHT + timedelta(minutes=5), {})
    row = {j["name"]: j for j in body["jobs"]}["world-betas"]
    assert row["state"] == "degraded" and row["reason"].startswith("no-key: a key is not set on the server") and "the server computed" in row["reason"]
    assert "token" not in json.dumps(body).lower() and "secret" not in json.dumps(body).lower()
    assert "OFFLOAD_GH_TOKEN" in (await ledger.alerts(store.pool, NIGHT + timedelta(minutes=5)))[0][2]
    # the next run of the job the same night: nothing more to do
    res = await dispatch.run(store, now=NIGHT + timedelta(minutes=30), env={"OFFLOAD_SECRET": KEY}, job="offload-dispatch")
    assert res["tasks"]["world-betas"]["action"] == "wait" and res["status"] == "ok"
    # no secret either: the same clean reason names it
    assert (await dispatch.send(tasks.TASKS["world-betas"], "github-1-abcdef", {"OFFLOAD_GH_TOKEN": "t"})).startswith("no-key: OFFLOAD_SECRET")


@pytest.mark.asyncio
async def test_nights_without_the_key_stay_degraded_and_never_count_as_failing(store, monkeypatch):  # noqa: F811
    # found live on 10 Dec 2026: world-betas was listed under "failing" after four nights without the GitHub key, although every night's reduced
    # results were stored; a missing key is an owner step (the reason and the admin alert name it), not a runner failing
    await seed(store)
    monkeypatch.setitem(tasks.TASKS, "world-betas", replace(tasks.TASKS["world-betas"], fallback_limit=2))
    for night in range(4):                                   # Tuesday to Friday, 02:30 IST
        res = await dispatch.run(store, now=NIGHT + timedelta(days=night), env={"OFFLOAD_SECRET": KEY}, job="offload-dispatch")
        assert res["status"] == "partial" and res["tasks"]["world-betas"]["why"].startswith("no-key")
    async with store.pool.acquire() as conn:
        sent = await conn.fetch("SELECT status FROM offload_runs WHERE task = 'world-betas' AND runner = 'github'")
    assert [r["status"] for r in sent] == ["not-sent"] * 4
    when = NIGHT + timedelta(days=3, minutes=5)
    body = await jobs_status.build(store, store.redis, when, {})
    row = {j["name"]: j for j in body["jobs"]}["world-betas"]
    assert row["state"] == "degraded" and row["consecutiveFailures"] == 0 and "world-betas" not in body["failing"]
    assert row["reason"].startswith("no-key: a key is not set on the server")
    # a runner that was asked and failed still counts: three GitHub refusals in a row make it failing
    async with store.pool.acquire() as conn:
        for k in range(3):
            await conn.execute("INSERT INTO offload_runs (run_id, task, runner, status, created_at, error) VALUES ($1, 'world-betas', 'github', "
                               "'not-sent', $2, 'GitHub answered 401')", f"github-{9000000 + k}-1", when + timedelta(hours=k + 1))
    body = await jobs_status.build(store, store.redis, when + timedelta(hours=4), {})
    row = {j["name"]: j for j in body["jobs"]}["world-betas"]
    assert row["consecutiveFailures"] == 3 and "world-betas" in body["failing"]


@pytest.mark.asyncio
@pytest.mark.parametrize("now", [
    datetime(2026, 12, 7, 17, 40, tzinfo=timezone.utc),    # 23:10 IST (the clock CI ran this with, at 00:00 UTC)
    datetime(2026, 12, 7, 18, 29, tzinfo=timezone.utc),    # 23:59 IST
    datetime(2026, 12, 7, 18, 31, tzinfo=timezone.utc),    # 00:01 IST
    datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc),     # 02:30 IST: the deadline passes just after 00:00 UTC
], ids=["2310ist", "2359ist", "0001ist", "0230ist"])
async def test_dispatch_calls_workflow_dispatch_with_the_run_id_and_a_missed_deadline_falls_back(store, now, monkeypatch):  # noqa: F811
    await seed(store)
    # own-embed-learn first: monkeypatch puts them back last-deleted first, so ORDER stays news-sentiment, own-embed-learn for later tests
    monkeypatch.delitem(tasks.TASKS, "own-embed-learn")                  # sent by the same job (task #899): its own test
    monkeypatch.delitem(tasks.TASKS, "news-sentiment")                   # sent from 00:30 IST by the same job (task #899): its own test
    gh = FakeGitHub(204)
    env = {"OFFLOAD_SECRET": KEY, "OFFLOAD_GH_TOKEN": "ghp_test"}
    async with gh.transport() as cl:
        res = await dispatch.run(store, now=now, env=env, client=cl, job="offload-dispatch")
    t = res["tasks"]["world-betas"]
    assert res["status"] == "ok" and t["action"] == "dispatch" and t["sent"] is True
    url, headers, body = gh.calls[0]
    assert url == "https://api.github.com/repos/Yusra-Khan532/Financial-Portfolio/actions/workflows/offload-world-betas.yml/dispatches"
    assert headers["authorization"] == "Bearer ghp_test" and body == {"ref": "main", "inputs": {"run_id": t["runId"]}}
    row = await ledger_row(store, t["runId"])
    assert row["status"] == "dispatched" and row["deadline_at"] - row["dispatched_at"] == timedelta(minutes=180)
    # within the deadline: left alone (no second dispatch)
    async with gh.transport() as cl:
        assert (await dispatch.run(store, now=now + timedelta(minutes=30), env=env, client=cl, job="offload-dispatch"))["tasks"]["world-betas"]["action"] == "outstanding"
    # after the deadline with no results: expired, and the reduced version runs on the server
    res = await dispatch.run(store, now=now + timedelta(minutes=181), env=env, job="offload-dispatch")
    t2 = res["tasks"]["world-betas"]
    assert t2["expired"] == [t["runId"]] and t2["action"] == "fallback" and t2["fallback"]["status"] == "stored" and res["status"] == "partial"
    assert (await ledger_row(store, t["runId"]))["status"] == "expired"
    assert (await ledger_row(store, t["runId"]))["created_at"] == now                 # the job's clock, not the database's
    # the next job runs that night and the day after: the runner is not sent again, the reduced version is not recomputed
    for later in (211, 241, 600, 900):
        async with gh.transport() as cl:
            r = await dispatch.run(store, now=now + timedelta(minutes=later), env=env, client=cl, job="offload-dispatch")
        assert r["tasks"]["world-betas"]["action"] == "wait" and r["status"] == "ok", later
    assert len(gh.calls) == 1
    # GitHub refusing the token: not sent, with the reason, and the fallback
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM offload_runs")
    async with FakeGitHub(401).transport() as cl:
        res = await dispatch.run(store, now=now, env=env, client=cl, job="offload-dispatch")
    assert "HTTP 401" in res["tasks"]["world-betas"]["why"] and res["tasks"]["world-betas"]["fallback"]["status"] == "stored"


# ------------------------------------------------------------------------------------------------ the ledger on the jobs page, freshness and alerts
@pytest.mark.asyncio
async def test_offloaded_tasks_appear_in_jobs_status_with_freshness_and_alerts(oapp):
    store = oapp.state.store
    await seed(store)
    now = datetime.now(timezone.utc)
    body = await jobs_status.build(store, store.redis, now, {})
    row = {j["name"]: j for j in body["jobs"]}["world-betas"]
    assert row["class"] == "offload" and row["runner"] == "github" and row["offloaded"] and body["offloaded"] == ["world-betas", "factor-betas", "analog-stats", "own-writer",
                                                                                                                "deep-writer", "news-sentiment", "own-embed-learn"]
    assert row["state"] == "idle" and "first run" in row["reason"] and not row["overdue"] and "world-betas" not in body["overdue"]
    assert {j["name"] for j in body["jobs"]} >= {"offload-dispatch", "world-sources"}
    async with http(oapp) as c:
        good = await computed(c, "github-1111111-1")
        assert (await post(c, good)).json()["status"] == "stored"
        body = await jobs_status.build(store, store.redis, datetime.now(timezone.utc), {})
        row = {j["name"]: j for j in body["jobs"]}["world-betas"]
        assert row["state"] == "idle" and row["rows"] == 40 and row["lastSuccessAt"] and row["late"] is False and row["slaHours"] == 30
        async with store.pool.acquire() as conn:
            f = await ledger.freshness_facts(conn)
        ds = ledger.judge(f, datetime.now(timezone.utc))[0]
        assert ds.key == "offload_world_betas" and ds.status == "fresh" and ds.jobs == ["offload-dispatch"]
        assert await ledger.alerts(store.pool, datetime.now(timezone.utc)) == []
        # a failed run: the previous results stay, the dataset turns late at once, the job row says failed, an alert is raised
        r = await post(c, {"task": "world-betas", "runId": "github-2222222-1", "runner": "github", "status": "failed", "error": "compute failed: ValueError"})
        assert r.json()["status"] == "recorded" and len(await table(store)) == 40
        async with store.pool.acquire() as conn:
            f = await ledger.freshness_facts(conn)
        ds = ledger.judge(f, datetime.now(timezone.utc))[0]
        assert ds.status == "late" and "stay in place" in ds.detail and "compute failed" in ds.detail
        body = await jobs_status.build(store, store.redis, datetime.now(timezone.utc), {})
        row = {j["name"]: j for j in body["jobs"]}["world-betas"]
        assert row["state"] == "failed" and "previous results stay in place" in row["reason"] and row["consecutiveFailures"] == 1
        al = await ledger.alerts(store.pool, datetime.now(timezone.utc))
        assert al and al[0][0] == "offload:world-betas" and "stay in place" in al[0][2]
        # two days later with nothing new: stale (the supervisor forces offload-dispatch) and the job row is overdue
        later = datetime.now(timezone.utc) + timedelta(hours=60)
        assert ledger.judge(f, later)[0].status == "stale"
        body = await jobs_status.build(store, store.redis, later, {})
        assert "world-betas" in body["overdue"] and body["healthy"] is False
        # a new full run: the alert ends and the data is fresh again
        good2 = await computed(c, "github-3333333-1")
        assert (await post(c, good2)).json()["status"] == "stored"
        assert await ledger.alerts(store.pool, datetime.now(timezone.utc)) == []


@pytest.mark.asyncio
async def test_a_dispatched_run_lands_and_the_next_page_load_shows_it(oapp):
    """The proof of the spec: the Console's Offloaded work (the next page load) reads the results a run just wrote."""
    store = oapp.state.store
    await seed(store)
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=oapp), base_url="http://test")
    await signup(oapp, c, "offload-admin@example.com")
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET role = 'admin' WHERE lower(email) = 'offload-admin@example.com'")
    r = await login(c, "offload-admin@example.com")
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    async with http(oapp) as anon:
        assert (await anon.get("/api/world/admin/offload")).status_code in (401, 403)
        v = (await c.get("/api/world/admin/offload")).json()
        t = v["tasks"][0]
        assert t["name"] == "world-betas" and t["results"]["rows"] == 0 and t["runs"] == [] and v["setup"] == {
            "secret": True, "dispatchKey": False, "repo": "Yusra-Khan532/Financial-Portfolio", "ref": "main"}
        good = await computed(anon, "github-4444444-1")
        assert (await post(anon, good)).json()["status"] == "stored"
    v = (await c.get("/api/world/admin/offload")).json()
    t = v["tasks"][0]
    assert t["results"]["rows"] == 40 and t["results"]["companies"] == 5 and t["results"]["fullCompanies"] == 5
    assert t["runs"][0]["runId"] == "github-4444444-1" and t["runs"][0]["status"] == "ok" and t["runs"][0]["inputs"] == 5
    brent = next(e for e in t["results"]["examples"] if e["factor"] == "brent")
    assert brent["highest"][0]["symbol"] == "RELIANCE" and brent["highest"][0]["corr"] == pytest.approx(1.0, abs=1e-3)
    # an administrator can run the reduced version now (audit log), and dispatching without a key says why
    r = (await c.post("/api/world/admin/offload/world-betas/fallback")).json()
    assert r["tasks"]["world-betas"]["fallback"]["status"] == "stored"
    r = (await c.post("/api/world/admin/offload/world-betas/dispatch")).json()
    assert r["tasks"]["world-betas"]["why"].startswith("no-key")
    assert (await c.post("/api/world/admin/offload/nope/dispatch")).status_code == 404
    await c.aclose()


@pytest.mark.parametrize("first", ["tasks", "analog_tasks", "writer_tasks", "deep_writer_tasks", "dispatch"])
def test_offload_task_order_does_not_depend_on_which_module_is_imported_first(first):
    """analog-stats and own-writer register themselves; importing analog_tasks first used to put own-writer before analog-stats, so
    /api/jobs/status and the Console listed them in a different order depending on what a process (or an earlier test) had imported."""
    import subprocess
    import sys
    code = (f"import importlib; importlib.import_module('finlit.world.offload.{first}'); "
            "from finlit.world.offload.tasks import TASKS, ORDER; print(','.join(TASKS)); print(','.join(ORDER))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120,
                         cwd=str(Path(__file__).resolve().parents[1]))
    assert out.returncode == 0, out.stderr[-2000:]
    got, order = out.stdout.strip().splitlines()
    assert got.split(",") == ["world-betas", "factor-betas", "analog-stats", "own-writer", "deep-writer", "news-sentiment", "own-embed-learn"]
    assert got == order


def test_deep_writer_log_counts_docs_written_held_and_dropped_by_reason():
    """Task #862 (27 Dec 2026): the deep-writer's log read 'symbols=0' and 'rows=0' every run, its export and payload having docs, not closes or
    rows. It now prints the docs named, written, held (and slots held) and dropped by each reason; the other tasks keep their counts."""
    from finlit.world.offload import client, deep_writer
    assert client.export_counts(deep_writer.TASK, {"docs": [{"doc_id": "a"}, {"doc_id": "b"}, {"doc_id": "c"}]}) == {"docs": 3}
    payload = {"docs": [{"doc_id": "a", "held": {}}, {"doc_id": "b", "held": {"s1": ["why"], "s2": ["why"]}}], "dropped": {"time": 1}}
    got = client.compute_counts(deep_writer.TASK, payload)
    assert got == {"docs": 2, "written": 1, "held": 1, "held_slots": 2, "dropped": 1, "dropped_time": 1, "dropped_refused": 0,
                   "dropped_facts": 0, "dropped_other": 0}
    client.say("compute", **got, seconds=1.0)              # counts only: say() accepts every value
    assert client.compute_counts("world-betas", {"rows": [1, 2], "dropped": {"x": 1}}) == {"rows": 2, "dropped": 1}
    assert client.export_counts("world-betas", {"closes": {"A": [1]}, "days": [1, 2]})["symbols"] == 1
