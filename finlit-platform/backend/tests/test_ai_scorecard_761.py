"""Task #761: the FinLit AI scorecard (docs/finlit-ai/PLAN.md "The scorecard"), Console > FinLit AI, GET /api/admin/ai-scorecard.

What must hold:
- the eight measures in the plan's order, each with its target, a status (met, short, partial, not measured, error), the value and its lines;
- every number read from what FinLit records (the answer checks, the correctness runs, the weekly retrieval test, the head-to-head run, filings and
  their pages, the Learn library, the cost table, the served counters); a measure FinLit does not record says so, never a guess;
- one store not answering never hides the other rows; administrators only, never kept by a cache;
- the answer path: each answer counted by how it was served (fresh, cached, worked out, guard, advice declined), the figure lines of fresh answers,
  and the seconds to the first words kept beside the whole answer's; test questions not counted."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from finlit.ask import api as ask_api, scorecard as SC, service
from test_ask import FakeClient, ask, enable
from test_ask_answer_v2 import admin_with_mfa
from test_ask_engine import fresh_switch
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------------------------ pure rows
def test_quantile_and_minutes_words():
    assert SC.quantile([], 0.5) is None
    assert SC.quantile([5, 1, 3], 0.5) == 3 and SC.quantile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9) == 9
    assert (SC.fmt_minutes(None), SC.fmt_minutes(12.4), SC.fmt_minutes(150), SC.fmt_minutes(4000)) == ("—", "12 min", "2.5 h", "2.8 days")


def test_every_row_names_its_target_and_status():
    r = SC.row("cost", "short", "₹1.20 an answer", ["a", "", "b"])
    assert r["name"] == "Cost" and r["target"] == SC.TARGETS["cost"] and r["lines"] == ["a", "b"]
    with pytest.raises(AssertionError):
        SC.row("cost", "great", "x")
    # the plan's eight measures in its order, then the filing feed's daily count (task #773, plan C0), the unanswered questions (task #771) and the data families (task #823, plan A8)
    # then the actions and asking back from the chat (task #775, plan D16), then the owner recheck set's newest run (task #867)
    assert list(SC.TARGETS) == ["untraced", "correct", "pagehit", "h2h", "fresh", "coverage", "cost", "speed", "feed", "unanswered", "families",
                                "actions", "recheck"] == list(SC.NAMES)


def test_figures_without_a_source_from_live_answers_and_the_answer_check():
    none = SC.untraced_row({}, 0, None)
    assert none["status"] == "not_measured" and "from this release on" in none["lines"][0]
    live = SC.untraced_row({"fresh": 12, "figures": 40, "cited": 37}, 3, None)
    assert live["status"] == "short" and live["value"] == "3 of 40 lines with a figure had no source mark" and live["numbers"]["liveUncited"] == 3
    clean = SC.untraced_row({"fresh": 5, "figures": 10, "cited": 10}, 1, {"id": 9, "qset": "bank", "day": "2026-12-17", "figures": 20, "cited": 18})
    assert clean["status"] == "partial"                            # every line marked, but a mark is not yet a traced figure (step B4)
    assert any("run 9, bank, 2026-12-17): 2 of 20" in l for l in clean["lines"]) and "B4" in clean["lines"][-1]
    only_check = SC.untraced_row({}, 0, {"id": 4, "qset": "fixed", "day": "2026-12-10", "figures": 8, "cited": 6})
    assert only_check["status"] == "short" and "(answer check)" in only_check["value"] and only_check["asOf"] == "2026-12-10"


def test_correct_figures_from_the_newest_correctness_runs():
    assert SC.correct_row({"facts": None, "indfin": None})["status"] == "not_measured"
    run = lambda qset, pct, n: {"id": 3, "qset": qset, "engine": "claude", "model": "claude-haiku-5-5", "day": "2026-12-12",
                                "summary": {"overall": {"n": n, "correctPct": pct, "partialPct": 5.0, "score": pct}}}
    r = SC.correct_row({"facts": run("facts", 91.7, 48), "indfin": run("indfin", 62.0, 50)})
    assert r["status"] == "short" and r["value"] == "91.7% correct (FinLit set, 48 questions)" and r["numbers"]["indfin"]["correctPct"] == 62.0
    assert any("no schedule" in l for l in r["lines"])
    assert SC.correct_row({"facts": run("facts", 96.0, 48), "indfin": None})["status"] == "met"
    assert SC.correct_row({"facts": run("facts", 95.0, 48), "indfin": None})["status"] == "short"        # the target is above 95%


def test_page_hit_takes_the_best_way_and_says_every_way():
    assert SC.pagehit_row(None)["status"] == "not_measured"
    assert "no page" in SC.pagehit_row({"reason": "no page to test yet", "at": "x"})["lines"][0].lower()
    run = {"at": "2026-12-14T07:45:00+00:00", "summary": {"keywords": {"asked": 60, "firstPct": 30.0, "within6Pct": 51.7},
                                                         "reranked": {"asked": 60, "firstPct": 41.7, "within6Pct": 61.7}, "own": {"asked": 0}},
           "previous": {"summary": {"reranked": {"within6Pct": 58.3}}}}
    r = SC.pagehit_row(run)
    assert r["status"] == "met" and r["value"] == "61.7% (funnel + re-ranked, 60 questions)" and r["asOf"] == "2026-12-14"
    assert len([l for l in r["lines"] if "in the first 6" in l]) == 2 and "The run before: 58.3%" in r["lines"][-1]
    run["summary"]["reranked"]["within6Pct"] = 56.0
    assert SC.pagehit_row(run)["status"] == "short"


def test_head_to_head_is_partial_while_the_set_has_13_of_26_prompts():
    base = {"date": "2026-12-06", "prompts": 26, "finlit": {"pass": 7, "partial": 9, "fail": 10}, "iris": {"pass": 12, "partial": 9, "fail": 5}}
    assert SC.h2h_row({"run": None}, base)["status"] == "not_measured"
    pub = {"set": {"prompts": 13, "inHeadToHead": 26}, "run": {"id": 2, "asked": 13, "finishedAt": "2026-12-11 19:35:40+00:00"},
           "totals": {"now": {"pass": 10, "partial": 2, "fail": 1}}}
    r = SC.h2h_row(pub, base)
    assert r["status"] == "partial" and r["value"] == "10 passes of 13 asked (the other AI: 12 of 26)" and r["asOf"] == "2026-12-11"
    assert any("13 of the 26 prompts are not in FinLit's set yet" in l for l in r["lines"])
    full = {"set": {"prompts": 26}, "run": {"id": 5, "asked": 26, "finishedAt": "2026-12-20"}, "totals": {"now": {"pass": 13, "partial": 8, "fail": 5}}}
    assert SC.h2h_row(full, base)["status"] == "met"
    full["totals"]["now"]["pass"] = 12
    assert SC.h2h_row(full, base)["status"] == "short"                    # a tie is not "more passes"


def test_freshness_counts_only_filings_read():
    assert SC.fresh_row([], 0)["status"] == "not_measured"
    r = SC.fresh_row([10, 20, 30, 50, 400], 2)
    assert r["status"] == "met" and r["numbers"]["withinHourPct"] == 80.0 and r["numbers"]["medianMin"] == 30
    assert "2 filings read but not searchable yet." in r["lines"] and "a filing never read is not in this number" in r["lines"][-1]
    assert SC.fresh_row([90, 120, 30], 0)["status"] == "short"


def test_coverage_says_company_documents_are_step_a4():
    r = SC.coverage_row(5, 227, 0, 2400, 1712)
    assert r["status"] == "short" and r["value"] == "0 companies, 5 industries with a deep document"
    assert "5 of 227" in r["lines"][0] and "of 2400 listed companies with data" in r["lines"][1] and "A4" in r["lines"][1] and "1712" in r["lines"][2]
    assert SC.coverage_row(5, 227, 0, None, None)["lines"][1].startswith("Companies with a deep document: 0.")


def test_cost_in_rupees_at_the_reference_rate_and_the_share_without_a_model():
    r = SC.cost_row(10, 0.5, 92.0, "2026-12-16", {"fresh": 10, "cached": 25, "computed": 3, "guard": 1, "refusal": 1}, 7)
    assert r["numbers"]["perAnswerInr"] == 4.6 and r["numbers"]["noModelPct"] == 75.0 and r["status"] == "met"
    assert r["value"] == "₹4.60 an answer; 75.0% without a model" and any("FBIL reference rate of 2026-12-16" in l for l in r["lines"])
    usd = SC.cost_row(4, 0.2, None, None, {}, 0)
    assert usd["status"] == "partial" and usd["value"] == "$0.0500 an answer" and any("in dollars" in l for l in usd["lines"])
    assert SC.cost_row(0, 0, 92.0, "d", {}, 0)["status"] == "not_measured"
    assert SC.cost_row(10, 0.5, 92.0, "d", {"fresh": 10, "cached": 10}, 7)["status"] == "short"        # half is not most


def test_speed_first_words_and_the_whole_answer():
    assert SC.speed_row([], [])["status"] == "not_measured"
    whole_only = SC.speed_row([], [8.0, 9.0, 30.0])
    assert whole_only["status"] == "partial" and whole_only["value"] == "Whole answer: half within 9.0 s" and "from this release on" in whole_only["lines"][1]
    r = SC.speed_row([2.2, 3.0, 2.5, 1.0], [9.0, 10.0, 11.0, 12.0])
    assert r["status"] == "short" and r["numbers"]["firstUnder2Pct"] == 25.0 and r["lines"][0].startswith("First words: half within 2.2 s")
    assert SC.speed_row([0.8, 1.1, 1.5], [5.0])["status"] == "met"


def _answer(figures: int, cited: int) -> str:
    """An answer with `figures` figure points, the first `cited` of them with a source mark."""
    return "\n".join(["TCS, from its FinLit company report:"] + [f"- Revenue grew {10 + i}% in Q2 FY27" + (" [FinLit company report, financials]" if i < cited else "")
                                                               for i in range(figures)])


def test_an_answer_checks_source_marks_are_counted_from_its_text_for_every_set():
    # The bank and Iris sets keep the bank checker's measures ("cited" is one yes/no, no "citedFigures"): the count reads the answers themselves
    assert SC.check_marks([_answer(4, 4), _answer(3, 1), None, ""]) == (7, 5)
    iris = "Net profit, Q2 FY27:\n- Net profit Rs 12,075 crore, up 8.9% [FinLit company report, quarterly results · 15 Oct 2026]\n- Margin 24.1% [ratios]"
    assert SC.check_marks([iris]) == (2, 2)
    row = SC.untraced_row({}, 0, {"id": 3, "qset": "iris", "day": "2026-12-19", "figures": 2, "cited": 2})
    assert row["numbers"]["checkUncited"] == 0


# ------------------------------------------------------------------------------------------------------------------ the route, on the database
async def _seed(app):
    today = SC.ist_today()
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_cost_log")
        run = await conn.fetchval("INSERT INTO ask_check_runs (style, qset, status, done, questions, finished_at) VALUES ('v2', 'fixed', 'done', 2, 2, now()) RETURNING id")
        for q, fig, cited in (("q1", 4, 4), ("q2", 3, 1)):    # counted from the answers' own text (task #762 fix, 21 Dec 2026)
            await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, answer, checks) VALUES ($1, $2, 'x', $3, $4::jsonb)", run, q,
                               _answer(fig, cited), json.dumps({"fixed": {"measures": {"figures": fig, "citedFigures": cited}}}))
        facts = await conn.fetchval("INSERT INTO ask_check_runs (style, qset, status, done, questions, finished_at, model) VALUES ('v2', 'facts', 'done', 2, 2, now(), 'm') RETURNING id")
        for q, verdict in (("f1", "correct"), ("f2", "wrong")):
            await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, kind, checks) VALUES ($1, $2, 'x', 'exact', $3::jsonb)", facts, q,
                               json.dumps({"fact": {"score": 100 if verdict == "correct" else 0, "verdict": verdict}}))
        await conn.execute("INSERT INTO mf_meta (key, value) VALUES ('run:eval-doc-search', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                           json.dumps({"at": "2026-12-14T07:45:00+00:00", "summary": {"both": {"asked": 60, "firstPct": 40.0, "within6Pct": 63.3}}}))
        await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://t761.example/%'")
        await conn.execute("DELETE FROM feed_items WHERE link LIKE 'https://t761.example/%'")
        now = datetime.now(timezone.utc)
        for i, (late, done) in enumerate(((20, True), (200, True), (None, False))):
            link = f"https://t761.example/{i}"
            await conn.execute("INSERT INTO feed_items (kind, title, symbol, link, item_date, created_at) VALUES ('document', 'Investor presentation', 'TCS', $1, $2, $3)",
                               link, now.date(), now - timedelta(hours=6))
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, passages_at) VALUES ($1, 'TCS', 'Investor presentation', $2)", link,
                               (now - timedelta(hours=6) + timedelta(minutes=late)) if done else None)
        await conn.execute("INSERT INTO ask_cost_log (day, engine, model, kind, cost_usd, seconds, first_seconds) VALUES ($1, 'claude', 'm', 'question', 0.02, 9.5, 1.4), "
                           "($1, 'claude', 'm', 'question', 0.04, 14.0, 2.6), ($1, 'claude', 'm', 'question', 0.03, 11.0, NULL)", today)
    r = app.state.store.redis
    k = SC.SERVED_KEY.format(day=today.isoformat())
    await r.delete(k)
    await r.hset(k, mapping={"fresh": 3, "cached": 6, "computed": 1, "figures": 10, "cited": 9})
    return run, facts


async def _unseed(app, *runs):
    """The test's own check runs go: the test database's migrations are run again by the next test, and an older one checks every run's set."""
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_check_runs WHERE id = ANY($1::bigint[])", list(runs))


@pg
async def test_the_scorecard_route_reads_every_store_for_administrators_only(app):  # noqa: F811
    run, facts = await _seed(app)
    try:
        await _route_checks(app, run, facts)
    finally:
        await _unseed(app, run, facts)


async def _route_checks(app, run, facts):  # noqa: F811
    m = await signed_in(app, "sc761-member@example.com", plan="platinum")
    assert (await m.get("/api/admin/ai-scorecard")).status_code in (401, 403)
    a = await admin_with_mfa(app, "sc761-admin@example.com")
    resp = await a.get("/api/admin/ai-scorecard")
    assert resp.status_code == 200 and "no-store" in resp.headers["cache-control"]
    body = resp.json()
    rows = {r["key"]: r for r in body["rows"]}
    assert [r["key"] for r in body["rows"]] == list(SC.TARGETS)
    assert rows["untraced"]["value"] == "1 of 10 lines with a figure had no source mark" and rows["untraced"]["numbers"]["checkRun"] == run
    assert rows["untraced"]["numbers"]["checkUncited"] == 2
    f = rows["correct"]["numbers"]["facts"]
    assert (f["run"], f["n"], f["correctPct"]) == (facts, 2, 50.0) and rows["correct"]["status"] == "short"
    assert rows["pagehit"]["status"] == "met" and rows["pagehit"]["numbers"]["within6Pct"] == 63.3
    assert rows["fresh"]["numbers"]["n"] >= 2 and rows["fresh"]["numbers"]["waiting"] >= 1
    from finlit.learn import pack
    assert rows["coverage"]["numbers"]["deepIndustries"] == len(pack.deep_ids()) >= 5      # the pilots and every A3 batch
    assert rows["cost"]["numbers"]["answers"] == 3 and rows["cost"]["numbers"]["costUsd"] == pytest.approx(0.09)
    assert rows["cost"]["numbers"]["noModelPct"] == 70.0
    assert (rows["speed"]["numbers"]["firstN"], rows["speed"]["numbers"]["n"], rows["speed"]["numbers"]["firstMedian"]) == (2, 3, 1.4)
    assert sum(body["counts"].values()) == 13                                  # the eight measures, the filing feed (task #773), unanswered (task #771), the actions (task #775), the families (task #823), the owner recheck (task #867)
    assert rows["feed"]["status"] in ("not_measured", "partial", "met", "short")


@pg
async def test_a_store_that_does_not_answer_is_said_on_its_row_only(app, monkeypatch):  # noqa: F811
    runs = await _seed(app)

    async def broken(conn):
        raise ConnectionError("down")
    monkeypatch.setattr(SC, "_fresh", broken)
    try:
        body = await SC.build(app)
    finally:
        await _unseed(app, *runs)
    rows = {r["key"]: r for r in body["rows"]}
    assert rows["fresh"]["status"] == "error" and "ConnectionError" in rows["fresh"]["lines"][0]
    assert rows["pagehit"]["status"] == "met" and body["counts"]["error"] == 1


@pg
async def test_answers_are_counted_by_how_they_were_served_and_the_first_words_are_timed(app):  # noqa: F811
    await fresh_switch(app)
    enable(app, FakeClient([{"text": ["P/E is the price ", "divided by the earnings per share [Ratios]."]}]))
    day = datetime.now(service.IST).date().isoformat()
    r = app.state.store.redis
    await r.delete(SC.SERVED_KEY.format(day=day))
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_cost_log")
    m = await signed_in(app, "sc761-a@example.com", plan="gold")
    resp, ev = await ask(m, "What is a P/E ratio, in one line, for task 761?")
    assert resp.status_code == 200 and ev[-1][0] == "done"
    async with app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT seconds, first_seconds FROM ask_cost_log")
    assert row["first_seconds"] is not None and 0 <= row["first_seconds"] <= row["seconds"]
    m2 = await signed_in(app, "sc761-b@example.com", plan="gold")
    _, ev2 = await ask(m2, "What is a P/E ratio, in one line, for task 761?")         # the same question: a repeat from the cache
    assert ev2[0][1]["cached"] is True
    got = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (await r.hgetall(SC.SERVED_KEY.format(day=day))).items()}
    assert got["fresh"] == 1 and got["cached"] == 1


@pg
async def test_test_questions_are_not_counted(app):  # noqa: F811
    day = datetime.now(service.IST).date().isoformat()
    r = app.state.store.redis
    await r.delete(SC.SERVED_KEY.format(day=day))
    await ask_api.served(app.state.store, "guard", True)
    assert await r.hgetall(SC.SERVED_KEY.format(day=day)) in ({}, None)
    await ask_api.served(app.state.store, "fresh", figures=3, cited=0)
    got = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in (await r.hgetall(SC.SERVED_KEY.format(day=day))).items()}
    assert got == {"fresh": 1, "figures": 3}
