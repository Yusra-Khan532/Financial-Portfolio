"""Task #623 (the coordinator, 22 Dec 2026): the weekly retrieval test kept stopping at its time limit (12 of 60 on 20 Dec: 1,770 s, about 16 s a
search with nine modes), so its measure was not real. Now every question gets the core modes first (keywords, keywords and meaning, our vectors,
the two funnels), then the re-ranked modes while time is left, each reporting how many questions it was asked; one search is cut at
SEARCH_SECONDS and every error is named by mode (timeouts included); the seconds each mode took are kept, so the slow one shows."""
import asyncio

import pytest

from finlit.ask import passages as DP

ITEMS = [{"link": f"https://t623/{i}", "page": 2, "question": f"What did the bank say {i}?", "symbol": "HDFCBANK", "kind": "Call transcript"}
         for i in range(6)]


def _hit(p):
    return {"pages": [{"link": p, "page": 2}]}


@pytest.fixture
def fake(monkeypatch):
    calls = {"reranked": 0}

    async def frozen(store, client, model, n, deadline):
        return ITEMS[:n], 0

    async def search(store, q, symbols=None, k=6, key="", qvec=None, own_qv=None, own_model=None):
        return _hit(ITEMS[int(q.split()[-1].rstrip("?"))]["link"])

    async def funnel_search(store, q, ctx, key="", k=6, qvec=None, rerank_key="", own_qv=None, own_model=None, local_rerank=False):
        i = int(q.split()[-1].rstrip("?"))
        if rerank_key:
            calls["reranked"] += 1
            await asyncio.sleep(0.6)                          # the slow mode
        if i == 3 and not rerank_key and own_qv is None:
            raise ValueError("bad funnel")                    # an error, named
        return _hit(ITEMS[i]["link"]), {}

    async def stats(store):
        return {}

    from finlit.ask import ownvec, ownrank
    from finlit import ai_modes
    monkeypatch.setattr(DP, "frozen_questions", frozen)
    monkeypatch.setattr(DP, "search", search)
    monkeypatch.setattr(DP, "funnel_search", funnel_search)
    monkeypatch.setattr(DP, "stats", stats)
    monkeypatch.setattr(ownvec, "encoder", lambda: None)
    monkeypatch.setattr(ownrank, "available", lambda: False)
    monkeypatch.setattr(ai_modes, "outside", lambda *a: True)
    return calls


class _Store:
    pool = None


async def test_every_question_gets_the_core_modes_before_any_slow_mode(fake, monkeypatch):
    res = await DP.evaluate(_Store(), "key", "", n=6, max_minutes=1.5 / 60, client=object())     # 1.5 s: the core modes for all 6 fit, re-ranking does not
    assert res["tested"] == 6 and "stopped" not in res                                           # every question tested on the core modes
    assert res["summary"]["keywords"]["asked"] == 6 and res["summary"]["funnel"]["asked"] == 5   # one funnel error, named below
    assert res["rerankedTested"] < 6 and res["rerankedStopped"].startswith("time: ")              # the slow mode says how far it got
    assert res["summary"]["reranked"]["asked"] == res["rerankedTested"]                         # its share is over the questions it was asked
    assert res["errorsByMode"]["funnel"] == {"ValueError": 1} and res["errors"] == 1
    assert set(res["secondsByMode"]) >= {"keywords", "funnel", "reranked"} and res["secondsByMode"]["reranked"] >= 0.5


async def test_one_search_is_cut_at_its_limit_and_named_a_timeout(fake, monkeypatch):
    monkeypatch.setattr(DP, "SEARCH_SECONDS", 0.2)
    res = await DP.evaluate(_Store(), "key", "", n=2, client=object())
    assert res["errorsByMode"]["reranked"] == {"timeout": 2} and res["tested"] == 2 and res["summary"]["keywords"]["asked"] == 2
