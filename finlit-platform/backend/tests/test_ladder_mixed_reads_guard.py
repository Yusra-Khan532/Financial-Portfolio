"""B7's dry run 3 (23 Dec 2026, the coordinator's train-23 ask): N-fx ("What is the correlation between the Nifty IT index and USD/INR over the
last year?") with the series not readable showed the open search's nearest Learn line ("Leaving a few of the 1,231 trading days out changes the
five-year result ...", on-topic score 0.00) under the not-read line. The on-topic guard ran only on answers holding Learn lines alone, so a risk,
KPI or other read beside them let any Learn line through. Now the open search's Learn lines are scored on their own whenever other reads sit beside
them: off the question, they are left out, and an answer left with only "could not read" lines becomes the honest reply. The sections of the
industry the question names are built for it and are not scored, as before; an on-topic Learn line beside other reads stays."""
from __future__ import annotations

import pytest

from finlit.ask import companies, ladder
from test_ask_563 import A, M, Gw, fx, index

N_FX = "What is the correlation between the Nifty IT index and USD/INR over the last year?"
BEST_DAYS = {"doc": "Missing the market's best days: what five years of the Nifty 50 show", "heading": "The figures",
             "section": "The figures", "as_of": "2026-12-23",
             "text": "Leaving a few of the 1,231 trading days out changes the five-year result a great deal, in both directions. The Nifty 50 is "
                     "a price index, so these figures leave out dividends.",
             "cite": "FinLit Learn: Missing the market's best days: what five years of the Nifty 50 show › The figures · 23 Dec 2026",
             "link": "/learn/economy/missing-the-markets-best-days#what"}
IT_RUPEE = {"doc": "IT - Software", "heading": "Currency", "section": "Risks and shocks", "as_of": "2026-12-23",
            "text": "The Nifty IT index and the rupee: IT companies bill in dollars, so a weaker rupee against the dollar lifts their rupee revenue; "
                    "the correlation of the Nifty IT with USD/INR over a year is usually positive.",
            "cite": "FinLit Learn: IT - Software › Risks and shocks › Currency · 23 Dec 2026", "link": "/learn/sectors/it/it-software#risk"}


@pytest.fixture(autouse=True)
def names(monkeypatch):
    async def named_in(gw, words, limit=2, skip=None):
        return []
    monkeypatch.setattr(companies, "named_in", named_in)


def gw(pieces, index_ok=False):
    routes = {"/api/macro/usdinr/daily": fx(M), "/api/learn/pieces": {"pieces": pieces}}
    if index_ok:
        routes["/api/indices/NIFIT/history"] = index(A, name="Nifty IT")
    return Gw(routes)


async def test_n_fx_series_not_read_and_an_off_topic_learn_line_is_the_honest_reply_without_it():
    got = await ladder.no_model(gw([BEST_DAYS]), N_FX, intro=ladder.DATA_INTRO_NO_MODEL)
    assert "trading days out" not in got["text"], got["text"]
    assert got["rung"] == "have", got
    assert got["text"].startswith("FinLit could not read the index and USD/INR series right now"), got["text"]


async def test_an_on_topic_learn_line_beside_the_not_read_line_stays():
    got = await ladder.no_model(gw([IT_RUPEE]), N_FX, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "IT companies bill in dollars" in got["text"], got["text"]
    assert "could not read the index and USD/INR series" in got["text"]


async def test_the_worked_correlation_stays_and_only_the_off_topic_learn_line_goes():
    got = await ladder.no_model(gw([BEST_DAYS], index_ok=True), N_FX, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "Correlation of the Nifty IT's daily returns with USD/INR's: 1.0" in got["text"], got["text"]
    assert "trading days out" not in got["text"] and "From FinLit Learn:" not in got["text"], got["text"]


def test_the_learn_block_of_the_open_search_is_dropped_whole_and_others_are_untouched():
    lines = ["- Correlation: 1.0 (x).", "", "From FinLit Learn:", "- Leaving a few of the 1,231 trading days out changes the result (FinLit Learn: "
             "Missing the market's best days › The figures · 23 Dec 2026, finlitventures.com/learn/economy/m#what)"]
    block = lines[2:]
    assert ladder.without_block(lines, block) == ["- Correlation: 1.0 (x)."]
    assert ladder.without_block(lines, []) == lines


def _env(tool, data):
    import json
    return json.dumps({"tool": tool, "data": data, "source": "FinLit", "asOf": "2026-12-23"})


async def test_another_readers_not_held_line_beside_an_off_topic_block_is_the_honest_reply():
    # OWN-AI's ask (23 Dec 2026): its new rungs write not-held lines ("FinLit's ownership records hold no ..."); beside an off-topic open
    # search block, the answer is the honest reply led by that line, never the block
    # the block passes the open search's word filter (Nifty, five, change) and is off the question (on-topic 0.00), as N-fx's was
    q = "How did FII ownership in Nifty 50 companies change over the last five years?"
    assert ladder.relevant([BEST_DAYS], q)
    reads = [("screen_shareholding", {"index": "NIF50"},
              _env("screen_shareholding", {"lines": ["- FinLit's ownership records hold no FII holdings for the Nifty 50 before September 2025."]})),
             ("search_documents", {"query": q}, _env("search_documents", {"learn": [BEST_DAYS]}))]
    got = await ladder.no_model(None, q, reads=reads, intro=ladder.DATA_INTRO_NO_MODEL, read_more=False)
    assert "trading days out" not in got["text"], got["text"]
    assert got["rung"] == "have" and got["text"].startswith("FinLit's ownership records hold no FII holdings"), got["text"]
