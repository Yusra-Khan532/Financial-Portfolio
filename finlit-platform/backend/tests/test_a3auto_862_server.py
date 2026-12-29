"""Task #862 (FinLit AI plan A3-auto), step c: the server side of the pipeline (docs/finlit-ai/A3-AUTO.md).

The queue (never a rank an A3 session holds, never a doc with a session's report on main), the second check and the whole audit on the server,
the versions kept in deep_auto_doc (migration 322) with 'held' for anything that fails, publishing only when every check passes, the mode is not
shadow and the switch deep_auto_publish is on (off by default), the published report laid over the repo seed by the nightly run, and the Console
panel's route (administrators only).
"""

import json
import re
import time
from pathlib import Path

import pytest

from finlit.learn import content, pack
from finlit.learn.autowrite import queue
from finlit.learn.autowrite import store as auto
from test_auth import anon, make_admin, new_client  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
AUTOS = "A-I-automobile-and-auto-components--automobiles"


def _facts(doc_id=AUTOS):
    return json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------------------------------------ the queue
def test_the_packaged_ranking_is_a3_rankings_order():
    md = (ROOT / "docs" / "learn-deep" / "A3-RANKING.md").read_text(encoding="utf-8")
    rows = [(int(m.group(1)), m.group(2), m.group(3)) for m in re.finditer(r"^\|\s*(\d+)\s*\|\s*(odd|even|auto)\s*\|\s*`([^`]+)`", md, re.M)]
    assert len([r for r in rows if r[1] != "auto"]) == 227 and len(rows) > 227 and [(r["rank"], r["queue"], r["doc_id"]) for r in queue.ranking()] == rows


BEFORE_EXTRA = queue.SESSION_HOLDS[:2]   # the holds before the A3-extra ranks were claimed (21 Dec 2026, 22:08 UTC): a fixed state for the queue tests


def _not_yet_deep(monkeypatch, *doc_ids):
    """The queue as it was before these docs' reports reached main: the sessions keep landing reports, so a rank's reason must be checked in
    a fixed state, never in whatever main holds today (a held rank whose report merges reads \"on main\" instead; both keep it out)."""
    deep = set(pack.deep_ids()) - set(doc_ids)
    rows = [dict(r, status="") if r["doc_id"] in doc_ids else r for r in queue.ranking()]
    monkeypatch.setattr(queue.pack, "deep_ids", lambda: sorted(deep))
    monkeypatch.setattr(queue, "ranking", lambda: rows)


def test_the_queue_never_takes_a_sessions_rank_or_a_doc_deep_on_main(monkeypatch):
    # every A3-extra rank is a session's, except the two left to the pipeline on 23 Dec 2026 (the coordinator)
    assert queue.queue() == [] or all(r["rank"] < 228 or r["rank"] in (235, 237) for r in queue.queue())
    q = queue.queue(holds=BEFORE_EXTRA)
    assert q and all(not queue.session_holds(r, holds=BEFORE_EXTRA) for r in q) and not {r["doc_id"] for r in q} & set(pack.deep_ids())
    assert [r["rank"] for r in q] == sorted(r["rank"] for r in q)
    assert all((r["queue"] == "odd" and r["rank"] > 143) or r["queue"] == "auto" for r in q)
    # 21 Dec 2026, 12:00 UTC: odd 145-195 are A3-odd's and 197-225 A3-odd-2's, except 219 (a redirected sub: never queued either)
    rows = {r["rank"]: r for r in queue.ranking() if r["queue"] == "odd"}
    assert all(queue.holder(rows[k]) == "A3-odd" for k in range(145, 196, 2))
    assert all(queue.holder(rows[k]) == "A3-odd-2" for k in range(197, 226, 2) if k != 219)
    assert queue.holder(rows[219]) is None and queue.holder(rows[227]) is None and queue.holder(rows[143]) == "an A3 session"
    assert not [r for r in q if r["queue"] == "odd" and 145 <= r["rank"] <= 225 and r["rank"] != 219]
    assert queue.why_not(rows[197]["doc_id"]) in ("rank 197 (odd) is held by A3-odd-2", "a session's deep report is on main")
    # 21 Dec 2026: every even rank is a hand writer's (data-even, A3-even-2 on FMCG, consumer services, media and durables, A12b's)
    assert not [r for r in q if r["queue"] == "even"]
    for rank in (86, 92, 96, 138, 142, 164, 182, 196, 214, 82, 108, 112, 154, 162, 172, 222, 146, 184, 194, 216, 218, 226, 132, 180, 198, 202, 212, 224):
        row = next(r for r in queue.ranking() if r["rank"] == rank and r["queue"] == "even")
        assert queue.session_holds(row) and row["doc_id"] not in {r["doc_id"] for r in q}
    assert [r for r in q if r["queue"] == "auto"] and all(r["rank"] >= 228 for r in q if r["queue"] == "auto")    # A3-extra, after the 227
    first = q[0]["doc_id"]
    assert first not in {r["doc_id"] for r in queue.queue(published=[first], holds=BEFORE_EXTRA)}
    assert queue.why_not("A-I-financial-services--banks") == "a session's deep report is on main"
    held = queue.holder(q[0])   # free before the A3-extra claims; since 21 Dec 2026, 22:08 UTC an A3-extra rank names its session
    assert queue.why_not(first) == (f"rank {q[0]['rank']} ({q[0]['queue']}) is held by {held}" if held else None)
    # each kind of hold names its holder, in a fixed state (before those reports reached main), so a report merging never changes the test
    _not_yet_deep(monkeypatch, rows[197]["doc_id"], rows[145]["doc_id"], rows[143]["doc_id"])
    assert queue.why_not(rows[197]["doc_id"]) == "rank 197 (odd) is held by A3-odd-2"
    assert queue.why_not(rows[145]["doc_id"]) == "rank 145 (odd) is held by A3-odd"
    assert queue.why_not(rows[143]["doc_id"]) == "rank 143 (odd) is held by an A3 session"


def test_every_a3_extra_rank_is_held_by_its_session_and_the_pipeline_skips_them(monkeypatch):
    # 21 Dec 2026, 22:08 UTC (the coordinator): ranks 228-282 of the A3-extra queue are hand-written by named sessions; the Queue column stays "auto"
    autos = {r["rank"]: r for r in queue.ranking() if r["queue"] == "auto"}
    # 23 Dec 2026 (the coordinator): the 16 unwritten auto ranks split again; 235 and 237 left to the pipeline (A3-auto)
    pipeline = {235, 237}
    want = {**{k: "A3-even-2" for k in range(228, 246)}, **{k: "data-even" for k in range(246, 264)},
            **{k: "A3-odd-2" for k in range(264, 274)}, **{k: "A12b" for k in range(274, 283)},
            **{k: "data-even" for k in (243, 245, 274, 276)}, **{k: "A3-even-2" for k in (277, 279, 280, 281, 282)},
            **{k: None for k in pipeline}}
    assert set(autos) == set(want) and all(queue.holder(autos[k]) == who for k, who in want.items())
    rows = {r["rank"]: r for r in queue.ranking()}
    assert queue.holder(rows[227]) is None and rows[227]["queue"] != "auto"
    _not_yet_deep(monkeypatch, *(r["doc_id"] for r in autos.values()), rows[227]["doc_id"])
    q = {r["doc_id"] for r in queue.queue()}
    assert not q & {r["doc_id"] for k, r in autos.items() if k not in pipeline}
    assert {r["doc_id"] for k, r in autos.items() if k in pipeline and not queue.redirected(r["doc_id"])} <= q
    assert {r["doc_id"] for r in autos.values()} <= {r["doc_id"] for r in queue.queue(holds=BEFORE_EXTRA)} | {r["doc_id"] for r in autos.values() if queue.redirected(r["doc_id"])}
    assert queue.why_not(autos[246]["doc_id"]) == "rank 246 (auto) is held by data-even"
    assert queue.why_not(autos[228]["doc_id"]) == "rank 228 (auto) is held by A3-even-2"
    assert queue.why_not(autos[243]["doc_id"]) == "rank 243 (auto) is held by data-even"
    assert queue.why_not(autos[277]["doc_id"]) == "rank 277 (auto) is held by A3-even-2"
    assert queue.why_not(autos[275]["doc_id"]) == "rank 275 (auto) is held by A12b"

# ------------------------------------------------------------------------------------------------------------------------------ build
def test_a_report_without_its_prose_is_held_and_its_code_filled_part_is_audited_clean():
    got = auto.build(AUTOS, _facts(), {})
    assert got["status"] == "held" and len([k for k in got["held"] if k != "quickview"]) == got["stats"]["slots"]
    assert got["stats"]["untraced"] == 0
    # the facts-only text is too thin for the Quick view's 8-12 minutes (task #890): held for that too, with the minutes said
    assert got["stats"]["quick_minutes"] < 8 and "Quick view reads in" in got["held"]["quickview"][0]
    assert not [e for e in got["errors"] if "not in the fact file" in e or "live figure" in e or "P/E" in e]
    assert got["report"]["path"] == "/learn/sectors/automobile-and-auto-components/automobiles" and got["report"]["title"] == "Automobiles"


def test_prose_that_puts_one_companys_figure_on_another_is_held_on_the_server():
    f = _facts()
    bad = {"peer.read": "Bajaj Auto earns a return on equity of {{c.M&M.roe}}, the most of the leaders. " + "The leaders differ. " * 60}
    got = auto.build(AUTOS, f, bad)
    assert "peer.read" in got["held"] and any("Mahindra & Mahindra's figure" in w for w in got["held"]["peer.read"])


# ------------------------------------------------------------------------------------------------------------------------------ the database
async def _clean(conn):
    await conn.execute("DELETE FROM deep_auto_doc")
    await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'deep_auto_publish'")


async def test_versions_are_kept_held_with_reasons_and_publishing_waits_for_the_switch(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _clean(conn)
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'deep_auto_publish'") is False   # off by default
        r1 = await auto.receive(conn, AUTOS, _facts(), {}, "new", model="m", prompt_version="p", run_id="r1")
        assert r1["status"] == "held" and r1["version"] == 1
        # a report whose every check passes: written, never published while the switch is off
        monkeypatch.setattr(auto, "build", lambda doc_id, facts, prose: {"report": {"doc_id": doc_id, "sections": []}, "held": {}, "errors": [],
                                                                         "warns": [], "status": "written",
                                                                         "stats": {"untraced": 0, "slots": 56, "held": 0}})
        r2 = await auto.receive(conn, AUTOS, _facts(), {"x": "y"}, "new")
        assert (r2["status"], r2["version"]) == ("written", 2)
        assert await auto.published(conn) == {}
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'deep_auto_publish'")
        assert (await auto.receive(conn, AUTOS, _facts(), {"x": "y"}, "shadow"))["status"] == "written"      # shadow never publishes
        r4 = await auto.receive(conn, AUTOS, _facts(), {"x": "y"}, "new")
        r5 = await auto.receive(conn, AUTOS, _facts(), {"x": "y"}, "rewrite")
        assert r4["status"] == r5["status"] == "published"
        rows = await conn.fetch("SELECT version, status, sha256 FROM deep_auto_doc WHERE doc_id = $1 ORDER BY version", AUTOS)
        assert [r["status"] for r in rows] == ["held", "written", "written", "superseded", "published"]
        assert all(len(r["sha256"]) == 64 for r in rows)
        assert list(await auto.published(conn)) == [AUTOS]
        held = json.loads(await conn.fetchval("SELECT held FROM deep_auto_doc WHERE doc_id = $1 AND version = 1", AUTOS))
        assert held["overview.intro"] == ["not written yet"]
        await _clean(conn)


def test_a_published_report_is_laid_over_the_seed_but_never_over_a_sessions_report():
    before = content.content_hash()
    free = queue.queue(holds=BEFORE_EXTRA)[0]["doc_id"]    # a doc with no session report on main
    try:
        d = pack.set_overlay({free: {"doc_id": free, "sections": [], "eb": "Industry · Deep report"},
                              "A-I-financial-services--banks": {"doc_id": "x", "sections": []}})
        assert d and pack.doc(free, "full")["eb"] == "Industry · Deep report"
        assert free in pack.deep_ids() and pack.has(free, "full")
        assert pack.doc("A-I-financial-services--banks", "full")["doc_id"] == "A-I-financial-services--banks"   # the session's file stays
        assert content.content_hash() != before                     # the next learn-docs run writes the new version
    finally:
        assert pack.set_overlay({}) == ""
    assert content.content_hash() == before and free not in pack.deep_ids()


async def test_the_console_panel_route_is_for_administrators_only(app, anon):  # noqa: F811
    from finlit.auth import crypto
    assert (await anon.get("/api/admin/learn/deep-auto")).status_code in (401, 403)
    a = await make_admin(app, "deepauto862@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    r = await a.get("/api/admin/learn/deep-auto")
    assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
    body = r.json()
    assert body["switch"] is False and body["queue"]["total"] == len(queue.queue()) and body["queue"]["sessionRanks"] == {"odd": 143, "even": 226}
    # the console lists queue.SESSION_HOLDS as they stand (moved again on 23 Dec 2026, the coordinator; the first matching row wins)
    assert [(h["session"], h["first"], h["last"], h["left"]) for h in body["queue"]["sessionHolds"]] == [
        ("A3-odd", 145, 195, []), ("A3-odd-2", 197, 225, [219]),
        ("data-even", 243, 245, [244]), ("A3-even-2", 228, 245, [235, 237]),
        ("data-even", 246, 263, []), ("A3-odd-2", 264, 273, []),
        ("data-even", 274, 276, [275]), ("A3-even-2", 277, 282, [278]), ("A12b", 274, 282, [])]
    assert [(h["session"], h["first"], h["last"], h["left"]) for h in body["queue"]["sessionHolds"]] == [
        (s, f, la, list(left)) for s, _q, f, la, left in queue.SESSION_HOLDS]   # and the panel never drifts from the holds the pipeline uses
    assert body["shadow"]["docs"] == 0 and body["counts"]["published"] == 0


async def test_the_90_day_guard_queues_a_rewrite_at_75_days_and_flags_any_report_past_90(store):  # noqa: F811
    from datetime import date
    got = auto.build(AUTOS, _facts(), {})
    assert got["report"]["data_period"] == {"prices": "2026-12-17", "quarter": "Jul–Sep 2026"} and got["report"]["written"]
    async with store.pool.acquire() as conn:
        await _clean(conn)
        for v, (doc, days) in enumerate([("A-I-power--power", 74), ("A-I-construction--construction", 75), ("A-I-chemicals--chemicals-petrochemicals", 95)], 1):
            await conn.execute("""INSERT INTO deep_auto_doc (doc_id, version, mode, status, facts, report, sha256, written_at)
                                  VALUES ($1, 1, 'new', 'published', '{}'::jsonb, '{}'::jsonb, 'x', now() - make_interval(days => $2))""", doc, days)
        due = await auto.due_rewrites(conn, date.today())
        assert [(d["doc_id"], d["late"]) for d in due] == [("A-I-chemicals--chemicals-petrochemicals", True), ("A-I-construction--construction", False)]
        body = await auto.summary(conn)
        assert body["rewrites"]["maxDays"] == 90 and len(body["rewrites"]["late"]) == 1
        assert isinstance(body["rewrites"]["sessionReportsLate"], list)
        await _clean(conn)



def _writerlike(rep, frac):
    """Prose shaped like the writer's: sentences of fifteen words, `frac` of each slot's most words, one paragraph per slot."""
    out = {}
    for slot in rep.slots():
        n = int(max(slot.words) * frac)
        out[slot.id] = " ".join(("word " * 14 + "end.").capitalize() for _ in range(n // 15))
    return out


@pytest.mark.parametrize("frac", [0.5, 1.0])
def test_written_prose_keeps_the_quick_view_within_eight_to_twelve_minutes(frac):
    """Task #890's rule (tests/test_report_quickview_890.py) for the pipeline's reports: each slot's long paragraph is split at its sentence
    breaks, so the Quick view's openings stay short; one long paragraph per slot read in about 23 minutes before."""
    from finlit.learn.autowrite import handles, sections
    f = _facts()
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=AUTOS)
    doc, _held = sections.assemble(rep, reg, _writerlike(rep, frac), check=lambda *a: [])
    assert 8 <= auto.quick_minutes(AUTOS, doc) <= 12
    paras = [len(re.sub(r"<[^>]+>", " ", p).split()) for s in doc["sections"] for p in re.findall(r"<p>[\s\S]*?</p>", s["body_html"])]
    assert max(paras) <= 75                      # 70 words plus a handle's figure at most


def test_a_statements_refreshed_fact_file_keeps_every_pipeline_paragraph_within_the_cap():
    """A fact file with the stored balance sheet and cash flow (--refresh statements, #2084) adds the statements note to Balance sheet and
    quality; that note read 85 words as one paragraph, over the 75-word cap above, so it is two paragraphs (A12b, 22 Dec 2026)."""
    from finlit.learn.autowrite import handles, sections
    f = _facts()
    assert any(r.get("statements") for r in f.get("results_top") or []), "the autos fact file carries the stored statements"
    reg = handles.Registry(f)
    doc, _held = sections.assemble(sections.skeleton(f, reg, doc_id=AUTOS), reg, _writerlike(sections.skeleton(f, reg, doc_id=AUTOS), 1.0),
                                   check=lambda *a: [])
    bs = next(s for s in doc["sections"] if s["key"] == "bs")
    assert "Cash conversion is cash from operations over net profit" in bs["body_html"]           # the note is there
    paras = [len(re.sub(r"<[^>]+>", " ", p).split()) for s in doc["sections"] for p in re.findall(r"<p>[\s\S]*?</p>", s["body_html"])]
    assert max(paras) <= 75


def test_a_sub_industry_whose_page_redirects_to_its_industry_is_never_queued_or_published():
    """A14 and the coordinator (21 Dec 2026; tests/test_learn_890_deep_redirect.py): a single-child sub's page redirects to its industry, so
    its report would sit unseen; the pipeline writes the industry's report instead."""
    from finlit.learn import tree
    subs = [d for d, n in tree.by_id().items() if n.get("canonical")]
    assert subs
    q = {r["doc_id"] for r in queue.queue()}
    assert not q & set(subs)
    ranked = {r["doc_id"] for r in queue.ranking()}
    sub = next(d for d in subs if d in ranked and not queue.session_holds(next(r for r in queue.ranking() if r["doc_id"] == d)))
    assert "redirects to its industry" in queue.why_not(sub)
    assert queue.redirected(sub) == tree.by_id()[sub]["canonical"]
    assert queue.redirected(AUTOS) is None


def test_the_ranking_marks_every_redirected_sub_as_covered_by_its_industry():
    # the coordinator, 21 Dec 2026: the blank rows of the top 227 were all redirect subs; marked so nobody takes them for unwritten
    md = (ROOT / "docs" / "learn-deep" / "A3-RANKING.md").read_text(encoding="utf-8")
    status = {ln.split("`")[1]: ln.rstrip().rstrip("|").rsplit("|", 1)[1].strip() for ln in md.splitlines() if ln.startswith("| ") and "`" in ln}
    top = [r for r in queue.ranking() if r["queue"] in ("odd", "even")]
    for r in top:
        if queue.redirected(r["doc_id"]) and r["status"] != "deep":
            assert status[r["doc_id"]] == "redirect", r
    assert all(status[r["doc_id"]] != "redirect" for r in top if not queue.redirected(r["doc_id"]))    # and only those
