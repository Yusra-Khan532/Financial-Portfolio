"""Task #432 rework (29 Nov 2026, the founder's signed-in check): the RELIANCE Q2 FY27 summary ended mid-word ("... High logistics costs and SA"), on the
page and in the PDF, and references with two pages ("(p. 5, p. 10)", "(p. 10, p. 47)") were plain text. A point cut off by the answer's length is now
never stored or shown (trimmed, and the summary asked for once more, shorter); one already stored cut is trimmed on read, or written again once at
FinLit's cost when too little is left; and every reference form is read the same way by the citation check, the page and the PDF."""

import dataclasses
import types
from datetime import date

import pytest

from finlit.concall import api as A
from finlit.concall import service as S
from test_auth import app, signed_in  # noqa: E402,F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)

PAGES = {5: "PAT was a record Rs 29,550 crore, up 33.8% YoY", 10: "PAT 29,550 crore; EBITDA 62,409 crore",
         24: "Retail EBITDA 6,120 crore after a one-time charge", 47: "O2C EBITDA 25,203 crore from 15,008 crore"}

CUT = ("## What the quarter looked like\n"
       "- PAT was a record ₹29,550 crore, up 33.8% YoY, on a recurring basis (p. 5, p. 10).\n"
       "- Oil to Chemicals EBITDA rose 67.9% to ₹25,203 crore from ₹15,008 crore (p. 10, p. 47).\n"
       "- Retail EBITDA fell 10.2% to ₹6,120 crore after a one-time charge (p. 24).\n"
       "## What management said about the business\n"
       "- O2C delivered its strongest quarter, helped by tight fuel and feedstock markets and advantaged ethane sourcing. High logistics costs and SA")


def test_every_reference_form_is_read_with_its_pages():
    assert A._refs("x (p. 5, p. 10).") == [5, 10]
    assert A._refs("x (p. 10 and p. 47)") == [10, 47]
    assert A._refs("x (pp. 5, 7 and 9)") == [5, 7, 9]
    assert A._refs("x (p. 5)") == [5] and A._refs("x (pp. 5, 7)") == [5, 7] and A._refs("x (pp. 5-7)") == [5, 6, 7]
    assert A._refs("x (page five)") == [] and A._refs("x (p. 1") == []          # not a reference; an unfinished one neither


def test_a_two_page_reference_is_checked_against_its_pages_not_waved_through():
    good = "## Q\n- O2C EBITDA rose to 25,203 crore from 15,008 crore (p. 10, p. 47)."
    made_up = "## Q\n- O2C EBITDA rose to 99,999 crore (p. 10, p. 47)."
    not_given = "## Q\n- PAT was 29,550 crore (p. 5, p. 99)."
    assert "25,203" in A.clean_summary(good, PAGES)
    assert A.clean_summary(made_up, PAGES) == ""       # before the rework "(p. 10, p. 47)" was not read as a reference, so this figure went unchecked
    assert A.clean_summary(not_given, PAGES) == ""


def test_a_point_cut_off_mid_word_is_dropped_with_its_empty_heading():
    out = A.trim_cut(CUT)
    assert "High logistics costs and SA" not in out and "What management said" not in out
    assert out.count("\n- ") == 3 and out.startswith("## What the quarter looked like")
    whole = CUT.replace("costs and SA", "costs and SAP upgrades weighed (p. 24).")
    assert A.trim_cut(whole) == A.clean_summary(whole)                       # a finished last point is kept
    assert A.trim_cut("## A\n- Revenue grew 12% (p. 1)\n- Margin rose to 21%") == "## A\n- Revenue grew 12% (p. 1)\n- Margin rose to 21%"


class _Msg:
    def __init__(self, text, stop="end_turn"):
        self.content = [types.SimpleNamespace(text=text)]
        self.stop_reason = stop


def _fake(monkeypatch, answers):
    calls = []

    class Client:
        class messages:  # noqa: N801
            @staticmethod
            async def create(**kw):
                calls.append(kw)
                return answers[len(calls) - 1]
    monkeypatch.setattr("finlit.ask.api.client_for", lambda key: Client)
    st = types.SimpleNamespace(anthropic_api_key="k", ask_model="m")
    req = types.SimpleNamespace(app=types.SimpleNamespace(state=types.SimpleNamespace(settings=st)))
    row = {"kind": "presentation", "symbol": "RELIANCE", "filed": date(2026, 10, 30)}
    pages = [PAGES.get(i, "") for i in range(1, 48)]
    return req, row, pages, calls


async def test_an_answer_cut_by_its_length_is_asked_for_again_shorter_and_the_whole_one_is_kept(monkeypatch):
    whole = "## Quarter\n- PAT was 29,550 crore (p. 5, p. 10).\n## Segments\n- O2C EBITDA 25,203 crore (p. 47)."
    req, row, pages, calls = _fake(monkeypatch, [_Msg(CUT, "max_tokens"), _Msg(whole)])
    text = await A._write_summary(req, row, pages, "Reliance Industries Ltd")
    assert text == whole and len(calls) == 2
    assert A.SHORTER.strip() in calls[1]["system"] and A.SHORTER.strip() not in calls[0]["system"]
    assert calls[1]["max_tokens"] == A.SUMMARY_TOKENS == 2600                      # same allowance: a shorter summary, not a bigger bill


async def test_when_the_retry_is_cut_too_the_trimmed_first_answer_is_kept_and_nothing_cut_is_returned(monkeypatch):
    req, row, pages, calls = _fake(monkeypatch, [_Msg(CUT, "max_tokens"), _Msg(CUT, "max_tokens")])
    text = await A._write_summary(req, row, pages, "Reliance Industries Ltd")
    assert "costs and SA" not in text and "25,203" in text and len(calls) == 2


async def test_a_finished_answer_makes_one_call_only(monkeypatch):
    whole = "## Quarter\n- PAT was 29,550 crore (p. 5, p. 10)."
    req, row, pages, calls = _fake(monkeypatch, [_Msg(whole)])
    assert await A._write_summary(req, row, pages, "Reliance Industries Ltd") == whole and len(calls) == 1


async def _stored(app, monkeypatch, text, write, email):
    from test_concall_278 import LETTERS, _seed
    await _seed(app)

    async def pages_of(link):
        return [p.replace("{up}", "November 30, 2026") for p in LETTERS.get(link, ["No call."])]

    await S.run(app.state.store, pages_of=pages_of)
    link = "https://nsearchives.nseindia.com/corporate/RELIANCE_tr.pdf"
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO concall_summaries (link, symbol, source_kind, text, pages, model) VALUES ($1,'RELIANCE','transcript',$2,3,'m') "
                           "ON CONFLICT (link) DO UPDATE SET text = EXCLUDED.text", link, text)
    await app.state.store.redis.delete(A._ukey("failed", link), A._ukey("lock", link))
    A._local.clear()
    monkeypatch.setattr(A, "_write_summary", write)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key=app.state.settings.anthropic_api_key or "test-key")
    return link, await signed_in(app, email, plan="gold")


@pytest.mark.integration
async def test_a_stored_summary_cut_off_with_enough_left_is_trimmed_for_good_without_an_ai_call(app, monkeypatch):
    calls = []

    async def write(request, row, pages, name):
        calls.append(1)
        return "## X\n- never called (p. 1)."
    cut = CUT.replace("## What management said about the business\n", "## Segments\n- Jio added subscribers (p. 24).\n## What management said\n")
    link, m = await _stored(app, monkeypatch, cut, write, "cc432r1@example.com")
    out = (await m.post("/api/concalls/summary", json={"link": link})).json()
    assert "costs and SA" not in out["text"] and "## Segments" in out["text"] and "What management said" not in out["text"]
    assert out["used"] == 0 and calls == []
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT text FROM concall_summaries WHERE link = $1", link) == out["text"]   # stored trimmed, for everyone


@pytest.mark.integration
async def test_a_stored_summary_left_with_one_heading_is_written_again_once_at_finlits_cost(app, monkeypatch):
    calls = []
    full = "## Quarter\n- PAT was a record 29,550 crore (p. 5, p. 10).\n## What management said\n- O2C had its strongest quarter (p. 47)."

    async def write(request, row, pages, name):
        calls.append(1)
        return full
    link, m = await _stored(app, monkeypatch, CUT, write, "cc432r2@example.com")
    out = (await m.post("/api/concalls/summary", json={"link": link})).json()
    assert out["text"] == full and out["rewritten"] is True and out["used"] == 0 and calls == [1]   # nobody's summary used
    again = (await m.post("/api/concalls/summary", json={"link": link})).json()
    assert again["text"] == full and calls == [1]                                                 # once, then kept


@pytest.mark.integration
async def test_when_that_rewrite_fails_the_trimmed_summary_is_shown_never_the_cut_one(app, monkeypatch):
    calls = []

    async def failing(request, row, pages, name):
        calls.append(1)
        raise RuntimeError("the model is down")
    link, m = await _stored(app, monkeypatch, CUT, failing, "cc432r3@example.com")
    for _ in range(3):
        out = (await m.post("/api/concalls/summary", json={"link": link})).json()
        assert "costs and SA" not in out["text"] and "25,203" in out["text"]
    assert calls == [1]                                                                           # the 24 h back-off still holds


async def test_summaries_are_written_by_the_consoles_claude_model_at_effort_medium(monkeypatch):
    """5 Dec 2026: the call summaries follow Console > FinLit AI > Engine's Claude model; effort medium (Haiku's own default) keeps Sonnet's or
    Opus's thinking from taking the summary's room. A switch that cannot be read: the server's model."""
    whole = "## Quarter\n- PAT was 29,550 crore (p. 5, p. 10)."
    req, row, pages, calls = _fake(monkeypatch, [_Msg(whole), _Msg(whole)])
    await A._write_summary(req, row, pages, "Reliance Industries Ltd")             # no store on the request: the switch cannot be read
    assert calls[0]["model"] == "m" and calls[0]["output_config"] == {"effort": "medium"}

    async def setting(pool):
        return {"claudeSelected": "claude-opus-5-5"}
    monkeypatch.setattr("finlit.ask.engine.setting", setting)
    req.app.state.store = types.SimpleNamespace(pool=None)
    await A._write_summary(req, row, pages, "Reliance Industries Ltd")
    assert calls[1]["model"] == "claude-opus-5-5"
