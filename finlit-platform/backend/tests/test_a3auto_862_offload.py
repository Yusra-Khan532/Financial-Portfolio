"""Task #862 (FinLit AI plan A3-auto), c2: the deep reports' writer as an offloaded task, sent once a week (docs/finlit-ai/A3-AUTO.md).

The export names the week's docs (rewrites due before 90 days, the queue's next docs, a few shadow docs); the runner builds each fact file from
FinLit's public routes, fills the code part and writes the prose; the server checks the shape, cross-checks each fact file with C1's nightly facts
from the database, then rebuilds, checks and audits each report and keeps it as a version. The job sends it on Saturday night only.
"""

import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.jobs import registry
from finlit.world.offload import deep_writer, deep_writer_tasks as DT, tasks
from finlit.world.offload.tasks import Rejected
from test_integration import store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
AUTOS = "A-I-automobile-and-auto-components--automobiles"
IST = timezone(timedelta(hours=5, minutes=30))


def _facts(doc_id=AUTOS):
    return json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))


def _payload(**over):
    d = {"doc_id": AUTOS, "mode": "new", "facts": _facts(), "slots": {"peer.read": "x"}, "seconds": 10.0, "tokens": 100}
    d.update(over)
    return {"asOf": "2026-12-21", "promptVersion": deep_writer.PROMPT_VERSION, "docs": [d]}


def test_the_task_is_registered_with_its_workflow_its_weekly_job_and_no_model_on_the_server():
    spec = tasks.TASKS["deep-writer"]
    assert spec.job == "deep-auto" and spec.workflow == "offload-deep-writer.yml" and spec.fallback_limit == 0 and spec.runner == "github"
    assert (ROOT.parent / ".github" / "workflows" / "offload-deep-writer.yml").is_file()
    assert deep_writer.facts_only({"asOf": "2026-12-21"})["docs"] == []          # the server's reduced run writes nothing
    job = registry.by_name({})["deep-auto"]
    assert job.cls == "light" and job.time_rule is registry.SATURDAY_NIGHT and job.weight_mb <= 150
    sat = datetime(2026, 12, 26, 23, 30, tzinfo=IST)
    assert registry.SATURDAY_NIGHT.ok(sat) and registry.SATURDAY_NIGHT.ok(sat + timedelta(hours=1))
    assert not registry.SATURDAY_NIGHT.ok(sat + timedelta(hours=2)) and not registry.SATURDAY_NIGHT.ok(sat - timedelta(days=1))
    assert registry.SATURDAY_NIGHT.next_start(datetime(2026, 12, 22, 10, 0, tzinfo=IST)) == datetime(2026, 12, 26, 23, 0, tzinfo=IST)
    assert deep_writer.MODEL["licence"] == "Apache-2.0" and len(deep_writer.MODEL["sha256"]) == 64


@pytest.mark.parametrize("over, why", [
    ({"doc_id": "../etc"}, "doc_id"), ({"mode": "publish"}, "mode"), ({"facts": {"doc_id": "other"}}, "fact file"),
    ({"slots": {"peer.read": 5}}, "slots"), ({"seconds": -1}, "seconds"),
])
def test_results_of_the_wrong_shape_are_refused_whole(over, why):
    with pytest.raises(Rejected, match=why):
        DT.validate_deep_writer(_payload(**over), None)
    rows, as_of, scope = DT.validate_deep_writer(_payload(), None)
    assert rows[0][0] == AUTOS and str(as_of) == "2026-12-21" and scope == "full"
    with pytest.raises(Rejected, match="prompt version"):
        DT.validate_deep_writer(dict(_payload(), promptVersion="old"), None)


def test_the_fact_file_is_cross_checked_with_the_nights_facts_from_the_database():
    f = _facts()
    qs = f["aggregate"]["quarter_sums"]
    night = {"aggregate": {"companies": f["aggregate"]["companies"]}, "quarter_sums": {"quarters": qs["quarters"], "revenue": list(qs["revenue"])}}
    assert DT.cross_check(f, night) == [] and DT.cross_check(f, None) == []
    night["aggregate"]["companies"] += 1
    night["quarter_sums"]["revenue"][-1] *= 1.05
    bad = DT.cross_check(f, night)
    assert len(bad) == 2 and bad[0].startswith("companies") and "revenue" in bad[1]


def test_the_runner_builds_each_fact_file_fills_the_code_part_and_writes_the_prose():
    asked = []

    def facts_of(doc_id):
        asked.append(doc_id)
        return _facts(doc_id)

    def writer(messages, max_tokens):
        return "The median return on equity is 12.3% for the companies worth ₹100 Cr or more. " + "The leaders differ. " * 40, 50
    out = deep_writer.run({"asOf": "2026-12-21", "docs": [{"doc_id": AUTOS, "mode": "shadow"}]}, writer=writer, facts_of=facts_of)
    d = out["docs"][0]
    assert asked == [AUTOS] and d["mode"] == "shadow" and d["facts"]["doc_id"] == AUTOS and out["model"] == deep_writer.MODEL_NAME
    assert "{{g.median_roe}}" in d["slots"].get("peer.read", "") and d["tokens"] > 0
    assert json.loads(json.dumps(out))                                  # what the client posts back


def _drf(answers, monkeypatch):
    """The A3 sessions' fact script as the runner loads it, with its network call replaced by `answers` (path -> reply or an HTTP status)."""
    import importlib.util
    import urllib.error
    spec = importlib.util.spec_from_file_location("drf_test", Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py")
    drf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drf)
    monkeypatch.setattr(drf.time, "sleep", lambda s: None)               # the script's own short waits (undone after the test)
    calls = []

    def raw(base, path, tries=3):
        calls.append(path)
        got = next((v for k, v in answers.items() if path.startswith(k)), {})
        if isinstance(got, int):
            raise urllib.error.HTTPError(base + path, got, "refused", {}, None)
        return got
    drf.get = raw
    return drf, calls


def test_the_runner_reads_the_site_by_batch_only_one_call_per_fifteen_seconds_and_stops_at_the_first_refusal(monkeypatch):
    # the coordinator, 21 Dec 2026, 13:55 UTC: no single company's on-demand route (30 builds an hour per address), 1 call per 15 s
    drf, calls = _drf({"/api/batch/stocks/financials": {"items": {"AAA": {"ok": 1}}}}, monkeypatch)
    now, waits = [0.0], []
    deep_writer.polite(drf, sleep=lambda s: (waits.append(s), now.__setitem__(0, now[0] + s)), clock=lambda: now[0])
    got = drf.fetch_financials("https://finlitventures.com", ["AAA", "BBB", "CCC"], ["AAA", "BBB", "CCC"])
    got = got[0] if isinstance(got, tuple) else got                    # (financials, failed, not stored) since #2018, else the financials
    assert got == {"AAA": {"ok": 1}} and calls and all(c.startswith("/api/batch/") for c in calls)     # BBB and CCC keep their blank
    drf.get("https://finlitventures.com", "/api/screener/universe")
    drf.get("https://finlitventures.com", "/api/screener/universe")                                    # read once per run
    assert calls.count("/api/screener/universe") == 1 and waits and all(abs(w - 15.0) < 1e-6 for w in waits)

    drf, calls = _drf({"/api/screener/universe": 429}, monkeypatch)
    deep_writer.polite(drf, sleep=lambda s: None)
    with pytest.raises(deep_writer.Refused):
        drf.get("https://finlitventures.com", "/api/screener/universe")
    with pytest.raises(deep_writer.Refused):
        drf.get("https://finlitventures.com", "/api/taxonomy/companies?symbols=AAA")                    # nothing more after a refusal
    assert calls == ["/api/screener/universe"]                                                          # one try, no quick retry


def test_the_polite_reader_holds_for_either_version_of_the_fact_script():
    # the script's interface moves (A13's #2018: fetch_financials_all called by the build, single_route, a module SINGLE_ROUTE switch); the
    # runner's rules hold for every version: single-company calls off at every entry point and by the switch, the readers paced through get
    seen = {}

    def fetch_financials_all(base, symbols, prepare, sleep=None, single_route=None):
        seen["all"] = (list(prepare), single_route)
        return {"AAA": {"ok": 1}}, {}, {}

    def fetch_financials(base, symbols, prepare, sleep=None, single_route=None):
        seen["one"] = (list(prepare), single_route)
        return {"AAA": {"ok": 1}}

    class New:
        SINGLE_ROUTE = True                                                # even if someone flips the script's default
    new = New()
    new.get, new.fetch_financials, new.fetch_financials_all = (lambda base, path, tries=3: {}), fetch_financials, fetch_financials_all
    deep_writer.polite(new, sleep=lambda s: None)
    assert new.SINGLE_ROUTE is False
    assert new.fetch_financials_all("https://finlitventures.com", ["AAA", "BBB"], ["AAA", "BBB"])[0] == {"AAA": {"ok": 1}}
    assert new.fetch_financials("https://finlitventures.com", ["AAA", "BBB"], ["AAA", "BBB"]) == {"AAA": {"ok": 1}}
    assert seen == {"all": ([], False), "one": ([], False)}


def test_a_refusal_drops_the_docs_left_to_next_weeks_run():
    def facts_of(doc_id):
        raise deep_writer.Refused("/api/screener/universe")
    out = deep_writer.run({"asOf": "2026-12-21", "docs": [{"doc_id": AUTOS, "mode": "new"}, {"doc_id": AUTOS, "mode": "new"}]},
                          writer=lambda m, n: ("", 0), facts_of=facts_of)
    assert out["docs"] == [] and out["dropped"] == {"refused": 2}


async def test_the_week_plans_rewrites_first_then_the_queue_and_results_are_kept_held_when_the_facts_disagree(store, monkeypatch):  # noqa: F811
    # since 21 Dec 2026, 22:08 UTC every A3-extra rank is a session's, so the live queue is empty: the week is planned in the state before those claims
    from finlit.learn.autowrite import queue as Q
    real = Q.queue
    monkeypatch.setattr(Q, "queue", lambda *a, **k: real(*a, **{**k, "holds": Q.SESSION_HOLDS[:2]}))
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM deep_auto_doc")
        await conn.execute("DELETE FROM doc_facts WHERE doc_id = $1", AUTOS)
        await conn.execute("""INSERT INTO deep_auto_doc (doc_id, version, mode, status, facts, report, sha256, written_at)
                              VALUES ('A-I-power--power', 1, 'new', 'published', '{}'::jsonb, '{}'::jsonb, 'x', now() - interval '80 days')""")
        week = await DT.plan(conn)
        assert week[0] == {"doc_id": "A-I-power--power", "mode": "rewrite"} and len(week) <= DT.MAX_DOCS
        assert any(w["mode"] == "new" for w in week)
        body, meta = await DT.export_deep_writer(conn)
        assert json.loads(gzip.decompress(body))["docs"] == week and meta["symbols"] == len(week)
        f = _facts()
        await conn.execute("""INSERT INTO doc_facts (doc_id, level, grp, facts, fingerprint, digest)
                              VALUES ($1, 'industry', 'x', $2::jsonb, '{}'::jsonb, 'd')""", AUTOS,
                           json.dumps({"aggregate": {"companies": f["aggregate"]["companies"] + 3}}))
        rows, as_of, scope = DT.validate_deep_writer(_payload(), None)
        assert await DT.write_deep_writer(conn, rows, as_of, "run1", scope) == 1
        r = await conn.fetchrow("SELECT status, held, run_id FROM deep_auto_doc WHERE doc_id = $1", AUTOS)
        held = json.loads(r["held"])
        assert r["status"] == "held" and r["run_id"] == "run1" and held["facts"][0].startswith("companies")
        await conn.execute("DELETE FROM deep_auto_doc")
        await conn.execute("DELETE FROM doc_facts WHERE doc_id = $1", AUTOS)


async def test_an_empty_week_is_exported_as_nothing_so_the_runner_skips_before_loading_the_model(monkeypatch):
    # B7's #1943 contract: an export with "nothing" is recorded as skipped by client.run, never an empty "ok" read as the week's results
    import gzip as _gz
    monkeypatch.setattr(DT, "plan", lambda conn, limit=DT.MAX_DOCS: _done([]))
    body = json.loads(_gz.decompress((await DT.export_deep_writer(None))[0]))
    assert body["docs"] == [] and "queue is empty" in body["nothing"]
    monkeypatch.setattr(DT, "plan", lambda conn, limit=DT.MAX_DOCS: _done([{"doc_id": AUTOS, "mode": "shadow"}]))
    body = json.loads(_gz.decompress((await DT.export_deep_writer(None))[0]))
    assert body["docs"] and "nothing" not in body
    body = json.loads(_gz.decompress((await DT.export_deep_writer(None, limit=0))[0]))      # the server's reduced run: unchanged
    assert body["mode"] == "none" and "nothing" not in body


async def _done(v):
    return v
