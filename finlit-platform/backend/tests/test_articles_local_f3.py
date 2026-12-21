"""FinLit AI plan F3 (the owner, 18 Dec 2026: FinLit must not depend on outside AI): filing articles written from the document's own sentences by
rules, checked like the model's (quote on its page, figures printed there), compared with the model's article, and read by FinLit AI only where
no model article exists. No outside host is ever called."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.ask import articles as A, articles_local as L
from finlit.earnings.transcripts import extract_pages
from finlit.jobs.registry import build_jobs

FIX = Path(__file__).parent / "fixtures" / "earnings" / "transcript_q2fy27.pdf"
IST = timezone(timedelta(hours=5, minutes=30))


def _pages():
    return extract_pages(FIX.read_bytes(), 120)


def test_a_transcripts_local_article_is_its_own_sentences_each_on_its_page():
    pages = _pages()
    art, chk = L.write("Call transcript", pages)
    assert chk["kept"] >= 5 and chk["dropped_total"] == 0
    secs = art["sections"]
    assert {"overview", "capex", "questions"} <= set(secs)
    for pts in secs.values():
        for p in pts:
            assert p["point"] == p["quote"] and p["quote"] in " ".join(str(pages[p["page"] - 1]).split())     # the filed words, on the page cited
    assert any("1,200 crore" in p["point"] for p in secs["capex"])
    assert secs["questions"][0]["point"].startswith("Analyst, Brokerage One: Can you explain")


def test_wrapped_lines_are_joined_and_table_rows_and_bullets_kept_apart():
    page = "Revenue for the quarter grew 14 percent year on year, driven by\nvolumes in the specialty segment.\nRevenue 4,820 4,229 3,950 9,100\n• Margins improved"
    u = L.unwrap(page).split("\n")
    assert u[0] == "Revenue for the quarter grew 14 percent year on year, driven by volumes in the specialty segment."
    assert u[1].startswith("Revenue 4,820") and u[2].startswith("•")
    assert not L.sentences("Kindly take the same on record. Regulation 30 of the SEBI listing obligations requires this disclosure.")


def test_the_check_drops_what_is_not_on_its_page():
    art, chk = A.check({"sections": {"capex": [{"point": "We plan to spend 9,999 crore on a new plant this year here.", "page": 1,
                                                 "quote": "We plan to spend 9,999 crore on a new plant this year here."}]}}, _pages(), "Call transcript")
    assert chk["kept"] == 0 and chk["dropped"]["quote_not_found"] == 1


def test_the_comparison_counts_what_the_model_and_the_local_article_share():
    model = {"sections": {"overview": [{"point": "Revenue grew 14% to 4,820 crore.", "page": 1}], "guidance": [{"point": "Margins 20 to 22 percent.", "page": 2}],
                          "risks": [{"point": "Chinese imports.", "page": 3}]}}
    local = {"sections": {"overview": [{"point": "Revenue for the quarter grew 14 percent to 4,820 crore rupees.", "page": 1}],
                          "guidance": [{"point": "We expect margins to stay in a range of 20 to 22 percent.", "page": 2}]}}
    c = L.compare(local, model)
    assert (c["modelSections"], c["bothSections"], c["sectionsPct"]) == (3, 2, 66.7)
    assert c["bothFigures"] == c["modelFigures"] and c["figuresPct"] == 100.0 and c["pagesPct"] == 66.7


def test_the_local_writer_never_calls_an_outside_host(monkeypatch):
    import httpx

    def refuse(*a, **k):
        raise AssertionError("an outside host was called")
    monkeypatch.setattr(httpx.AsyncClient, "send", refuse)
    monkeypatch.setattr(httpx.Client, "send", refuse)
    art, chk = L.write("Call transcript", _pages())
    assert chk["kept"] > 0


def test_the_job_is_registered_light_and_gentle_in_market_hours():
    j = next(x for x in build_jobs({}) if x.name == "doc-articles-local")
    assert j.cls == "light" and j.probe == "doc-articles-local" and j.resumable and "write-local-articles" in j.argv
    assert L.market_hours(datetime(2026, 12, 16, 11, tzinfo=IST)) and not L.market_hours(datetime(2026, 12, 16, 20, tzinfo=IST))
    from finlit.jobs.probes import build
    assert "doc-articles-local" in build(None)


# ------------------------------------------------------------------------------------------------ with the real database
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401


@pg
async def test_the_job_writes_compares_and_finlit_ai_reads_a_local_article_only_where_no_model_article_exists(store):  # noqa: F811
    from finlit.ask import docstore
    pages = _pages()
    a, b = "https://test-f3/a.pdf", "https://test-f3/b.pdf"
    try:
        for link in (a, b):
            assert await docstore.put_pages(store, link, "ZZF3", "Call transcript", "Transcript", date.today(), pages)
        model = {"sections": {"overview": [{"point": "Revenue grew 14 percent to 4,820 crore rupees.", "page": 1, "quote": "x"}]}}
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM doc_articles_local WHERE link LIKE 'https://test-f3/%'")
            await conn.execute("INSERT INTO doc_articles (link, symbol, kind, filed, status, article, checks, model, prompt, cost_micro, tries, made_at) "
                               "VALUES ($1, 'ZZF3', 'Call transcript', current_date, 'ok', $2::jsonb, '{}'::jsonb, 'm', $3, 0, 1, now()) "
                               "ON CONFLICT (link) DO UPDATE SET status = 'ok', article = EXCLUDED.article", a, json.dumps(model), A.PROMPT_VERSION)
        rep = await L.run(store, max_minutes=2, limit=50)
        assert rep["written"] >= 2 and rep["compared"] >= 1 and rep["againstModel"]["figuresPct"] == 100.0
        async with store.pool.acquire() as conn:
            got = {r["link"]: r for r in await conn.fetch("SELECT link, rules, compare FROM doc_articles_local WHERE link LIKE 'https://test-f3/%'")}
            assert got[a]["compare"] is not None and got[b]["compare"] is None and got[b]["rules"] == L.RULES
            read = await A.articles_for(conn, [a, b], limit=2)
            s = await L.summary(conn)
        assert read[0]["link"] == a and "written" not in read[0]                       # the model's article where there is one
        assert read[1]["link"] == b and read[1]["written"].startswith("from the document's own sentences")
        assert s["documents"] >= 2 and s["compared"] >= 1
        assert await L.has_work(store) is not None
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM doc_articles_local WHERE link LIKE 'https://test-f3/%'")
            await conn.execute("DELETE FROM doc_articles WHERE link LIKE 'https://test-f3/%'")
            await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test-f3/%'")
