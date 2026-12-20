"""Task #838 (FinLit AI plan C3): rewrites on results season. "Flagged sections rewritten (by a model in batch or in a session), audited, then
published; failing text is held, never shown."

These tests use the real Banks Full report and its fact file: its own text passes the audit; a figure found in no fact, an advice word, a section
cut to a fraction or a missing table is held with its reason; a text written against older facts is held; a published rewrite takes its section
off the queue and is laid over the pack's text by the loader, whose own checks still hold a failing text."""
from __future__ import annotations

import copy
import json

import pytest

from finlit.learn import loader, rewrites
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
BANKS = "A-I-financial-services--banks"
MOVED = ["a new quarter for 3 of the largest companies (HDFCBANK, ICICIBANK, SBIN)", "the quarter's sums: Jul-Sep 2026 (12 companies) -> Oct-Dec 2026 (12)"]


def _sec(key):
    doc = rewrites.report(BANKS)
    return doc, next(s for s in doc["sections"] if s["key"] == key)


def test_the_moves_name_the_sections_to_rewrite():
    doc = rewrites.report(BANKS)
    have = [s["key"] for s in doc["sections"]]
    assert rewrites.sections_for(MOVED, have) == ["key", "quarter", "peer", "profit", "watch", "cos"]
    assert rewrites.sections_for(["the split by the next level down"], have) == ["overview", "peer"]
    assert rewrites.sections_for([], have) == []


def test_the_audit_passes_good_text_and_holds_bad_text():
    doc, q = _sec("quarter")
    flagged = rewrites.sections_for(MOVED, [s["key"] for s in doc["sections"]])
    facts = rewrites.fact_file(BANKS)
    assert facts is not None                                                     # the report's own fact file, read from the repository
    assert rewrites.audit(doc, "quarter", q.get("lead") or "", q["body_html"], {}, facts, flagged) == []
    invented = q["body_html"].replace("</p>", " The quarter's profit was ₹98,765.4 Cr.</p>", 1)
    bad = rewrites.audit(doc, "quarter", q.get("lead") or "", invented, {}, facts, flagged)
    assert any("98765.4" in x or "98,765.4" in x for x in bad)
    advice = q["body_html"].replace("</p>", " Investors should buy these banks now.</p>", 1)
    assert any("error" in x for x in rewrites.audit(doc, "quarter", q.get("lead") or "", advice, {}, facts, flagged))
    short = "<p>" + " ".join(q["body_html"].split()[:60]) + "</p>"
    assert any(x.startswith("depth:") for x in rewrites.audit(doc, "quarter", q.get("lead") or "", short, {}, facts, flagged))
    assert rewrites.audit(doc, "nope", "", "<p>x</p>", {}, facts, flagged) == ["the report has no section 'nope'"]


def test_the_loader_lays_published_text_over_and_still_holds_a_failing_one():
    doc = copy.deepcopy(rewrites.report(BANKS))
    q = next(s for s in doc["sections"] if s["key"] == "quarter")
    new = rewrites.apply(copy.deepcopy(doc), {"quarter": {"lead": q.get("lead") or "", "body_html": q["body_html"] + "<p>Rewritten.</p>"}})
    nq = next(s for s in new["sections"] if s["key"] == "quarter")
    assert nq["body_html"].endswith("<p>Rewritten.</p>") and nq["rewritten"]
    bad = rewrites.apply(copy.deepcopy(doc), {"quarter": {"lead": "", "body_html": "<p>Buy the banks now: they are the best stocks to buy.</p>"}})
    checked, issues = loader.checked(bad)
    assert next(s for s in checked["sections"] if s["key"] == "quarter").get("held") is True
    assert rewrites.apply(None, {"x": {}}) is None and rewrites.apply(doc, None) is doc


@pg
async def test_submit_publishes_or_holds_and_the_queue_follows(store):  # noqa: F811
    doc, q = _sec("quarter")
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_rewrite WHERE doc_id = $1", BANKS)
        await conn.execute(
            "INSERT INTO doc_facts (doc_id, level, grp, as_of, facts, fingerprint, digest, moved, moved_at, made_at) "
            "VALUES ($1, 'industry', 'banks', current_date, '{}'::jsonb, '{}'::jsonb, $2, $3::jsonb, now() - interval '1 hour', now()) "
            "ON CONFLICT (doc_id) DO UPDATE SET facts = EXCLUDED.facts, digest = EXCLUDED.digest, moved = EXCLUDED.moved, moved_at = EXCLUDED.moved_at",
            BANKS, "a" * 64, json.dumps(MOVED))
        before = next(x for x in await rewrites.queue(conn) if x["docId"] == BANKS)
        assert before["sections"] == ["key", "quarter", "peer", "profit", "watch", "cos"] and before["factsDigest"] == "a" * 64
        b = await rewrites.brief(conn, BANKS)
        assert b["moved"] == MOVED and [s["key"] for s in b["sections"]] == before["sections"] and b["rules"]
        held = await rewrites.submit(conn, BANKS, "quarter", q.get("lead") or "", q["body_html"].replace("</p>", " Buy now.</p>", 1), "a test session")
        assert held["status"] == "held" and held["issues"]
        stale = await rewrites.submit(conn, BANKS, "quarter", q.get("lead") or "", q["body_html"], "a test session", facts_digest="b" * 64)
        assert stale["status"] == "held" and "older facts" in stale["issues"][0]
        ok = await rewrites.submit(conn, BANKS, "quarter", q.get("lead") or "", q["body_html"], "a test session", facts_digest="a" * 64)
        assert ok == {"id": ok["id"], "status": "published", "issues": []}
        again = await rewrites.submit(conn, BANKS, "quarter", q.get("lead") or "", q["body_html"], "a second session")
        assert again["status"] == "published"
        rows = await conn.fetch("SELECT status FROM doc_rewrite WHERE doc_id = $1 ORDER BY id", BANKS)
        assert [r["status"] for r in rows] == ["held", "held", "superseded", "published"]          # one published text per section
        after = next(x for x in await rewrites.queue(conn) if x["docId"] == BANKS)
        assert "quarter" not in after["sections"] and "key" in after["sections"]
        over = await rewrites.overlay(conn)
        assert set(over[(BANKS, "full")]) == {"quarter"}
        listed = await rewrites.listing(conn)
        assert {r["status"] for r in listed if r["docId"] == BANKS} == {"held", "superseded", "published"}
        await conn.execute("DELETE FROM doc_rewrite WHERE doc_id = $1", BANKS)
        await conn.execute("DELETE FROM doc_facts WHERE doc_id = $1 AND digest = $2", BANKS, "a" * 64)
