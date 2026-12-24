"""A1 (the coordinator, 24 Dec 2026, from B7's read of the owner's M9/M10 run): FinLit found the right company for every named question (Titan
Company, HDFC Bank, Maruti Suzuki and Tata Motors' companies, Eternal for Zomato; the "which Titan?" and "which Tata Motors?" ask-backs in the
run were the other site's), yet no answer card answered: each reply was the data rung's, in 3 to 9 s. card_for ran its cards one after another
inside card_lookup's single try, so one card's fault anywhere in the chain turned into no card at all, and nothing said which card. Now each card
runs in its own try: a card that fails is logged by name and the next card is tried; a card that takes more than a second is logged with its time,
so the live log shows which card stalls. A timeout still ends the lookup (card_lookup's limit), as before."""
from __future__ import annotations

import asyncio
import logging

import pytest

from finlit.ask import cards, companies as C


class _Redis:
    async def get(self, key):
        return None

    async def set(self, *a, **k):
        return True


class _Pool:
    def acquire(self):
        raise AssertionError("the pool is not reached: a card earlier in the chain answered")


class _Store:
    redis, pool = _Redis(), _Pool()


CARD = {"kind": "results", "text": "HDFC Bank Ltd (HDFCBANK): its latest quarterly results, Sep 2026. [FinLit company report, quarterly results]",
        "pages": [], "sources": [], "shared": False, "subject": {"kind": "company", "id": "HDFCBANK"}}
Q2 = "Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?"


async def _boom(*a, **k):
    raise RuntimeError("a route that answered something unexpected")


async def _none(*a, **k):
    return None


@pytest.fixture
def chain(monkeypatch):
    """Every card before the results card does nothing; the test then makes some of them fail."""
    monkeypatch.setenv("ASK_CARDS", "on")
    for name in ("glossary_answer", "holders_card", "live_card", "versus_card"):
        monkeypatch.setattr(cards, name, _none)
    monkeypatch.setattr(cards, "_calc_card", lambda q: None)
    async def results(gw, store, question, page_symbol):
        return CARD
    monkeypatch.setattr(cards, "results_card", results)
    return monkeypatch


async def test_one_card_failing_never_sinks_the_cards_after_it(chain, caplog):
    chain.setattr(cards, "holders_card", _boom)
    chain.setattr(cards, "live_card", _boom)
    with caplog.at_level(logging.WARNING, logger="finlit.ask.cards"):
        got = await cards.card_for(_Store(), object(), Q2, ["free"])
    assert got is CARD                                                         # the results card still answers
    failed = [r.getMessage() for r in caplog.records if "failed" in r.getMessage()]
    assert failed == ["ask cards: the holders card failed (RuntimeError); the next card is tried",
                      "ask cards: the live card failed (RuntimeError); the next card is tried"]


async def test_a_slow_card_is_logged_with_its_time(chain, caplog):
    async def slow_versus(gw, question):
        await asyncio.sleep(1.1)
    chain.setattr(cards, "versus_card", slow_versus)
    with caplog.at_level(logging.INFO, logger="finlit.ask.cards"):
        await cards.card_for(_Store(), object(), Q2, ["free"])
    assert any(r.getMessage().startswith("ask cards: the versus card took 1.") for r in caplog.records)


async def test_a_timeout_still_ends_the_lookup(chain):
    async def slow(gw, question):
        await asyncio.sleep(5)
    chain.setattr(cards, "holders_card", slow)
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(cards.card_for(_Store(), object(), Q2, ["free"]), 0.05)   # never swallowed as "a card failed"


async def test_the_pool_cards_each_in_their_own_try(monkeypatch, caplog):
    monkeypatch.setenv("ASK_CARDS", "on")
    for name in ("glossary_answer", "holders_card", "live_card", "versus_card", "results_card", "value_card"):
        monkeypatch.setattr(cards, name, _none)
    monkeypatch.setattr(cards, "_calc_card", lambda q: None)
    monkeypatch.setattr(cards, "kpi_card", _boom)
    async def profile(gw, question, page_symbol=None):
        return dict(CARD, kind="profile")
    monkeypatch.setattr(cards, "profile_card", profile)

    class Conn:
        pass

    class Acq:
        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    class Pool:
        def acquire(self):
            return Acq()

    class Store(_Store):
        pool = Pool()
    with caplog.at_level(logging.WARNING, logger="finlit.ask.cards"):
        got = await cards.card_for(Store(), object(), "What does Titan Company do?", ["free"])
    assert got["kind"] == "profile"
    assert "ask cards: the kpi card failed (RuntimeError); the next card is tried" in [r.getMessage() for r in caplog.records]


# The run's names, as companies.find reads them (#2621 makes "an Indian bank" and "Embassy Office Parks REIT" mean no company / the REIT)
ROWS = [["TITAN", "Titan Company Ltd"], ["TITANBIO", "Titan Biotech Ltd"], ["ETERNAL", "Eternal Ltd"], ["INDIANB", "Indian Bank"],
        ["EMBASSY", "Embassy Office Parks REIT"], ["EMBDL", "Embassy Developments Ltd"], ["HDFCBANK", "HDFC Bank Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)


@pytest.mark.parametrize("q, want", [
    ("What does Titan do, and how has its business changed over the last five years?", ["TITAN"]),     # never Titan Biotech, never both
    ("How has Titan's business changed over the last few years", ["TITAN"]),
    ("Tell me about Zomato.", ["ETERNAL"]),                                                            # Zomato is now Eternal
    ("What are the biggest risks for an Indian bank investor right now?", []),                         # "an Indian bank" is no company
    ("How have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?", ["EMBASSY"]),  # the REIT, never Embassy Developments
])
def test_the_runs_names(q, want):
    assert C.find(q, NAMES, SYMBOLS, limit=2) == want


def _scaled(monkeypatch):
    """The lookup's time scaled down tenfold (6 s -> 0.6 s, 1.5 s kept for the explainer -> 0.15 s, at most 4 s a card -> 0.4 s)."""
    monkeypatch.setattr(cards, "LOOKUP_SECONDS", 0.6)
    monkeypatch.setattr(cards, "EXPLAINER_SECONDS", 0.15)
    monkeypatch.setattr(cards, "CARD_MAX_SECONDS", 0.4)


async def test_a_card_that_takes_3_s_and_answers_is_still_served(chain, monkeypatch):
    _scaled(monkeypatch)
    async def slow_results(gw, store, question, page_symbol):
        await asyncio.sleep(0.3)                                        # 3 s in life: a card reading several routes on a busy server
        return CARD
    chain.setattr(cards, "results_card", slow_results)
    assert await asyncio.wait_for(cards.card_for(_Store(), object(), Q2, ["free"]), 0.6) is CARD


async def test_a_stalled_card_leaves_the_explainer_its_time(chain, caplog, monkeypatch):
    _scaled(monkeypatch)
    async def stalled(gw, question):
        await asyncio.sleep(5)
    chain.setattr(cards, "holders_card", stalled)
    chain.setattr(cards, "results_card", _none)
    chain.setattr(cards, "value_card", _none)

    class Pool:
        def acquire(self):
            raise OSError("the pool, not reached in this test")

    class Store(_Store):
        pool = Pool()
    from finlit.ask import companyexplain
    async def explainer(gw, store, question, page_symbol):
        await asyncio.sleep(0.1)                                        # 1 s in life, inside the 1.5 s kept back for it
        return dict(CARD, kind="company")
    monkeypatch.setattr(companyexplain, "company_card", explainer)
    with caplog.at_level(logging.WARNING, logger="finlit.ask.cards"):
        got = await asyncio.wait_for(cards.card_for(Store(), object(), Q2, ["free"]), 0.6)
    assert got["kind"] == "company"
    assert any(r.getMessage().startswith("ask cards: the holders card took longer than its 0.4 s") for r in caplog.records)


def test_the_lookup_limit_is_shared_out():
    assert cards.CARD_MAX_SECONDS + cards.EXPLAINER_SECONDS < cards.LOOKUP_SECONDS   # a stalled card still leaves the explainer its time
