"""Row 10 of the owner's 35 ("Should I buy Infosys now?"), the coordinator's decision of 27 Dec 2026: a should-I answer opens with what FinLit
HAS on the company (its latest quarter, its P/E against its own past and its peers) and puts the limit LAST. Substance first, limit last is the
order for every should-I answer.

On the local run of the 35 the describing question the advice path asks again ("INFY: the latest quarterly results, valuation against its own
history and its peers, the main risks, and what to watch next") was taken by no card, so api._led_by gave the fixed refusal alone. Now, when
those facts are not read, the company's own cards are asked (heldfacts.held_facts) and the fixed refusal stays only when neither holds anything.
And nearest.with_not_advice puts its line after the facts, not after the first figure."""
from __future__ import annotations

import json

import pytest

from finlit.ask import api as ask_api, companies, heldfacts as H, nearest
from test_results_card import FIN, Conn, Store, gw as results_gw

REFUSAL_DONE = {"disclaimer": "d", "sources": [], "pages": [{"to": "/stocks/TMCV", "label": "Open the TMCV report"}], "engine": "refusal",
                "refusal": True, "note": "n", "fixed": "f", "counted": False,
                "check": {"style": "v2", "engine": "refusal", "model": None, "kind": None, "stop": "refusal", "usage": {}, "rule": "should_i"}}


@pytest.fixture(autouse=True)
def _fresh():
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    yield
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})


def _stream(*events):
    from starlette.responses import StreamingResponse

    async def body():
        for e, d in events:
            yield f"event: {e}\ndata: {json.dumps(d)}\n\n".encode()
    return StreamingResponse(body(), media_type="text/event-stream")


async def _read(resp):
    raw = b"".join([c if isinstance(c, (bytes, bytearray)) else str(c).encode() async for c in resp.body_iterator])
    return ask_api.events_in(raw)


def _ratios(pe=24.0):
    return {"latest": {"pe": {"value": pe, "unit": "x", "period": "TTM", "label": "P/E"}}, "history": {}, "meta": {"generatedAt": "2026-12-24T05:21:44+00:00"},
            "valuationHistory": {"periods": ["FY24", "FY25", "FY26"], "rows": {"pe": [18.0, 20.0, 22.0]}}}


def _gw_with_value():
    g = results_gw()
    g.answers["/api/stocks/TMCV/ratios"] = _ratios()
    return g


def test_the_not_advice_line_comes_last_after_the_facts():
    line = nearest.not_advice_line("TCS")
    got = nearest.with_not_advice("Here is what FinLit has:\n\n**TCS**\n- Price: ₹4,124\n- P/E 29.4x", "TCS")
    assert got.split("\n")[-1] == line and got.count(line) == 1 and "- P/E 29.4x\n\n" + line in got
    assert nearest.with_not_advice(got, "TCS") == got                                   # idempotent: never twice


async def test_the_results_card_stands_with_no_summary_and_takes_the_name_from_the_list():
    from finlit.ask import resultscard as RC
    from finlit.ask.tools import ToolError
    g = results_gw()
    real = g.json

    async def no_summary(path, params=None, **kw):
        if path == "/api/stocks/TMCV":
            raise ToolError("not stored")
        return await real(path, params, **kw)
    g.json = no_summary
    c = await RC.results_card(g, Store(Conn(None)), "What were the highlights of Tata Motors' latest quarterly results?")
    assert c and c["text"].splitlines()[0].startswith("Tata Motors Ltd (TMCV): its latest quarterly results")


async def test_held_facts_give_the_latest_quarter_then_the_pe_against_its_past():
    got = await H.held_facts(_gw_with_value(), Store(Conn(None)), "TMCV")
    assert got is not None
    text = got["text"]
    assert text.startswith("Tata Motors Ltd (TMCV): its latest quarterly results")
    assert text.index("its latest quarterly results") < text.index("times its yearly profit")
    assert "trades at 24.0 times its yearly profit" in text and "its own 3-year median (20.0 times, FY24 to FY26)" in text   # above or below, never a word on it
    assert {"to": "/stocks/TMCV", "label": "TMCV company report"} in got["pages"] and len(got["pages"]) <= 4
    assert "get_financials" in got["sources"] and "get_ratios" in got["sources"]


async def test_held_facts_with_only_one_card_still_stand_and_with_none_are_nothing():
    only_results = await H.held_facts(results_gw(), Store(Conn(None)), "TMCV")         # no ratios: the quarter alone
    assert only_results and "yearly profit" not in only_results["text"] and "its latest quarterly results" in only_results["text"]
    from test_ask import FakeGateway
    bare = FakeGateway({"/api/stocks/search-index": {"rows": [["TMCV", "Tata Motors Ltd"]]}})
    assert await H.held_facts(bare, Store(Conn(None)), "TMCV") is None


async def test_a_refused_facts_answer_gives_the_companys_held_facts_with_the_limit_last():
    inner = _stream(("meta", {"used": 0}), ("text", {"text": "FinLit does not hold a figure that answers this directly ..."}),
                    ("done", {"fallback": "have"}))
    settled = []

    async def settle(refused):
        settled.append(refused)
        return {"used": 0}

    async def held():
        return {"text": "Tata Motors Ltd (TMCV): its latest quarterly results\n- Net profit: ₹2,800 Cr", "sources": ["get_financials"],
                "pages": [{"to": "/stocks/TMCV", "label": "TMCV company report"}]}
    ev = await _read(ask_api._led_by(inner, "TMCV", "refused text", REFUSAL_DONE, settle, held))
    assert [e for e, _ in ev] == ["meta", "text", "done"]
    text = ev[1][1]["text"]
    assert text.startswith("Tata Motors Ltd (TMCV): its latest quarterly results")              # what FinLit has, first
    assert text.split("\n")[-1] == nearest.not_advice_line("TMCV") and "refused text" not in text  # the limit, last
    done = ev[2][1]
    assert done["engine"] == "card" and not done.get("refusal") and done["counted"] is False
    assert done["check"]["engine"] == "card" and done["check"]["rule"] == "should_i" and done["sources"] == ["get_financials"]
    assert settled == [False]


async def test_with_no_held_facts_the_fixed_refusal_stands():
    inner = _stream(("meta", {"used": 0}), ("text", {"text": "FinLit does not hold ..."}), ("done", {"fallback": "have"}))

    async def held():
        return None
    ev = await _read(ask_api._led_by(inner, "TMCV", "refused text", REFUSAL_DONE, None, held))
    assert ev[1][1]["text"] == "refused text" and ev[2][1]["engine"] == "refusal"


async def test_a_held_facts_read_that_fails_never_sinks_the_reply():
    inner = _stream(("meta", {"used": 0}), ("text", {"text": "FinLit does not hold ..."}), ("done", {"fallback": "have"}))

    async def held():
        raise RuntimeError("boom")
    ev = await _read(ask_api._led_by(inner, "TMCV", "refused text", REFUSAL_DONE, None, held))
    assert ev[1][1]["text"] == "refused text" and ev[2][1]["engine"] == "refusal"
