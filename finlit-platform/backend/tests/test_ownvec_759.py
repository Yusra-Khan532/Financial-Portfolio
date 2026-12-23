"""Task #759 (FinLit AI plan B1): FinLit's own vectors, made on our own server (ask/ownvec.py).

What must hold:
- Windows: a long text is read in windows of the model's 512 tokens, each repeating the text's context line, consecutive windows sharing tokens,
  at most MAX_WINDOWS; an empty text has none.
- A vector is kept as 384 signed bytes and read back as a unit row; a text's score is its best window's.
- The job: the Learn sections first, then the passages (the retrieval test's pages first); every text stored as soon as it is made; a section the
  loader rewrote is made again; rows whose text is gone are removed; it stops by itself (partial, resumable) when the host's free memory is low;
  without the model in the image it does nothing and says why.
- The search: with our question vector the meaning comes from our vectors (Perplexity is not asked); the company filter holds.
- The retrieval test has the own modes; the job is registered in the night shift, bulk, under the memory gate, with its probe.
- With the real model (when its files are here): a direct bank question finds the bank's asset-quality page."""

import json
from datetime import date, datetime, timezone

import numpy as np
import pytest

from finlit.ask import docstore, ownvec as OV, passages as DP
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from test_integration import ingested, store  # noqa: F401

pytestmark = pytest.mark.usefixtures("learn_measure_sample")   # the Learn part of passages.evaluate on a sample: see tests/conftest.py

pg = pytest.mark.integration

TOPICS = ["margin", "deposit", "order", "capex", "guidance", "loan", "gnpa", "cement", "export", "dividend"]


class FakeEncoder:
    """A stand-in for the model: one dimension per topic word, so pages are told apart without the 34 MB file."""
    version = "fake-v1"

    def __init__(self):
        self.calls = 0

    def windows_of(self, context, text):
        return [context + " " + text] if (text or "").strip() else []

    def _v(self, text):
        v = np.zeros(OV.DIMS, dtype=np.float32)
        for i, w in enumerate(TOPICS):
            if w in text.lower():
                v[i] = 1.0
        v[OV.DIMS - 1] = 0.05                    # never a zero vector
        return v / np.linalg.norm(v)

    def embed_windows(self, seqs):
        self.calls += 1
        return np.vstack([self._v(s) for s in seqs])

    def query(self, text):
        return self._v(text)


# ------------------------------------------------------------------------------------------------------------------ pure parts

def test_a_long_text_is_read_in_overlapping_windows_each_with_its_context():
    ctx = [7, 8, 9]
    ids = list(range(100, 1300))
    w = OV.windows(ctx, ids, cls=1, sep=2)
    assert len(w) == 3 and all(x[0] == 1 and x[-1] == 2 and x[1:4] == ctx and len(x) <= OV.WINDOW for x in w)
    body = [x[4:-1] for x in w]
    assert body[0][-OV.OVERLAP:] == body[1][:OV.OVERLAP]                                  # consecutive windows share tokens
    assert body[0][0] == 100 and body[-1][-1] == 1299                                       # nothing at either end is lost
    assert OV.windows(ctx, [], 1, 2) == [] and len(OV.windows(ctx, list(range(10_000)), 1, 2)) == OV.MAX_WINDOWS
    assert len(OV.windows(list(range(400)), [5], 1, 2)[0]) == 2 + OV.WINDOW // 4 + 1       # a long context line never takes over the window


def test_a_vector_is_kept_in_384_bytes_and_a_text_scores_by_its_best_window():
    v = np.random.default_rng(1).normal(size=OV.DIMS).astype(np.float32)
    v /= np.linalg.norm(v)
    b = OV.pack(v)
    assert len(b) == OV.DIMS and float(OV.unpack([b])[0] @ v) > 0.999
    assert OV.unpack([]).shape == (0, OV.DIMS)
    assert OV.best_per_ref(["a", "a", "b"], np.array([0.1, 0.9, 0.5])) == [("a", 0.9), ("b", 0.5)]


def test_without_the_model_files_there_is_no_encoder(monkeypatch, tmp_path):
    monkeypatch.setattr(OV, "MODEL_DIR", tmp_path)
    OV.encoder.cache_clear()
    try:
        assert OV.encoder() is None
    finally:
        OV.encoder.cache_clear()


def test_the_job_is_bulk_in_the_night_shift_under_the_memory_gate_with_its_probe():
    j = next(x for x in build_jobs({}) if x.name == "own-embed")
    assert j.cls == "bulk" and [w.window for w in j.windows] == ["NIGHT"] and j.weight_mb >= 350 and j.probe == "own-embed" and j.resumable
    assert "own-embed" in j.argv and "--max-minutes" in j.argv and "own-embed" not in LIMIT_POLICY    # resumable: no entry needed
    t = next(x for x in build_jobs({}) if x.name == "doc-search-test")
    assert t.weight_mb >= 250                                                               # the test now loads our model too
    assert {"own", "own-funnel", "own-reranked"} <= set(DP.MODES)


# ------------------------------------------------------------------------------------------------------------------ with the database

async def _clean(store, keep_learn_vectors=False):
    """keep_learn_vectors (CI speed, 22 Dec 2026): keeps the fake encoder's vectors of the Learn pieces, for tests that never count them. OV.run makes
    a vector only for a piece that has none or whose embed_sha changed, and prune drops the vectors of pieces that are gone, so after OV.run the
    rows are the same as after a full clean (FakeEncoder is deterministic); only OV.run's own "made" counts differ, which those tests do not read.
    Remaking all ~13,000 pieces (an executor hop and a transaction each) took about 95 s per test on CI. The test of the job itself
    (made["learn"] == every piece) still starts from no vectors."""
    async with store.pool.acquire() as conn:
        if keep_learn_vectors:
            await conn.execute("DELETE FROM own_vectors WHERE NOT (src = 'learn' AND model = $1)", FakeEncoder.version)
        else:
            await conn.execute("DELETE FROM own_vectors")
        await conn.execute("DELETE FROM doc_passages")
        await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test759/%'")
        await conn.execute("DELETE FROM ai_piece WHERE doc_id = 'T759'")
        await conn.execute("DELETE FROM doc WHERE doc_id = 'T759'")
    if keep_learn_vectors:
        await _bring_back_learn_vectors(store)


_KEPT_LEARN_VECTORS = {}   # fingerprint of the Learn pieces -> the fake encoder's rows for them, for this test session


async def _bring_back_learn_vectors(store):
    """Since every test gets a new database copied from the template (#2281), no Learn vector survives from an earlier test: the template holds
    the ~13,000 Learn pieces that migrate() loads but no vectors, so each keep_learn_vectors test made them all again (test_ownvec_759 went from
    283 to 584 s on CI, test_own_question_vector_808 from 127 to 451 s). The fake encoder's rows are therefore kept for the session in memory,
    keyed by a fingerprint of every Learn piece's id and embed_sha, and copied back into a database that has none; the first test of a session
    makes them with OV.run itself. Rows are used only for exactly the same pieces, and OV.run still remakes a piece whose embed_sha changed and
    prunes a gone one, so the end state equals a rebuild from no vectors: test_kept_learn_vectors_equal_a_fresh_rebuild proves it row for row."""
    async with store.pool.acquire() as conn:
        if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM own_vectors WHERE src = 'learn' AND model = $1)", FakeEncoder.version):
            return                                                    # the old drop-and-migrate store (TEST_DB_TEMPLATE=0) kept them already
        rows = _KEPT_LEARN_VECTORS.get(await _pieces_key(conn))
        if rows:
            await conn.copy_records_to_table("own_vectors", records=rows, columns=["src", "ref", "win", "model", "sha", "emb"])
            await conn.execute("ANALYZE own_vectors")   # a new copy's statistics say the table is empty: without this, pending_learn's
            return                                      # NOT EXISTS reads the whole table once per piece and passes asyncpg's time limit
    await OV.run(store, enc=FakeEncoder(), free=lambda: 4000, limit=1_000_000)   # no passages are left (deleted above): only the Learn pieces
    await _remember_learn_vectors(store)


async def _pieces_key(conn):
    """The fingerprint of the Learn pieces the loader wrote (every piece's id and embed_sha); the tests' own T759 pieces are left out."""
    return await conn.fetchval("SELECT md5(coalesce(string_agg(piece_id || ':' || coalesce(embed_sha, ''), ',' ORDER BY piece_id), '')) "
                               "FROM ai_piece WHERE doc_id <> 'T759'")


async def _remember_learn_vectors(store):
    """Keeps, for the session, the fake encoder's rows of the loader's Learn pieces once OV.run has made every one of them from no vectors (in
    _bring_back_learn_vectors, or in the job test below, which runs first in this file: one build of every piece fewer per shard)."""
    async with store.pool.acquire() as conn:
        key = await _pieces_key(conn)
        if key not in _KEPT_LEARN_VECTORS:
            _KEPT_LEARN_VECTORS[key] = [tuple(r) for r in await conn.fetch(
                "SELECT v.src, v.ref, v.win, v.model, v.sha, v.emb FROM own_vectors v JOIN ai_piece p ON p.piece_id = v.ref AND p.embed_sha = v.sha "
                "WHERE v.src = 'learn' AND v.model = $1 AND p.doc_id <> 'T759'", FakeEncoder.version)]


async def _learn(store, piece_id, text):
    """A Learn piece as the loader writes it (task #760: our vectors are made of the pieces), with its embed_sha."""
    from finlit.learn import chunker
    key = piece_id.split("#")[-1].split("~")[0]
    esha = chunker.embed_sha(chunker.embed_context("Test", key, "Balance sheet"), chunker.embed_text(text, []))
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, title) VALUES ('T759', 'A', 'T1-D', 'industry', 'X', "
                           "'Test', '/learn/test759', 'Test') ON CONFLICT DO NOTHING")
        await conn.execute("INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, tokens_est, "
                           "page_version, embed_sha, tsv) VALUES ($1, $2, 'T759', 'full', $3, 1, 'Balance sheet', 'free', $4, $5, 10, 1, $6, "
                           "to_tsvector('english', $5)) ON CONFLICT (piece_id) DO UPDATE SET text = EXCLUDED.text, embed_sha = EXCLUDED.embed_sha",
                           piece_id, piece_id.split("~")[0], key, datetime.now(timezone.utc), text, esha)


async def _keep(store, link, sym, kind, filed, pages):
    assert await docstore.put_pages(store, link, sym, kind, f"{sym} {kind}", filed, pages)


@pg
async def test_the_job_makes_learn_then_passages_remakes_a_rewritten_section_and_removes_what_is_gone(store, monkeypatch):
    await _clean(store)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _learn(store, "T759:full#bs~1", "Deposits and loans of the banks; GNPA fell")
    await _keep(store, "https://test759/hdfc", "HDFCBANK", "Investor presentation", date(2026, 10, 18),
                ["Asset quality: GNPA was 1.24% at the end of the quarter, against 1.33% a year ago", "Deposits grew 15.1% year on year; the loan book grew 10% in the quarter"])
    await _keep(store, "https://test759/acc", "ACC", "Results filing", date(2026, 10, 20), ["Cement volumes rose in the quarter; the operating margin fell to 7.0%"])
    assert await OV.has_work(store)
    async with store.pool.acquire() as conn:
        sections = await conn.fetchval("SELECT count(*) FROM ai_piece")                    # other tests' Learn docs are loaded too
    res = await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)
    assert res["status"] == "ok" and res["made"]["learn"] == sections and res["made"]["passage"] == 3 and not res["moreToDo"]
    assert res["totals"]["passages_done"] == 3 and res["totals"]["learn_done"] == sections and not await OV.has_work(store)
    await _remember_learn_vectors(store)                                                     # every piece was made from no vectors: kept
    again = await OV.run(store, enc=enc, free=lambda: 4000)
    assert again["made"] == {"learn": 0, "passage": 0, "windows": 0}                       # nothing is made twice
    await _learn(store, "T759:full#bs~1", "Rewritten: capex guidance of the banks")         # the loader rewrote the piece
    assert (await OV.run(store, enc=enc, free=lambda: 4000))["made"]["learn"] == 1
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM document_pages WHERE link = 'https://test759/acc'")  # a pruned document takes its passages
    assert (await OV.run(store, enc=enc, free=lambda: 4000))["removed"] == 1


@pg
async def test_the_job_stops_by_itself_when_the_server_is_short_of_memory(store, monkeypatch):
    await _clean(store, keep_learn_vectors=True)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _keep(store, "https://test759/tcs", "TCS", "Call transcript", date(2026, 10, 10), ["Deal wins and margin guidance for the year"])
    waits = []

    async def sleep(s):
        waits.append(s)

    res = await OV.run(store, enc=enc, free=lambda: 120, sleep=sleep)
    assert res["status"] == "partial" and "free memory" in res["reason"] and res["made"]["passage"] == 0 and waits == [20, 20, 20]
    assert enc.calls == 0 and await OV.has_work(store)                                       # nothing was run; the next night continues


async def _learn_rows(store):
    async with store.pool.acquire() as conn:
        return [tuple(r) for r in await conn.fetch("SELECT ref, win, model, sha, emb FROM own_vectors WHERE src = 'learn' AND model = $1 "
                                                   "ORDER BY ref, win", FakeEncoder.version)]


@pg
async def test_kept_learn_vectors_equal_a_fresh_rebuild(store, monkeypatch):
    """The proof behind _clean(keep_learn_vectors=True) (CI speed, 22 Dec 2026): the Learn vectors a test keeps from earlier tests, topped up by
    OV.run, are row for row and byte for byte the vectors a rebuild from no vectors makes (ref, window, model, embed_sha, vector bytes), and every
    Learn piece has one. If FakeEncoder or OV.run ever stopped being deterministic, or OV.run stopped remaking a changed piece, this fails."""
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _clean(store, keep_learn_vectors=True)
    await _learn(store, "T759:full#bs~1", "Deposits and loans of the banks; GNPA fell")
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)           # tops up what earlier tests kept (makes all if this test runs alone)
    await _clean(store, keep_learn_vectors=True)                               # keeps T759's vector although its piece is removed here
    await _learn(store, "T759:full#bs~1", "Rewritten: capex guidance of the banks")   # ... and comes back changed: its kept vector must be remade
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)
    kept = await _learn_rows(store)
    await _clean(store)                                                         # nothing kept: the rebuild from no vectors
    await _learn(store, "T759:full#bs~1", "Rewritten: capex guidance of the banks")
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)
    fresh = await _learn_rows(store)
    async with store.pool.acquire() as conn:
        pieces = await conn.fetchval("SELECT count(*) FROM ai_piece")
    assert kept and kept == fresh
    assert len({r[0] for r in fresh}) == pieces


@pg
async def test_the_retrieval_tests_pages_are_made_first(store, monkeypatch):
    await _clean(store, keep_learn_vectors=True)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _keep(store, "https://test759/new", "INFY", "Results filing", date(2026, 11, 1), ["Newest filing: the board declared an interim dividend of Rs 10"])
    await _keep(store, "https://test759/old", "INFY", "Annual report", date(2025, 6, 1), ["Cover page of the annual report for the year", "Export markets grew in the year across regions", "The order book stood at a record at the end of the year"])
    from finlit.mf import _set_meta
    async with store.pool.acquire() as conn:
        await _set_meta(conn, DP.TESTSET_KEY, {"items": [{"link": "https://test759/old", "page": 3, "question": "q"}]})
        first = await OV.pending_passages(conn, enc.version, 1)
        await _set_meta(conn, DP.TESTSET_KEY, {"items": []})
    assert first[0]["page"] == 3 and first[0]["symbol"] == "INFY"


@pg
async def test_the_search_reads_our_vectors_and_never_asks_perplexity(store, monkeypatch):
    await _clean(store, keep_learn_vectors=True)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _keep(store, "https://test759/lt", "LT", "Call transcript", date(2026, 10, 20),
                ["Order inflow rose 22% to Rs 65,000 crore", "Our capex guidance for FY27 stays at Rs 18,000 crore", "Thank you all for joining"])
    await _keep(store, "https://test759/ultra", "ULTRACEMCO", "Call transcript", date(2026, 10, 21), ["Capex guidance: new cement plants"])
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)

    async def no_perplexity(*a, **k):
        raise AssertionError("Perplexity must not be asked in the own mode")
    monkeypatch.setattr(DP, "embed_query", no_perplexity)
    got = await DP.search(store, "how much will they spend on new plants and machinery", symbols=["LT"], own_qv=enc.query("capex guidance"),
                          own_model=enc.version)
    assert got["meaning"] >= 1 and got["pages"][0]["page"] == 2 and got["pages"][0]["symbol"] == "LT"     # by meaning; the company filter holds
    funnel, _ = await DP.funnel_search(store, "LT capex guidance", {}, own_qv=enc.query("capex guidance"), own_model=enc.version)
    assert funnel["pages"][0]["page"] == 2


@pg
async def test_with_the_real_model_a_bank_question_finds_the_banks_page(store, monkeypatch):
    enc = OV.encoder()
    if enc is None:
        pytest.skip("the exported embedding model is not here (scripts/export_embed_model.py)")
    await _clean(store)
    await _keep(store, "https://test759/real-hdfc", "HDFCBANK", "Investor presentation", date(2026, 10, 18),
                ["Asset quality: gross non-performing assets were 1.24% of advances and net NPA 0.42% at 30 September 2026",
                 "Branch network: 9,500 branches across 4,000 cities"])
    await _keep(store, "https://test759/real-acc", "ACC", "Results filing", date(2026, 10, 20),
                ["Cement sales volume rose 12% to 11.2 million tonnes; EBITDA per tonne fell on higher fuel costs"])
    async with store.pool.acquire() as conn:                 # the passages only (the Learn sections are the other tests' subject)
        for r in await conn.fetch("SELECT id, symbol, kind, filed, page, text FROM doc_passages"):
            vecs = enc.embed_windows(enc.windows_of(DP.header(r["symbol"], r["kind"], r["filed"], r["page"]), r["text"]))
            await OV._store(conn, "passage", str(r["id"]), enc.version, vecs)
    # measured 18 Dec 2026: a direct question finds its page (0.74 against 0.62); a loose paraphrase ("how much of the lending has gone bad") did
    # not (0.57 against the branch page's 0.60): why Perplexity stays until the weekly retrieval test compares both (docs/ASK-AI.md, task #759)
    q = enc.query("What is the gross NPA of HDFC Bank?")
    async with store.pool.acquire() as conn:
        top = await OV.search(conn, "passage", q, enc.version)
        first = await conn.fetchrow("SELECT symbol, page FROM doc_passages WHERE id = $1", int(top[0][0]))
    assert (first["symbol"], first["page"]) == ("HDFCBANK", 1)
    await _clean(store)


@pg
async def test_the_weekly_retrieval_test_measures_our_vectors_beside_the_others(store, monkeypatch):
    from finlit.ask import rerank as RR
    from test_ask_623 import Reader, Writer, _docs
    await _clean(store, keep_learn_vectors=True)
    await _docs(store)
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    monkeypatch.setattr(RR, "client_for", lambda key: Reader())
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)
    res = await DP.evaluate(store, "key", "", n=4, client=Writer())
    assert {"keywords", "funnel", "reranked", "own", "own-funnel", "own-reranked"} == set(res["summary"])
    assert res["summary"]["own"]["asked"] == res["tested"] and res["ownCoverage"]["model"] == "fake-v1" and res["ownCoverage"]["passages_done"] >= 4
