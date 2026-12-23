"""COM-31 (h2h run 6, the coordinator 23 Dec 2026): "Have FIIs or mutual funds been buying or selling this stock?" asked with no company named and
from no company's page. FinLit's own path answered with Learn lines about flows in general, a guess; it now asks which company in one short line,
without a model and without counting a question. A question that names its company, or is asked from a company's page, or is a follow-up in a chat,
is answered as before."""
import pytest

from finlit.ask import clarify
from finlit.ask.irischeck import rows
from test_ask import ask, events_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
COM_31 = {r["id"]: r["question"] for r in rows()}["COM-31"]


def test_a_question_pointing_at_a_company_it_never_names_is_unanchored():
    assert clarify.unanchored(COM_31, [], None) == "this stock"
    assert clarify.unanchored("What does this company make?", [], None) == "this company"
    assert clarify.unanchored("How has this fund done?", [], None) == "this fund"
    assert clarify.unanchored(COM_31, ["INFY"], None) is None                 # a company named
    assert clarify.unanchored(COM_31, [], "INFY") is None                     # asked from a company's page
    assert clarify.unanchored("Have FIIs been buying Indian stocks this year?", [], None) is None     # no company pointed at
    assert clarify.unanchored("Is the stock market open today?", [], None) is None


def test_the_question_back_is_short_names_what_is_missing_and_where_to_ask():
    c = clarify.which_one("this stock")
    assert c["text"].startswith("Which company do you mean? The question says \"this stock\" but names none")
    assert "ask it from the company's page on FinLit" in c["text"] and c["pages"] == [{"to": "/screener", "label": "Find it on FinLit"}]
    f = clarify.which_one("this fund")
    assert f["text"].startswith("Which fund do you mean?") and f["pages"][0]["to"] == "/funds"
    assert clarify.which_one("these stocks")["text"].startswith("Which companies do you mean?")


def _done(ev):
    return ev[-1][1] if ev and ev[-1][0] == "done" else {}


def _text(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pg
async def test_with_no_key_com_31_asks_which_company_and_counts_nothing(app):     # noqa: F811
    m = await signed_in(app, "c31@example.com", plan="gold")
    r, ev = await ask(m, COM_31)
    done = _done(ev)
    assert r.status_code == 200 and done["fallback"] == "clarify" and done["engine"] == "clarify" and done["counted"] is False
    assert "Which company do you mean?" in _text(ev) and "Here is what FinLit's own data shows" not in _text(ev)
    assert (await m.get("/api/ask/quota")).json()["used"] == 0


@pg
async def test_on_a_company_page_or_in_a_chat_it_is_answered_as_before(app):     # noqa: F811
    m = await signed_in(app, "c31b@example.com", plan="gold")
    _, ev = await ask(m, COM_31, symbol="RELIANCE")
    assert _done(ev).get("fallback") in ("data", "have") and "Which company do you mean?" not in _text(ev)
    _, ev = await ask(m, COM_31, history=[{"role": "user", "content": "How is Reliance doing?"}, {"role": "assistant", "content": "Reliance ..."}])
    assert _done(ev).get("fallback") != "clarify"


@pg
async def test_the_answer_check_grades_the_three_unanchored_prompts_as_clarify_passes(app):     # noqa: F811
    # check.run reads info = done["check"]; data_answer carried none, so info["engine"] was None on the own path and the head-to-head's clarify
    # rule (irischeck.verdict, engine == "clarify") never saw a question back: MFD-10, NEW-17 and COM-31 graded fail (dry run 2, 23 Dec 2026)
    from finlit.ask import bankcheck, irischeck
    from test_ask_answer_v2 import admin_with_mfa
    a = await admin_with_mfa(app, "c31-check@example.com")
    rows = {r["id"]: r for r in irischeck.rows()}
    for qid in ("MFD-10", "NEW-17", "COM-31"):
        row = rows[qid]
        _, ev = await ask(a, row["question"], check=True)
        done = _done(ev)
        info = done.get("check") or {}
        assert info.get("engine") == "clarify" and info.get("stop") == "clarify" and done["fallback"] == "clarify", qid
        text = _text(ev)
        fixed = bankcheck.fixed(text, None, row, info.get("engine"))
        assert irischeck.verdict(fixed["score"], fixed, True, text, row["question"], engine=info.get("engine"), named=row.get("entities")) == "pass", qid


@pg
async def test_the_own_paths_engine_now_reaches_the_check_and_changes_no_score(app):     # noqa: F811
    from finlit.ask import bankcheck, irischeck
    from test_ask_answer_v2 import admin_with_mfa
    a = await admin_with_mfa(app, "c31-check2@example.com")
    row = {r["id"]: r for r in irischeck.rows()}["MAC-03"]
    _, ev = await ask(a, row["question"], check=True)
    info = _done(ev).get("check") or {}
    assert info.get("engine") in ("finlit-data", "finlit-own") and info.get("stop") == "fallback"
    text = _text(ev)
    # the engine changes nothing for a no-key answer: fixed() reads it only for "guard", verdict() only for "clarify"
    for eng in ("finlit-data", "finlit-own"):
        assert bankcheck.fixed(text, None, row, eng) == bankcheck.fixed(text, None, row, None)
        f = bankcheck.fixed(text, None, row, None)
        assert irischeck.verdict(f["score"], f, True, text, row["question"], engine=eng) == irischeck.verdict(f["score"], f, True, text, row["question"])
