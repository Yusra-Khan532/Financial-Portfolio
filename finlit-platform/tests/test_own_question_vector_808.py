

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
    assert await DP.has_work(store, "pk-test") is False                       # passages all cut: nothing left for Perplexity to do
    res = await DP.run(store, "pk-test", max_minutes=1)
    assert res["status"] == "ok" and "local" in res["embedded"]["skipped"]
    got = await DP.search(store, "capex guidance", symbols=["LT"], key="pk-test")   # our question vector over our passage vectors
    assert got["meaning"] >= 1 and got["pages"][0]["page"] == 2
