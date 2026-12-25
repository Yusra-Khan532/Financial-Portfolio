"""Task #615: FinLit AI searches every kept company document by keywords and by meaning (ask/passages.py; Multibagg's hybrid retrieval).

What must hold:
- Passages: every page worth searching, a long page in parts at paragraph breaks; made the moment a document is kept, and by the job for the rest.
- Keywords: a strict match first, then any word; figures and codes are their own words; filters by company, kind and date.
- Meaning: passages embedded a document at a time in their document's context (Perplexity's request shape: model, nested input, input_type
  document, base64 int8); the question embedded as a query; without the key, keywords answer alone.
- Fusion: reciprocal rank; pages come back whole, with document, date, page, link and what found them.
- The tool: in the one fixed list, cites pages, never breaks an answer; the doc-index job is registered with its probe."""

import base64
import json
from datetime import date

import httpx
import numpy as np
import pytest

from finlit.ask import docstore, passages as DP, tools as T
from finlit.jobs.registry import build_jobs
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------------------------ pure parts

def test_passages_are_pages_worth_searching_and_long_pages_in_parts():
    long_page = "\n\n".join([f"Paragraph {i}: " + "revenue grew strongly in the quarter. " * 20 for i in range(12)])
    got = DP.split(["", "Cover", "Net interest margin was 3.4% in Q2 FY27, against 3.5% a year ago.", long_page])
    assert got[0] == (3, 0, "Net interest margin was 3.4% in Q2 FY27, against 3.5% a year ago.")
    parts = [g for g in got if g[0] == 4]
    assert len(parts) > 1 and all(g[1] >= 1 for g in parts) and all(len(g[2]) <= DP.PART_CHARS + 50 for g in parts)
    assert "".join(g[2] for g in parts).count("Paragraph") == 12                      # nothing lost


def test_a_long_document_is_embedded_in_windows():
    w = DP.windows([(1, "a" * 60_000), (2, "b" * 50_000), (3, "c" * 10)], limit=100_000)
    assert [[pid for pid, _ in x] for x in w] == [[1], [2, 3]]


def test_a_rare_word_counts_more_than_a_common_one():
    assert DP.idf(1000, 3) > DP.idf(1000, 400) > 0


def test_reciprocal_rank_fusion_rewards_what_both_searches_found():
    fused = DP.fuse([1, 2, 3], [3, 4, 1])
    assert [pid for pid, _ in fused][:2] == [1, 3] and fused[0][1] == pytest.approx(1 / 61 + 1 / 63)


def test_kept_embeddings_become_unit_rows():
    raw = bytes(np.array([3] * DP.DIMS, dtype=np.int8).tobytes())
    assert DP.decode(base64.b64encode(raw).decode()) == raw
    m = DP.as_matrix([raw, bytes(DP.DIMS)])
    assert np.allclose(np.linalg.norm(m[0]), 1.0) and not m[1].any()
    with pytest.raises(ValueError):
        DP.decode(base64.b64encode(b"\x01\x02").decode())


def test_the_tool_is_in_the_one_fixed_list_before_the_filing_history_and_says_what_it_reads():
    names = [t.name for t in T.TOOLS]
    assert names.index("search_documents") == names.index("search_company_filings") - 1
    d = next(x for x in T.definitions() if x["name"] == "search_documents")
    assert d["input_schema"]["required"] == ["query"] and "by keywords and by meaning" in d["description"]
    assert T.label("search_documents", {"symbol": "TCS"}) == "Searching the company documents (TCS)"


def test_the_doc_index_job_is_registered_with_its_probe():
    j = next(x for x in build_jobs({}) if x.name == "doc-index")
    assert "index-documents" in j.argv and j.probe == "doc-index" and j.resumable and j.interval_min


# ------------------------------------------------------------------------------------------------------------------ a stand-in for Perplexity

WORDS = ["margin", "deposit", "order", "capex", "guidance", "loan", "gnpa", "solar", "export", "dividend"]


def vec(text: str) -> bytes:
    """A toy meaning: one dimension per topic word (enough to tell pages apart)."""
    v = np.zeros(DP.DIMS, dtype=np.int8)
    for i, w in enumerate(WORDS):
        if w in text.lower():
            v[i] = 100
    return v.tobytes()


def fake_perplexity(seen):
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append(body)
        b64 = lambda t: base64.b64encode(vec(t)).decode()       # noqa: E731
        if body["input_type"] == "query":
            return httpx.Response(200, json={"object": "list", "data": [{"object": "embedding", "index": 0, "embedding": b64(body["input"])}]})
        return httpx.Response(200, json={"object": "list", "data": [{"object": "list", "index": i, "data": [{"object": "embedding", "index": j, "embedding": b64(t)}
                                                                                                       for j, t in enumerate(doc)]} for i, doc in enumerate(body["input"])]})
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# ------------------------------------------------------------------------------------------------------------------ with the database

async def _keep(store, link, sym, kind, filed, pages):
    assert await docstore.put_pages(store, link, sym, kind, f"{sym} {kind}", filed, pages)


async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_passages")
        await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test615/%'")
        await conn.execute("UPDATE document_pages SET passages_at = now()")                     # other tests' documents count as done


@pg
async def test_a_kept_document_is_searchable_by_keyword_at_once(store):
    await _clean(store)
    await _keep(store, "https://test615/hdfc-q2", "HDFCBANK", "Investor presentation", date(2026, 10, 18),
                ["Cover page of the presentation for the quarter", "Asset quality: GNPA was 1.24% and NNPA 0.42% at the end of the quarter, Q2 FY27",
                 "Deposits grew 15.1% year on year; CASA ratio 34%"])
    await _keep(store, "https://test615/tcs-q2", "TCS", "Call transcript", date(2026, 10, 10), ["Our deal wins were USD 10 billion; margin expanded 50 bps"])
    got = await DP.search(store, "GNPA ratio", symbols=["HDFCBANK"])
    assert got["keyword"] >= 1 and got["meaning"] == 0
    top = got["pages"][0]
    assert (top["symbol"], top["document"], top["page"], top["filed"], top["foundBy"]) == ("HDFCBANK", "Investor presentation", 2, "2026-10-18", "keywords")
    assert "1.24%" in top["text"] and top["link"] == "https://test615/hdfc-q2" and top["title"] == "HDFCBANK Investor presentation"
    assert (await DP.search(store, "GNPA ratio", symbols=["TCS"]))["pages"] == []                # the company filter holds
    # no page holds every word; "quarter" is on two pages, "deposits" on one: the rarer word decides (idf), as Multibagg's BM25 lesson
    loose = await DP.search(store, "what happened to deposits in the quarter", symbols=["HDFCBANK"])
    assert [p["page"] for p in loose["pages"]][0] == 3 and len(loose["pages"]) == 3
    assert (await DP.search(store, "deal wins", kinds=["Annual report"]))["pages"] == []
    assert (await DP.search(store, "deal wins", since=date(2026, 10, 15)))["pages"] == []


@pg
async def test_equal_scores_list_in_reading_order_wherever_postgres_stored_the_rows(store, monkeypatch):
    # The flake of the test above (OWN-AI, 22 Dec 2026): "GNPA ratio" finds page 2 (GNPA) and page 3 (ratio), each word on one page, so both
    # score the same; their order was Postgres's physical order of the rows, which follows where the free space of earlier deletes lets
    # them land (autovacuum's timing). Rows stored in the opposite order (the later page first, as reused space can place them) must list
    # the same: equal scores in reading order, page 2 first, every assertion of the test above kept.
    real = DP.index_document

    async def stored_backwards(conn, link, symbol, kind, filed, pages):
        rows = DP.split(pages)
        async with conn.transaction():
            await conn.execute("DELETE FROM doc_passages WHERE link = $1", link)
            for p, n, t in reversed(rows):                       # the later page's row stored first, so it comes first in a scan
                await conn.execute("INSERT INTO doc_passages (link, symbol, kind, filed, page, part, text) VALUES ($1, $2, $3, $4, $5, $6, $7)",
                                   link, (symbol or "").upper(), kind, filed, p, n, t)
            await conn.execute("UPDATE document_pages SET passages_at = now() WHERE link = $1", link)
        return len(rows)

    monkeypatch.setattr(DP, "index_document", stored_backwards)
    await test_a_kept_document_is_searchable_by_keyword_at_once(store)
    async with store.pool.acquire() as conn:                    # the injection took effect: page 3's row is ahead of page 2's in the table
        order = [r["page"] for r in await conn.fetch("SELECT page FROM doc_passages WHERE link = 'https://test615/hdfc-q2' ORDER BY ctid")]
    assert order == [3, 2, 1]
    monkeypatch.setattr(DP, "index_document", real)


@pg
async def test_on_a_same_day_tie_the_document_read_last_is_the_latest(store):
    """The search reads the newest document of each company and kind (task #618). Two filed the same day (a presentation and its revised copy;
    in the suite, another test's HDFCBANK presentation of 18 Oct 2026 left in the table) tied, and Postgres returned either: the search then read
    the other one and found nothing, so test_a_kept_document_is_searchable_by_keyword_at_once failed now and then (22 Dec 2026). The one read
    last wins the tie, as the one just kept is the one meant."""
    await _clean(store)
    async with store.pool.acquire() as conn:
        # other tests' HDFCBANK documents (tests 618, 620, 622, 623 keep decks and call transcripts of their own) are the newest of their kind
        # whenever one of those files ran first in the same database: this test is about its own same-day copies, so it starts without them
        # (OWN-AI, 22 Dec 2026: it failed on main cc79c44 after test_ask_618, "test618/hdfc-q2-call" listed first)
        await conn.execute("DELETE FROM document_pages WHERE symbol = 'HDFCBANK' AND link NOT LIKE 'https://test615/%'")
        for i in range(6):                     # older copies of the same day, read earlier, without passages (as _clean leaves other tests' ones)
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages, read_at, passages_at) VALUES ($1, 'HDFCBANK', "
                               "'Investor presentation', 'old', '2026-10-18', '[\"x\"]'::jsonb, now() - interval '1 day', now())",
                               f"https://test615/older-{i}")
    await _keep(store, "https://test615/hdfc-q2", "HDFCBANK", "Investor presentation", date(2026, 10, 18),
                ["Cover page of the presentation for the quarter", "Asset quality: GNPA was 1.24% and NNPA 0.42% at the end of the quarter, Q2 FY27"])
    async with store.pool.acquire() as conn:
        assert await DP.latest_links(conn, ["HDFCBANK"], None) == ["https://test615/hdfc-q2"]
    got = await DP.search(store, "GNPA ratio", symbols=["HDFCBANK"])
    assert got["keyword"] >= 1 and got["pages"][0]["link"] == "https://test615/hdfc-q2"


@pg
async def test_documents_kept_before_get_their_passages_from_the_job(store):
    await _clean(store)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('https://test615/old', 'INFY', 'Annual report', 'AR', "
                           "'2026-06-01', $1::jsonb)", json.dumps(["Infosys order book and capex plans for the coming year, in detail"]))
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('https://test615/scan', 'INFY', 'Annual report', 'scan', "
                           "'2026-06-01', $1::jsonb)", json.dumps(["", " "]))                     # a scan: no searchable page
    assert await DP.has_work(store, "")
    made = await DP.index_missing(store)
    assert made == {"documents": 2, "passages": 1} and not await DP.has_work(store, "")          # the scan is done too, never taken up again
    assert (await DP.index_missing(store)) == {"documents": 0, "passages": 0}
    assert await DP.has_work(store, "pplx-key")                                                     # with the key: meaning still to fill


@pg
async def test_meaning_is_filled_a_document_at_a_time_and_fused_with_keywords(store):
    await _clean(store)
    await _keep(store, "https://test615/lt", "LT", "Call transcript", date(2026, 10, 20),
                ["Order inflow rose 22% to Rs 65,000 crore this quarter", "Our capex guidance for FY27 stays at Rs 18,000 crore",
                 "Thank you all for joining the call today, and for your questions"])
    seen: list = []
    client = fake_perplexity(seen)
    res = await DP.embed_pending(store, "pplx-key", client=client)
    assert res["embedded"] == 3 and res["requests"] == 1
    req = seen[0]
    assert req["model"] == "pplx-embed-v2-context-0.6b" and req["input_type"] == "document" and req["encoding_format"] == "base64_int8"
    assert isinstance(req["input"][0], list) and len(req["input"][0]) == 3                          # one document, its passages in context
    assert (await DP.stats(store))["embedded"] == 3
    qv = DP.as_matrix([vec("what is the capex guidance")])[0]
    got = await DP.search(store, "how much will they spend on new plants and machinery", symbols=["LT"], qvec=qv)
    assert got["meaning"] >= 1 and got["pages"][0]["page"] == 2                                    # found by meaning, not by its words
    both = await DP.search(store, "capex guidance", symbols=["LT"], qvec=qv)
    assert both["pages"][0]["page"] == 2 and both["pages"][0]["foundBy"] == "keywords and meaning"
    await client.aclose()


@pg
async def test_without_the_key_nothing_is_embedded_and_keywords_answer(store):
    await _clean(store)
    await _keep(store, "https://test615/x", "ITC", "Results filing", date(2026, 10, 25), ["The board declared a dividend of Rs 7.85 per share for the year"])
    assert (await DP.embed_pending(store, ""))["embedded"] == 0
    assert (await DP.search(store, "dividend", key=""))["pages"][0]["symbol"] == "ITC"


async def test_the_tool_never_breaks_an_answer_and_says_what_to_do_when_nothing_matches():
    from test_ask import FakeGateway
    out = await T.run(FakeGateway({}), "search_documents", {"query": "capex guidance", "symbol": "LT"})
    assert not out["error"] and "read_company_document" in out["text"]


def test_the_retrieval_test_samples_pages_through_each_document_and_kind():
    rows = [{"link": f"d{d}", "kind": k, "page": p, "part": 0, "symbol": "X", "text": "t"} for d, k in ((1, "Annual report"), (2, "Call transcript"))
            for p in range(1, 13)]
    picks = DP.sample_pages(rows, 6)
    assert len(picks) == 6 and {p["kind"] for p in picks} == {"Annual report", "Call transcript"}
    assert all(p["page"] != 1 for p in picks)                                   # never the cover of a long document
    assert sorted(p["page"] for p in picks if p["link"] == "d1") == [3, 7, 11]  # a sixth, a half and five sixths of the way in


def test_every_passage_carries_its_context_header():
    assert DP.header("HDFCBANK", "Investor presentation", date(2026, 10, 18), 4) == "HDFCBANK | Investor presentation | 18 Oct 2026 | page 4\n"


@pg
async def test_a_page_that_never_names_its_company_is_found_by_it(store):
    await _clean(store)
    await _keep(store, "https://test615/ctx", "BAJFINANCE", "Call transcript", date(2026, 10, 22), ["Stage 3 assets were 1.06% and the coverage was 52%"])
    got = await DP.search(store, "Bajfinance stage 3 assets")
    assert got["pages"] and got["pages"][0]["symbol"] == "BAJFINANCE" and got["pages"][0]["foundBy"] == "keywords"


# ------------------------------------------------------------------------------------------------------------------ refusals (the first live run, 8 Dec 2026)
def refusing(seen, refuse):
    """A stand-in that refuses (status) any request holding a document whose first passage contains a word in `refuse`."""
    ok = fake_perplexity(seen)

    async def handler_wrap(req):
        body = json.loads(req.content)
        for doc in body["input"] if isinstance(body["input"], list) else []:
            for word, status in refuse.items():
                if any(word in t for t in doc):
                    seen.append({"refused": status, "docs": len(body["input"])})
                    return httpx.Response(status, json={"error": "refused"})
        return await ok._transport.handle_async_request(req)
    return httpx.AsyncClient(transport=httpx.MockTransport(handler_wrap))


@pg
async def test_a_refused_document_is_sent_alone_and_then_skipped_never_the_whole_run(store):
    await _clean(store)
    await _keep(store, "https://test615/a", "LT", "Call transcript", date(2026, 10, 20), ["Order inflow rose 22% to Rs 65,000 crore this quarter"])
    await _keep(store, "https://test615/b", "TCS", "Call transcript", date(2026, 10, 19), ["POISON page that Perplexity refuses for its size, say"])
    seen: list = []
    client = refusing(seen, {"POISON": 400})
    res = await DP.embed_pending(store, "pplx-key", client=client)
    assert res["embedded"] == 1 and res["skipped"] == 1 and "error" not in res
    assert [s.get("docs") for s in seen if "refused" in s] == [2, 1]                     # the pair refused, then the bad one alone
    assert not await DP.has_work(store, "pplx-key")                                         # the skipped passage is never asked again
    assert (await DP.search(store, "POISON refuses", key=""))["pages"]                      # and still found by keywords
    await client.aclose()


@pg
async def test_a_refused_key_ends_the_run_as_partial_and_keeps_what_was_done(store):
    await _clean(store)
    await _keep(store, "https://test615/k", "ITC", "Results filing", date(2026, 10, 25), ["KEYFAIL the board declared a dividend of Rs 7.85 per share"])
    client = refusing([], {"KEYFAIL": 401})
    res = await DP.embed_pending(store, "pplx-key", client=client)
    assert res["error"] == "the Perplexity key was refused (401)" and res["embedded"] == 0 and res["skipped"] == 0
    assert await DP.has_work(store, "pplx-key")                                             # tried again on the next run
    await client.aclose()


@pg
async def test_the_job_says_partial_when_the_meaning_step_failed(store, monkeypatch):
    await _clean(store)

    async def boom(*a, **k):
        return {"embedded": 0, "error": "Perplexity asked for fewer requests (429)"}
    monkeypatch.setattr(DP, "embed_pending", boom)
    res = await DP.run(store, "pplx-key", max_minutes=1)
    assert res["status"] == "partial" and res["reason"].endswith("(429)")


def test_a_window_stays_well_under_the_per_document_limit_even_for_figure_dense_text():
    assert DP.DOC_CHARS / 3 < 32_768 * 0.7 and DP.REQ_CHARS / 3 < 120_000 * 0.7
