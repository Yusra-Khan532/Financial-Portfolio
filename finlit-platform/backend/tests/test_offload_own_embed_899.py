"""Task #899 (the coordinator's item 2, 22 Dec 2026): own-embed's free Learn pieces offloaded to GitHub's free machines, on the own-writer pattern.

The server exports the free Learn pieces its own-embed job would make next (id, the sha of the words read, context line and text: text every
reader may open, never a paid section or a member's data); the runner rebuilds the server's model, checked by its file's SHA-256, and makes the
vectors with the server's own code for at most ten minutes; the results route checks the shape, the model and every window, and stores each
piece's vectors as the night job does (ownvec.store_packed), only while the piece is free and its words are the ones read; the same run twice is
one write. The night job is the fallback: it leaves the free pieces out only while the offload's results are inside their 30-hour promise AND
at most one offload run's pieces wait; with more waiting it reads every piece from the other end. The workflow passes the public-logs lint and
runs at most 20 minutes.
"""
import base64
import gzip
import io
import json
import re
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from finlit.ask import ownvec as OV
from finlit.jobs import probes, registry
from finlit.world.offload import client, dispatch, embed_runner as R, embed_tasks as ET, ledger, lint, tasks
from finlit.world.offload.tasks import Rejected
from test_integration import store  # noqa: F401  (fixture)
from test_ownvec_759 import FakeEncoder

ROOT = Path(__file__).resolve().parents[3]
FLOW = ROOT / ".github" / "workflows" / "offload-own-embed.yml"
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = date.today()
SHA = "ab" * 32
MODEL = {"version": FakeEncoder.version, "sha256": SHA}


def _vec(i=0):
    v = np.zeros(OV.DIMS, dtype=np.float32)
    v[i] = 1.0
    return base64.b64encode(OV.pack(v)).decode()


def _row(ref="B05#glance~1", sha="0123456789abcdef", v=None):
    return {"id": ref, "sha": sha, "v": [_vec()] if v is None else v}


def _payload(rows, items=None, **over):
    p = {"task": ET.TASK, "asOf": TODAY.isoformat(), "items": len(rows) if items is None else items, "model": MODEL["version"], "modelSha256": SHA,
         "rows": rows}
    p.update(over)
    return p


def _validate(p, n):
    old = ET.server_model
    ET.server_model = lambda: MODEL
    try:
        return ET.validate_own_embed(p, n)
    finally:
        ET.server_model = old


# ------------------------------------------------------------------------------------------------ the task, its job and its schedule
def test_the_task_is_registered_for_github_with_its_workflow_the_dispatch_job_and_a_fallback_that_stores_nothing():
    spec = tasks.TASKS[ET.TASK]
    assert spec.runner == "github" and spec.workflow == FLOW.name and FLOW.is_file() and spec.job == "offload-dispatch"
    assert spec.fallback_limit == 0 and spec.fresh_h == ET.OFFLOAD_PROMISE_H == 30.0
    assert list(tasks.TASKS)[-1] == ET.TASK
    assert client.COMPUTE[ET.TASK] is R.compute and "embed_runner.py" in lint.QUIET_FILES
    job = registry.by_name({})["own-embed"]
    assert job.probe == "own-embed" and "own-embed" in probes.build(object()) and "own-embed-learn" in job.what


def test_the_workflow_passes_the_lint_runs_at_most_20_minutes_and_needs_no_new_secret():
    text = FLOW.read_text()
    assert lint.check_workflow(FLOW) == [] and lint.check_all() == []
    assert re.search(r"^\s+timeout-minutes: 20$", text, re.M)
    assert set(re.findall(r"secrets\.([A-Z0-9_]+)", text)) == {"OFFLOAD_SECRET"} and set(re.findall(r"vars\.([A-Z0-9_]+)", text)) == {"FINLIT_SITE_URL"}
    assert '{cron: "35 23 * * *"}' in text
    assert "client own-embed-learn --runner github --skip-if-fresh-hours 20" in text
    assert "finlit-platform/backend/scripts" in text and "finlit-platform/backend/finlit/ask" in text   # the export script and ownvec
    req = (Path(R.__file__).parent / "runners" / "embed-requirements.txt").read_text()
    docker = (ROOT / "finlit-platform" / "Dockerfile").read_text()
    pins = re.findall(r"^([a-z]+==[0-9.]+)$", req, re.MULTILINE)
    assert len(pins) == 4 and all(p in docker for p in pins)


def test_the_runner_module_prints_nothing_of_its_own(tmp_path):
    assert lint.check_quiet(Path(R.__file__)) == []
    bad = tmp_path / "embed_runner.py"
    bad.write_text(Path(R.__file__).read_text() + "\nprint('a Learn piece')\n")
    assert lint.check_quiet(bad)


# ------------------------------------------------------------------------------------------------ the runner's part
def test_the_runner_makes_each_pieces_windows_with_the_servers_code_and_an_empty_piece_still_gets_a_row():
    enc = FakeEncoder()
    export = {"asOf": "2026-12-22", "model": MODEL["version"], "modelSha256": SHA,
              "items": [{"id": "A#x~1", "sha": "0" * 16, "c": "FinLit Learn: Banks", "t": "Deposits and loans; GNPA fell"},
                        {"id": "A#x~2", "sha": "1" * 16, "c": "FinLit Learn: Banks", "t": ""}]}
    out = R.compute(export, encoder=enc)
    assert [r["id"] for r in out["rows"]] == ["A#x~1", "A#x~2"] and out["made"] == 2 and out["windows"] == 2 and out["budgetHit"] is False
    want = OV.pack(enc.embed_windows(enc.windows_of("FinLit Learn: Banks", "Deposits and loans; GNPA fell"))[0])
    assert base64.b64decode(out["rows"][0]["v"][0]) == want       # exactly what the night job would pack
    rows, _, scope = _validate(dict(out), 2)
    assert scope == "full" and len(rows) == 2 and rows[0][2] == [want]


def test_the_runner_stops_at_its_time_budget():
    ticks = iter([0.0, 0.0, 0.0, 700.0])
    items = [{"id": f"A#x~{i}", "sha": "0" * 16, "c": "", "t": "loan"} for i in range(5)]
    out = R.compute({"asOf": "2026-12-22", "items": items}, encoder=FakeEncoder(), clock=lambda: next(ticks), budget_s=600)
    assert out["budgetHit"] is True and out["made"] == 2 and out["items"] == 5


def test_the_runner_refuses_a_model_file_other_than_the_servers(tmp_path):
    (tmp_path / "model.onnx").write_bytes(b"not the server's model")
    with pytest.raises(ValueError, match="does not match"):
        R.ready(tmp_path, SHA)


def test_the_servers_own_fallback_computes_nothing_and_is_a_reduced_run(monkeypatch):
    out = R.compute({"asOf": "2026-12-22", "items": [], "nothing": "x"})
    assert out["rows"] == [] and out["fallback"] is True
    monkeypatch.setattr(ET, "server_model", lambda: None)
    assert ET.validate_own_embed(out, 0) == ([], date(2026, 12, 22), "reduced")
    with pytest.raises(Rejected, match="stores nothing"):
        ET.validate_own_embed(dict(out, rows=[_row()]), 0)


def test_the_client_log_holds_counts_only_never_a_piece(monkeypatch):
    export = {"task": ET.TASK, "asOf": "2026-12-22", "model": MODEL["version"], "modelSha256": SHA,
              "items": [{"id": "SECRETPIECE#x~1", "sha": "0" * 16, "c": "FinLit Learn: Banks", "t": "Deposits grew"}]}
    posted = []
    monkeypatch.setattr(client, "fetch_export", lambda base, key, task, rid, sleep=None: export)
    monkeypatch.setattr(client, "post", lambda base, key, task, rid, payload, sleep=None: posted.append(payload) or {"status": "stored", "rows": 1})
    monkeypatch.setitem(client.COMPUTE, ET.TASK, lambda e: R.compute(e, encoder=FakeEncoder()))
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert client.run(ET.TASK, "github", run_id="github-1-1", env={"OFFLOAD_SECRET": "k" * 40}) == 0
    log = buf.getvalue()
    assert "items=1" in log and "stored rows=1" in log and "SECRETPIECE" not in log and "Deposits" not in log
    assert posted[0]["rows"][0]["id"] == "SECRETPIECE#x~1"


# ------------------------------------------------------------------------------------------------ the results route's checks
@pytest.mark.parametrize("p, n, why", [
    (_payload([_row()], model="other-v1"), 1, "another model"),
    (_payload([_row()], modelSha256="cd" * 32), 1, "another model"),
    (_payload([_row()]), 5, "items answered"),
    (_payload([_row(), _row()]), 2, "repeated"),
    (_payload([_row(ref="../etc")]), 1, "id"),
    (_payload([_row(ref=5)]), 1, "id"),
    (_payload([_row(sha="XYZ")]), 1, "sha"),
    (_payload([_row(v=[])]), 1, "windows"),
    (_payload([_row(v=[_vec()] * 7)]), 1, "windows"),
    (_payload([_row(v=["***"])]), 1, "base64"),
    (_payload([_row(v=[base64.b64encode(b"\x01" * 383).decode()])]), 1, "384 bytes"),
    (_payload([_row(v=[base64.b64encode(b"\x01" * 384).decode()])]), 1, "unit vector"),
    (_payload(["x"]), 1, "not an object"),
    (_payload([_row()], asOf="soon"), 1, "asOf"),
])
def test_results_of_the_wrong_shape_or_another_model_are_refused_whole(p, n, why):
    with pytest.raises(Rejected, match=why):
        _validate(p, n)


def test_nothing_is_accepted_without_a_server_model(monkeypatch):
    monkeypatch.setattr(ET, "server_model", lambda: None)
    with pytest.raises(Rejected, match="no embedding model"):
        ET.validate_own_embed(_payload([_row()]), 1)


# ------------------------------------------------------------------------------------------------ against Postgres
DOC = "T899E"


@pytest.fixture
def only_mine(monkeypatch):
    """The night job and the export read only this test's pieces: a test database also holds the whole Learn library (26,000 pieces), which
    the job would otherwise make first, for minutes."""
    orig = OV.pending_learn

    async def mine(conn, model, limit, mode="all"):
        return [r for r in await orig(conn, model, 100_000, mode) if r["doc_id"] == DOC][:limit]
    monkeypatch.setattr(OV, "pending_learn", mine)


async def _clean(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM own_vectors")
        await conn.execute("DELETE FROM ai_piece WHERE doc_id = $1", DOC)
        await conn.execute("DELETE FROM doc WHERE doc_id = $1", DOC)
        await conn.execute("DELETE FROM offload_runs WHERE task = $1", ET.TASK)


async def _piece(store, n, text, access="free", view="full"):  # noqa: F811
    from finlit.learn import chunker
    pid = f"{DOC}:{view}#bs~{n}"
    esha = chunker.embed_sha(chunker.embed_context("Test 899", "bs", "Balance sheet"), chunker.embed_text(text, []))
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, title) VALUES ($1, 'A', 'T1-D', 'industry', 'X', "
                           "'Test 899', '/learn/test899', 'Test 899') ON CONFLICT DO NOTHING", DOC)
        await conn.execute("INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, tokens_est, "
                           "page_version, embed_sha, tsv) VALUES ($1, $2, $3, $4, 'bs', $5, 'Balance sheet', $6, now(), $7, 10, 1, $8, "
                           "to_tsvector('english', $7)) ON CONFLICT (piece_id) DO UPDATE SET text = EXCLUDED.text, embed_sha = EXCLUDED.embed_sha, "
                           "access = EXCLUDED.access", pid, pid.split("~")[0], DOC, view, n, access, text, esha)
    return pid


async def _seed(store):  # noqa: F811
    return {"free1": await _piece(store, 1, "Deposits and loans of the banks; GNPA fell"),
            "free2": await _piece(store, 2, "Cement capex and guidance"),
            "free3": await _piece(store, 3, "Export orders", view="quick"),
            "paid": await _piece(store, 4, "Margin outlook for paying readers", access="paid")}


async def _vectors(conn, refs):
    return sorted((r["ref"], r["win"], r["model"], r["sha"], bytes(r["emb"]))
                  for r in await conn.fetch("SELECT * FROM own_vectors WHERE src = 'learn' AND ref = ANY($1::text[])", list(refs)))


def _export(raw):
    return json.loads(gzip.decompress(raw))


async def test_the_export_holds_free_learn_text_only_and_the_offload_stores_what_the_night_job_would(store, monkeypatch, only_mine):  # noqa: F811
    await _clean(store)
    monkeypatch.setattr(ET, "server_model", lambda: MODEL)
    ids = await _seed(store)
    async with store.pool.acquire() as conn:
        raw, counts = await ET.export_own_embed(conn, meta={"runId": "github-1-1"})
        e = _export(raw)
        exported = {i["id"] for i in e["items"]}
        free = {r["piece_id"] for r in await conn.fetch("SELECT piece_id FROM ai_piece WHERE access = 'free'")}
        assert {ids["free1"], ids["free2"], ids["free3"]} <= exported <= free and ids["paid"] not in exported   # never a paid piece
        assert all(set(i) == {"id", "sha", "c", "t"} for i in e["items"]) and counts["symbols"] == len(e["items"])
        assert set(e) == {"task", "asOf", "runId", "model", "modelSha256", "items", "symbols"}
        first = [i["id"] for i in e["items"] if i["id"].startswith(DOC)]
        assert first.index(ids["free3"]) > first.index(ids["free2"])                    # the night job's order: Full reports first
        out = R.compute(e, encoder=FakeEncoder())
        out.update(runId="github-1-1", runner="github", status="ok")
        await ledger.record_export(conn, tasks.TASKS[ET.TASK], "github-1-1", counts["symbols"])
        code, ans = await ledger.apply(conn, tasks.TASKS[ET.TASK], "github-1-1", out)
        assert (code, ans["status"], ans["rows"], ans["scope"]) == (200, "stored", len(e["items"]), "full")
        mine = [ids["free1"], ids["free2"], ids["free3"]]
        offload = await _vectors(conn, mine)
        assert len(offload) == 3 and await _vectors(conn, [ids["paid"]]) == []
        code, ans = await ledger.apply(conn, tasks.TASKS[ET.TASK], "github-1-1", out)   # the same run again: one write
        assert ans["status"] == "duplicate" and await _vectors(conn, mine) == offload
        assert _export((await ET.export_own_embed(conn))[0])["items"] == []          # nothing left to export
        await conn.execute("DELETE FROM own_vectors")
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100)                        # the night job, as before
    async with store.pool.acquire() as conn:
        assert await _vectors(conn, mine) == offload                                  # the same rows, byte for byte
    await _clean(store)


async def test_vectors_are_kept_only_while_the_piece_is_free_and_its_words_are_the_ones_read(store, monkeypatch, only_mine):  # noqa: F811
    await _clean(store)
    monkeypatch.setattr(ET, "server_model", lambda: MODEL)
    ids = await _seed(store)
    async with store.pool.acquire() as conn:
        e = _export((await ET.export_own_embed(conn))[0])
        e["items"] = [i for i in e["items"] if i["id"].startswith(DOC)]
        out = R.compute(e, encoder=FakeEncoder())
    await _piece(store, 1, "Rewritten after the export: capex guidance of the banks")    # the loader rewrote it
    await _piece(store, 2, "Cement capex and guidance", access="paid")                    # now a paid piece
    rows, as_of, scope = ET.validate_own_embed(out, len(e["items"]))
    async with store.pool.acquire() as conn:
        assert await ET.write_own_embed(conn, rows, as_of, "r", scope) == 1
        assert {r["ref"] for r in await conn.fetch("SELECT ref FROM own_vectors")} == {ids["free3"]}
    await _clean(store)


async def test_nothing_is_exported_for_the_dispatch_fallback_or_without_a_server_model(store, monkeypatch, only_mine):  # noqa: F811
    await _clean(store)
    await _seed(store)
    async with store.pool.acquire() as conn:
        monkeypatch.setattr(ET, "server_model", lambda: MODEL)
        e = _export((await ET.export_own_embed(conn, limit=0))[0])
        assert e["items"] == [] and e["nothing"]
        monkeypatch.setattr(ET, "server_model", lambda: None)
        e = _export((await ET.export_own_embed(conn))[0])
        assert e["items"] == [] and "no embedding model" in e["nothing"]
    await _clean(store)


async def _offload_run(store, rid, runner, scope, age_h, status="ok"):  # noqa: F811
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO offload_runs (run_id, task, runner, scope, status, created_at, finished_at, rows) "
                           "VALUES ($1, $2, $3, $4, $5, $6, $6, 1)", rid, ET.TASK, runner, scope, status, now - timedelta(hours=age_h))


async def test_the_night_job_leaves_the_free_pieces_out_only_while_the_offload_is_fresh_and_can_clear_them(store, monkeypatch, only_mine):  # noqa: F811
    """The coordinator's rule (22 Dec 2026), as for news-sentiment: inside the promise AND at most one offload run waits."""
    await _clean(store)
    monkeypatch.setattr(ET, "server_model", lambda: MODEL)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    ids = await _seed(store)
    left = await ET.pending_free(store)
    assert left >= 3
    assert (await ET.server_job_plan(store))["learnMode"] == "all"                    # no offload results: as before
    await _offload_run(store, "server-1", "server", "reduced", 1)                       # the empty fallback never counts
    await _offload_run(store, "github-2", "github", "full", 31)                         # older than the promise
    assert (await ET.server_job_plan(store))["learnMode"] == "all"
    await _offload_run(store, "github-3", "github", "full", 2)
    monkeypatch.setattr(ET, "MAX_ITEMS", left)
    plan = await ET.server_job_plan(store)
    assert plan["learnMode"] == "no-free" and plan["left"] == left
    # the night job makes the paid piece (and the passages), not the free ones
    res = await OV.run(store, enc=enc, free=lambda: 4000, limit=100, learn_mode=plan["learnMode"])
    async with store.pool.acquire() as conn:
        made = {r["ref"] for r in await conn.fetch("SELECT DISTINCT ref FROM own_vectors")}
    assert ids["paid"] in made and not made & {ids["free1"], ids["free2"], ids["free3"]} and res["learnMode"] == "no-free"
    async with store.pool.acquire() as conn:
        assert await OV.pending_learn(conn, enc.version, 10, "no-free") == [] and len(await OV.pending_learn(conn, enc.version, 10, "all")) == 3
    asked = []

    async def has_work(store, learn_mode="all"):
        asked.append(learn_mode)
        return learn_mode == "reverse"
    monkeypatch.setattr(OV, "has_work", has_work)
    assert await probes.build(store)["own-embed"]() is False and asked == ["no-free"]  # its probe asks with the plan's mode
    monkeypatch.setattr(ET, "MAX_ITEMS", left - 1)
    plan = await ET.server_job_plan(store)
    assert plan["learnMode"] == "reverse" and "other end" in plan["why"]
    assert await probes.build(store)["own-embed"]() is True and asked[-1] == "reverse"
    async with store.pool.acquire() as conn:                                            # reverse: from the other end of the order
        fwd = [r["piece_id"] for r in await OV.pending_learn(conn, enc.version, 1000, "all")]
        rev = [r["piece_id"] for r in await OV.pending_learn(conn, enc.version, 1000, "reverse")]
        assert rev == fwd[::-1] and fwd
    monkeypatch.setattr(ET, "server_model", lambda: None)                               # a count that cannot be read never leaves them out
    assert (await ET.server_job_plan(store))["learnMode"] == "reverse"
    await _clean(store)


async def test_a_fault_reads_as_not_fresh():
    class Broken:
        @property
        def pool(self):
            raise RuntimeError("down")
    assert await ET.offload_fresh(Broken()) is None and await ET.pending_free(Broken()) is None


async def test_the_dispatch_job_sends_it_in_the_night_and_its_own_fallback_stores_nothing(store, monkeypatch, only_mine):  # noqa: F811
    await _clean(store)
    monkeypatch.setattr(ET, "server_model", lambda: MODEL)
    await _seed(store)
    day = datetime(2026, 12, 22, 21, 0, tzinfo=IST).astimezone(timezone.utc)
    assert (await dispatch.run(store, now=day, env={"OFFLOAD_SECRET": "k" * 40}, only=ET.TASK))["tasks"][ET.TASK]["action"] == "wait"
    night = datetime(2026, 12, 22, 23, 10, tzinfo=IST).astimezone(timezone.utc)
    t = (await dispatch.run(store, now=night, env={"OFFLOAD_SECRET": "k" * 40}, only=ET.TASK))["tasks"][ET.TASK]   # no GitHub key
    assert t["sent"] is False and t["why"].startswith("no-key") and t["fallback"]["status"] == "stored" and t["fallback"]["rows"] == 0
    async with store.pool.acquire() as conn:
        runs = await conn.fetch("SELECT runner, scope, status FROM offload_runs WHERE task = $1 ORDER BY created_at, (runner = 'server')", ET.TASK)
        assert [(r["runner"], r["status"]) for r in runs] == [("github", "not-sent"), ("server", "ok")] and runs[1]["scope"] == "reduced"
        assert await conn.fetchval("SELECT count(*) FROM own_vectors") == 0
    assert (await ET.server_job_plan(store, night))["learnMode"] == "all"             # the empty fallback never stands in
    t = (await dispatch.run(store, now=night + timedelta(minutes=30), env={"OFFLOAD_SECRET": "k" * 40}, only=ET.TASK))["tasks"][ET.TASK]
    assert t["action"] == "wait"
    await _clean(store)
