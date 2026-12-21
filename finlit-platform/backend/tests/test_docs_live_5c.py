"""UPGRADE-PLAN section 4 / 5c (the owner, 20 Dec 2026): the AI scorecard's coverage row counts the documents live AND fresh, by kind, each
within its own refresh rule (ask/scorecard.docs_live, _docs_live): industry deep reports, company documents (A4), economy, index and tool
documents; scheme (A6) and world (A7) documents are said to be not built yet. Target: 600 by 31 Jan 2027. Read-only on the data."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from finlit.ask import scorecard as SC
from test_integration import store  # noqa: F401

pg = pytest.mark.integration


def test_each_kind_is_shown_with_its_count_and_the_total_against_600():
    line, n = SC.docs_live({"industry": {"live": 55, "fresh": 50}, "company": {"live": 2000, "fresh": 1990}, "economy": {"live": 41, "fresh": 41},
                            "index": {"live": 7, "fresh": 7}, "tool": {"live": 45, "fresh": 45}, "scheme": None, "world": None})
    assert n["fresh"] == 2133 and n["live"] == 2148 and n["target"] == 600 and n["met"] is True and n["targetBy"] == "31 Jan 2027"
    assert line.startswith("Documents live and fresh, each within its own refresh rule (UPGRADE-PLAN 5c): 2133 of the target 600 by 31 Jan 2027 (met).")
    assert "Industry deep reports: 50 fresh of 55 live" in line and "Company documents (A4): 1990 fresh of 2000 live" in line
    assert "Scheme documents (A6): not built yet" in line and "World documents (A7): not built yet" in line
    assert n["byKind"]["scheme"] == {"live": None, "fresh": None, "rule": n["byKind"]["scheme"]["rule"]} and "not built" in n["byKind"]["scheme"]["rule"]
    assert [k for k, _, _ in SC.DOC_KINDS] == list(n["byKind"])                                # every kind, in one order, each with its rule


def test_short_of_the_target_says_by_how_much_and_a_missing_table_is_not_built():
    line, n = SC.docs_live({"industry": {"live": 35, "fresh": 35}, "economy": {"live": 41, "fresh": 0}})
    assert n["fresh"] == 35 and n["met"] is False and "35 of the target 600 by 31 Jan 2027 (565 short)." in line
    assert "Economy documents: 0 fresh of 41 live" in line and "Company documents (A4): not built yet" in line


def test_the_coverage_row_leads_with_the_count_and_keeps_its_other_lines():
    docs = {"industry": {"live": 35, "fresh": 35}, "company": {"live": 0, "fresh": 0}}
    r = SC.coverage_row(5, 227, 0, 2400, 1712, docs=docs)
    assert r["lines"][0].startswith("Documents live and fresh") and r["numbers"]["docsLiveFresh"]["fresh"] == 35
    assert r["lines"][1] == SC.coverage_row(5, 227, 0, 2400, 1712)["lines"][0]                 # the row's own lines follow, unchanged
    assert "docsLiveFresh" not in SC.coverage_row(5, 227, 0, 2400, 1712)["numbers"]            # not read: no line, no number


@pg
async def test_each_kind_counts_fresh_within_its_own_rule(store, monkeypatch):  # noqa: F811
    from finlit.learn import pack
    monkeypatch.setattr(pack, "deep_ids", lambda: ["ZZ-DEEP-1", "ZZ-DEEP-2"])
    async with store.pool.acquire() as conn:
        tr = conn.transaction()
        await tr.start()
        try:
            before = await SC._docs_live(conn)
            old = datetime.now(timezone.utc) - timedelta(hours=SC.LEARN_SYNC_H + 2)
            for i, (doc_id, fam, level, tpl, at, full) in enumerate((
                    ("ZZ-DEEP-1", "A", "industry", "T1-D", None, True),          # fresh deep report
                    ("ZZ-DEEP-2", "A", "industry", "T1-D", None, True),          # live, but its written figures moved with no rewrite since
                    ("ZZ-TOOL-1", "D", "tool", "T10", None, False),               # fresh tool doc
                    ("ZZ-TOOL-2", "D", "tool", "T10", old, False),                # not re-synced within 30 h
                    ("ZZ-ECO-1", "B", "economy", "T6", None, False))):            # fresh text, but its data job's run decides
                await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, has_full_report, status, updated_at) "
                                   "VALUES ($1, $2, $3, $4, $1, $1, $5, $6, 'live', coalesce($7, now()))",
                                   doc_id, fam, tpl, level, f"/zz/{doc_id.lower()}", full, at)
                if full:
                    await conn.execute("INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, as_of) "
                                       "VALUES ($1, 'full', 'ov', 1, 1, 'Overview', 'core', 'free', now())", doc_id)
            await conn.execute("INSERT INTO doc_facts (doc_id, level, grp, facts, fingerprint, digest, moved_at) "
                               "VALUES ('ZZ-DEEP-2', 'industry', 'g', '{}', '{}', 'd', now() - interval '1 day') "
                               "ON CONFLICT (doc_id) DO UPDATE SET moved_at = EXCLUDED.moved_at")
            for sym, hours in (("ZZDOCA", 1), ("ZZDOCB", SC.COMPANY_DOC_H + 5)):
                await conn.execute("INSERT INTO company_docs (symbol, title, doc, built_at) VALUES ($1, $1, $2::jsonb, now() - make_interval(hours => $3))",
                                   sym, json.dumps({}), float(hours))
            await conn.execute("DELETE FROM job_runs WHERE job = 'macro'")
            mid = await SC._docs_live(conn)
            await conn.execute("INSERT INTO job_runs (job, started_at, finished_at, status) VALUES ('macro', now() - interval '1 hour', now(), 'ok')")
            after = await SC._docs_live(conn)
        finally:
            await tr.rollback()

    def d(x, y, kind, k):
        return y[kind][k] - x[kind][k]
    assert after["industry"] == {"live": 2, "fresh": 1}                                         # only the deep ids count; the moved one is not fresh
    assert d(before, after, "tool", "live") == 2 and d(before, after, "tool", "fresh") == 1
    assert d(before, after, "company", "live") == 2 and d(before, after, "company", "fresh") == 1
    assert mid["economy"]["fresh"] == 0 and after["economy"]["fresh"] >= 1                     # no macro run in its window: no economy doc is fresh
    assert after["scheme"] is None and after["world"] is None


@pg
async def test_a_published_rewrite_after_the_move_makes_the_deep_report_fresh_again(store, monkeypatch):  # noqa: F811
    from finlit.learn import pack
    monkeypatch.setattr(pack, "deep_ids", lambda: ["ZZ-DEEP-3"])
    async with store.pool.acquire() as conn:
        tr = conn.transaction()
        await tr.start()
        try:
            await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, has_full_report, status) "
                               "VALUES ('ZZ-DEEP-3', 'A', 'T1-D', 'industry', 'z', 'z', '/zz/deep-3', true, 'live')")
            await conn.execute("INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, as_of) "
                               "VALUES ('ZZ-DEEP-3', 'full', 'ov', 1, 1, 'Overview', 'core', 'free', now())")
            await conn.execute("INSERT INTO doc_facts (doc_id, level, grp, facts, fingerprint, digest, moved_at) "
                               "VALUES ('ZZ-DEEP-3', 'industry', 'g', '{}', '{}', 'd', now() - interval '2 days')")
            stale = (await SC._docs_live(conn))["industry"]
            await conn.execute("INSERT INTO doc_rewrite (doc_id, section_key, body_html, status, written_by, published_at) "
                               "VALUES ('ZZ-DEEP-3', 'ov', '<p>x</p>', 'published', 'test', now())")
            fresh = (await SC._docs_live(conn))["industry"]
        finally:
            await tr.rollback()
    assert stale == {"live": 1, "fresh": 0} and fresh == {"live": 1, "fresh": 1}
