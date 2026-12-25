"""Task #808 (FinLit AI B1b, F4 part 2): the document search makes the question's vector with our own model (bge-small, in the image) in place of
Perplexity's when there is no Perplexity key or the question-vector AI mode is local, while the server's memory switch OWN_QUERY_VECTORS is on;
off, the search stays on keywords (today). Perplexity is never asked in that case."""
from datetime import date

import pytest

from finlit.ask import ownvec as OV, passages as DP
from test_integration import store  # noqa: F401
from test_ownvec_759 import FakeEncoder, _clean, _keep

pg = pytest.mark.integration


async def _setup(store, monkeypatch):  # noqa: F811
    await _clean(store, keep_learn_vectors=True)   # the Learn pieces' vectors are kept: see _clean
    enc = FakeEncoder()
    monkeypatch.setattr(OV, "encoder", lambda: enc)
    await _keep(store, "https://test808/lt", "LT", "Call transcript", date(2026, 10, 20),
                ["Order inflow rose 22% to Rs 65,000 crore", "Our capex guidance for FY27 stays at Rs 18,000 crore", "Thank you all for joining"])
    await OV.run(store, enc=enc, free=lambda: 4000, limit=100_000)

    async def no_perplexity(key, text, *a, **k):
        if key:                                   # with no key it returns None at once, as today (no call is made)
            raise AssertionError("Perplexity must not be asked")
        return None
    monkeypatch.setattr(DP, "embed_query", no_perplexity)
    return enc


@pg
async def test_without_a_perplexity_key_our_own_question_vector_finds_by_meaning(store, monkeypatch):  # noqa: F811
    await _setup(store, monkeypatch)
    monkeypatch.setenv("OWN_QUERY_VECTORS", "on")
    got = await DP.search(store, "capex guidance", symbols=["LT"], key="")
    assert got["meaning"] >= 1 and got["pages"][0]["page"] == 2


@pg
async def test_with_the_memory_switch_off_the_search_stays_on_keywords(store, monkeypatch):  # noqa: F811
    await _setup(store, monkeypatch)
    monkeypatch.setenv("OWN_QUERY_VECTORS", "off")
    got = await DP.search(store, "capex guidance", symbols=["LT"], key="")
    assert got["meaning"] == 0 and got["keyword"] >= 1


@pg
async def test_with_a_key_and_outside_mode_perplexity_stays_and_in_local_mode_ours_is_used(store, monkeypatch):  # noqa: F811
    await _setup(store, monkeypatch)
    monkeypatch.setenv("OWN_QUERY_VECTORS", "on")
    monkeypatch.setattr(DP, "own_query_first", lambda: True)                    # the question-vector mode local (task #794's switch)
    got = await DP.search(store, "capex guidance", symbols=["LT"], key="pk-test")
    assert got["meaning"] >= 1                                                    # no AssertionError: Perplexity was not asked
    monkeypatch.setattr(DP, "own_query_first", lambda: False)                   # outside mode with a key: Perplexity is asked, as today
    with pytest.raises(AssertionError, match="Perplexity must not be asked"):
        await DP.search(store, "capex guidance", symbols=["LT"], key="pk-test")




# ------------------------------------------------------------------------------------------------ task #809 (F4 part 3): our own passage vectors

@pg
async def test_in_passage_local_mode_doc_index_sends_nothing_to_perplexity_and_the_search_reads_ours(store, monkeypatch):  # noqa: F811
    await _setup(store, monkeypatch)
    monkeypatch.setenv("OWN_QUERY_VECTORS", "on")
    monkeypatch.setattr(DP, "_local", lambda feature: feature == "passage_vectors")

    async def no_embedding(*a, **k):
        raise AssertionError("Perplexity must not embed passages in local mode")
    monkeypatch.setattr(DP, "embed_pending", no_embedding)
    assert DP.own_passages_only() and DP.own_query_first()
    # nothing for Perplexity to do in local mode, although our passages have no Perplexity meaning (in outside mode they would be due). Asked of the
    # Perplexity part itself: has_work is also True while any other kept document in the database waits to be cut, which other tests leave behind
    assert await DP.embedding_due(store, "pk-test") is False
    async with store.pool.acquire() as conn:
        uncut = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM document_pages WHERE passages_at IS NULL)")
    assert await DP.has_work(store, "pk-test") is uncut                       # with every page cut, nothing left for the job
    with monkeypatch.context() as m:
        m.setattr(DP, "_local", lambda feature: False)                       # outside mode: the same passages wait for Perplexity's meaning
        assert await DP.embedding_due(store, "pk-test") is True and await DP.has_work(store, "pk-test") is True
        assert await DP.embedding_due(store, "") is False                    # and never without a key
    res = await DP.run(store, "pk-test", max_minutes=1)
    assert res["status"] == "ok" and "local" in res["embedded"]["skipped"]
    got = await DP.search(store, "capex guidance", symbols=["LT"], key="pk-test")   # our question vector over our passage vectors
    assert got["meaning"] >= 1 and got["pages"][0]["page"] == 2
