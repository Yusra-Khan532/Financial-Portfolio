"""FinLit AI plan F1 (task #782): every reply an outside model gives a public-input feature is kept with its input and the checks' verdict."""
import json

import pytest

from finlit.ai import ledger as L
from finlit.ai import pairs as P
from test_integration import store  # noqa: F401  (fixture)


def test_the_store_is_shown_against_its_cap():
    assert P.store_state(1_000_000_000, 3000)["state"] == "ok"
    w = P.store_state(2_500_000_000, 3000)
    assert w["state"] == "warn" and w["pct"] == 83.3 and "PAIRS_STORE_CAP_MB" in w["note"]
    assert P.store_state(3_100_000_000, 3000)["state"] == "over"


def test_only_public_features_are_kept_compressed_and_traced():
    r = P.row("doc-articles", "claude-haiku-4-5", "pages of a filing " * 200, '{"points": []}', "passed", {"kept": 5}, {"link": "https://x/y.pdf"})
    assert r[0] == "doc-articles" and len(r[2]) == len(r[3]) == 64 and r[6] == "passed"
    assert P.unpack(r[4]).startswith("pages of a filing") and r[9] < r[10]               # stored compressed, smaller than the text
    assert json.loads(r[8])["link"] == "https://x/y.pdf"
    assert P.row("router:impact", "m", "news", "{}", "failed", None, None)[0] == "router:impact"
    for feature in ("ask", "portfolio-summary", "rerank", "fact-check", "answer-check", "bank-check"):     # may hold member text: never kept
        assert P.row(feature, "m", "x", "y", "passed", None, None) is None
    assert P.row("doc-articles", "m", "x", "   ", "passed", None, None) is None             # no reply, no lesson
    cut = P.over_cap(r)
    assert P.unpack(cut[4]) == "" and cut[2] == r[2] and P.unpack(cut[5]) == '{"points": []}' and "inputLeftOut" in json.loads(cut[8])
    big = P.row("doc-kpis", "m", "a" * (P.MAX_TEXT + 10), "y", "weird", None, None)
    assert json.loads(big[8])["promptCutAt"] == P.MAX_TEXT and big[6] == "unchecked"


@pytest.mark.integration
async def test_pairs_are_written_once_counted_and_exported(store):  # noqa: F811
    P._buf[:] = []                     # rows other tests' calls left in this process are not this test's
    L.use_pool(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM training_pairs WHERE feature LIKE 'doc-kpis' AND refs->>'t782' = '1'")
    try:
        for _ in range(2):                                    # the same input and reply twice: kept once
            P.keep("doc-kpis", "claude-haiku-4-5", "the KPI prompt t782", '{"values": [1]}', "passed", {"kept": 1}, {"t782": "1"})
        P.keep("doc-kpis", "claude-haiku-4-5", "the KPI prompt t782", '{"values": [2]}', "failed", {"kept": 0}, {"t782": "1"})
        P.keep("ask", "m", "a member's question", "an answer", "passed", None, None)        # never kept
        assert len(P._buf) == 3
        await P.flush()
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM training_pairs WHERE refs->>'t782' = '1'") == 2
            assert await conn.fetchval("SELECT count(*) FROM training_pairs WHERE feature = 'ask'") == 0
        c = await P.counts(store.pool)
        kpi = next(f for f in c["features"] if f["feature"] == "doc-kpis")
        assert c["store"]["capMb"] == 3000 and c["store"]["tableMb"] >= 0
        assert kpi["byVerdict"].get("passed", 0) >= 1 and kpi["byVerdict"].get("failed", 0) >= 1 and c["storedMb"] >= 0 and c["growth"]
        lines = [json.loads(x) async for x in P.export(store.pool, "doc-kpis", "failed")]
        mine = [x for x in lines if x["refs"].get("t782") == "1"]
        assert len(mine) == 1 and mine[0]["input"] == "the KPI prompt t782" and mine[0]["output"] == '{"values": [2]}' and mine[0]["grade"] == {"kept": 0}
    finally:
        P._buf[:] = []
        L.use_pool(None)
        async with store.pool.acquire() as conn:      # the test database only
            await conn.execute("DELETE FROM training_pairs WHERE refs->>'t782' = '1'")


async def test_a_filing_article_keeps_its_pair_with_the_checks_verdict():
    from finlit.ask import articles as A
    from test_ask_620 import GOOD, PAGES, FakeClient
    P._buf[:] = []
    try:
        doc = {"symbol": "HDFCBANK", "kind": "Investor presentation", "filed": "2026-10-18", "title": "Q2", "pages": PAGES, "link": "https://t782/a.pdf"}
        status, art, checks, _ = await A.write_one(FakeClient(GOOD), "claude-haiku-4-5", doc)
        bad, *_ = await A.write_one(FakeClient("not json"), "claude-haiku-4-5", doc)
        rows = [r for r in P._buf if r[0] == "doc-articles"]
        assert status == "ok" and bad == "failed" and [r[6] for r in rows] == ["passed", "failed"]
        assert P.unpack(rows[0][5]) == GOOD and "HDFCBANK" in P.unpack(rows[0][4]) and json.loads(rows[0][8])["link"] == "https://t782/a.pdf"
    finally:
        P._buf[:] = []


def test_question_bank_answers_are_kept_with_the_runs_own_score():
    from finlit.ask.check import qbank_pair
    P._buf[:] = []
    try:
        qbank_pair("bank", "b-1", "What is HDFC Bank's CASA ratio?", "HDFC Bank's CASA ratio was 34%.", 86, {"model": "m", "engine": "claude"})
        qbank_pair("bank", "b-2", "What is TCS's margin?", "No data.", 40, {"model": "m"})
        qbank_pair("bank", "b-3", "What is X?", "", 0, {})                      # no answer, no pair
        assert [(r[0], r[6]) for r in P._buf] == [("ask-qbank", "passed"), ("ask-qbank", "failed")]
        assert json.loads(P._buf[0][8]) == {"set": "bank", "qid": "b-1", "level": None}
    finally:
        P._buf[:] = []

