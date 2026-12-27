"""OWN-AI (the owner's member run M9/M10, 25 Dec 2026; the coordinator and B7, 24 Dec 2026): a follow-up in a chat takes the subject of the
member's last question when it has none of its own (finlit/ask/carryover.py), behind ASK_EXPLAIN, at both no-model calls of the ask route.
The four chats word for word (B3's M9 set, ask/iris_h2h.json), and as many questions that must not borrow: a new subject named, a pronoun
with no history, a question that stands alone, the member's saved lists. Two companies and "its": asked back once."""
from __future__ import annotations

import json

import pytest

from finlit.ask import api as ask_api, carryover as K, companies as C, explain

ROWS = [["DIXON", "Dixon Technologies (India) Ltd"], ["AMBER", "Amber Enterprises India Ltd"], ["HDFCBANK", "HDFC Bank Ltd"],
        ["INFY", "Infosys Ltd"], ["ITC", "ITC Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)

C1 = ["Tell me about Dixon Technologies.", "Why has its profit margin been so low?", "How does that compare with Amber Enterprises?"]
C2 = ["What is happening with crude oil prices, and which Indian sectors does it affect?", "Which listed companies are most exposed?",
      "Explain that to me like I am a beginner."]
C3 = ["I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?", "What would make it more diversified, in general terms?",
      "Which sectors am I missing?"]


def carry(q, before):
    return K.carry(q, list(reversed(before)), NAMES, SYMBOLS)       # the member's earlier questions, newest first (user_turns' order)


@pytest.mark.parametrize("chat, turn, said", [
    (C1, 1, "Dixon Technologies"), (C1, 2, "Dixon Technologies"),
    (C2, 1, "crude oil"), (C2, 2, "crude oil"),
    (C3, 1, "HDFC Bank, Infosys and ITC"), (C3, 2, "HDFC Bank, Infosys and ITC")])
def test_the_run_s_follow_ups_carry_the_chat_s_subject(chat, turn, said):
    q, back = carry(chat[turn], chat[:turn])
    assert back is None and q == f"{chat[turn]} (about {said})"


@pytest.mark.parametrize("q, before", [
    ("What is the repo rate?", C1[:1]),                                    # a new subject after an unrelated turn
    ("How is cement demand doing?", C1[:1]),                               # a new industry
    ("What is TCS's margin and why is it low?", C1[:1]),                   # its own company, with "it"
    ("What is a P/E ratio?", C1[:1]),                                      # a question that stands alone
    ("Why has its profit margin been so low?", []),                        # a pronoun with no history
    ("Which sectors am I missing?", ["Summarise my portfolio"]),           # the member's saved lists lend nothing
    ("How has Dixon's margin moved?", C2[:1])])                            # its own company after a topic
def test_these_borrow_nothing(q, before):
    assert carry(q, before) == (q, None)


def test_two_companies_and_its_is_asked_back_once_never_guessed():
    q, back = carry("Why is its margin higher?", ["Compare Dixon Technologies with Amber Enterprises"])
    assert q == "Why is its margin higher?" and back.startswith("Which company do you mean: Dixon Technologies or Amber Enterprises?")
    q, back = carry("Why is Amber's margin higher?", ["Compare Dixon Technologies with Amber Enterprises"])     # named: no question back
    assert back is None and q == "Why is Amber's margin higher?"


def test_only_the_member_s_own_turns_are_read_newest_first_and_capped():
    hist = [{"role": "user", "content": "Tell me about Dixon Technologies."}, {"role": "assistant", "content": "Amber Enterprises " * 50},
            {"role": "user", "content": "x" * 900}]
    turns = K.user_turns(hist)
    assert turns == ["x" * K.CAP, "Tell me about Dixon Technologies."]
    assert K.user_turns([{"role": "assistant", "content": "TCS"}]) == []


async def test_switch_off_nothing_is_read_or_borrowed(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)

    class GW:
        async def json(self, *a, **k):
            raise AssertionError("no read with the switch off")
    assert await K.carry_in(GW(), C1[1], [{"role": "user", "content": C1[0]}]) == (C1[1], None)


async def test_switch_on_with_no_company_list_in_time_nothing_is_borrowed(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")

    class GW:
        async def json(self, *a, **k):
            raise RuntimeError("the data service does not answer")
    C._cache.update(at=0.0, names=[], symbols=set())
    assert await K.carry_in(GW(), C1[1], [{"role": "user", "content": C1[0]}]) == (C1[1], None)


# ------------------------------------------------------------------------------------------------ the ask route (no key: the no-model answer)
from test_ask import ask  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


def _spy(monkeypatch):
    from finlit.ask import ladder
    seen = []

    async def no_model(gw, question, **kw):
        seen.append(question)
        return {"rung": "have", "text": "FinLit does not hold a figure that answers this directly.", "calls": [], "tools": [], "pages": []}
    monkeypatch.setattr(ladder, "no_model", no_model)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    return seen


async def _index():
    return NAMES, SYMBOLS


@pytest.mark.integration
async def test_the_no_key_answer_reads_the_follow_up_with_its_subject_switch_on_and_as_asked_switch_off(app, monkeypatch):  # noqa: F811
    seen = _spy(monkeypatch)
    m = await signed_in(app, "carry1@example.com", plan="gold")
    hist = [{"role": "user", "content": C1[0]}, {"role": "assistant", "content": "Dixon makes electronics for other brands."}]
    monkeypatch.setenv(explain.ENV, "on")
    r, ev = await ask(m, C1[1], history=hist)
    assert r.status_code == 200 and seen[-1] == f"{C1[1]} (about Dixon Technologies)"
    monkeypatch.delenv(explain.ENV)
    r, ev = await ask(m, C1[1], history=hist)
    assert r.status_code == 200 and seen[-1] == C1[1]                    # the switch off: the question exactly as asked
    await m.aclose()


@pytest.mark.integration
async def test_the_no_key_answer_asks_back_when_two_companies_could_be_meant(app, monkeypatch):  # noqa: F811
    seen = _spy(monkeypatch)
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry2@example.com", plan="gold")
    r, ev = await ask(m, "Why is its margin higher?", history=[{"role": "user", "content": "Compare Dixon Technologies with Amber Enterprises"},
                                                                 {"role": "assistant", "content": "Both make goods for other brands."}])
    text = "".join(d.get("text", "") for e, d in ev if e == "text")
    done = [d for e, d in ev if e == "done"][0]
    assert "Which company do you mean: Dixon Technologies or Amber Enterprises?" in text and done["engine"] == "clarify" and done["counted"] is False
    assert seen == []                                                    # never guessed
    await m.aclose()


def test_both_no_model_calls_of_the_ask_route_read_the_follow_up_first():
    """B7's point 1: the engine-failure fallback and the no-key answer both go through carry_in before the ladder."""
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "finlit" / "ask" / "api.py").read_text()
    calls = [i for i in range(len(src)) if src.startswith("await ladder.no_model(", i)]
    assert len(calls) == 2
    for at in calls:
        assert "await carried(request, gw, question, body)" in src[max(0, at - 1600):at]


# ------------------------------------------------------------------------------------------------ answer cards for a chat's later questions
# The coordinator's decision (24 Dec 2026): every question after the first in a chat skipped the answer cards (`not body.history`), so with no
# model a member's second question onward fell to the ladder. Behind ASK_EXPLAIN a follow-up is looked up like a first question, with its
# subject carried; a question back goes first; a card that repeats the previous answer, or the company explainer opened only by a borrowed
# subject, is not served. Switch off: no card with history, as before.

def test_card_fits_keeps_a_new_card_and_drops_a_repeat_or_a_borrowed_explainer():
    hist = [{"role": "user", "content": C1[0]}, {"role": "assistant", "content": "Dixon Technologies makes electronics for other brands. More text."}]
    fig = {"kind": "figures", "text": "Dixon Technologies: operating margin 3.8% in Jul-Sep 2026."}
    assert K.card_fits(fig, C1[1], f"{C1[1]} (about Dixon Technologies)", hist) is fig
    same = {"kind": "company", "text": "Dixon Technologies makes electronics for other brands. More text."}
    assert K.card_fits(same, "Go deeper", "Go deeper", hist) is None                       # the same answer again: the ladder answers
    explainer = {"kind": "company", "text": "Dixon Technologies: what it does, its figures, what to watch."}
    assert K.card_fits(explainer, C1[1], f"{C1[1]} (about Dixon Technologies)", hist) is None
    assert K.card_fits(explainer, "Tell me more about it.", "Tell me more about it. (about Dixon Technologies)", hist) is None   # as #2681
    assert K.card_fits(explainer, "Tell me about TCS.", "Tell me about TCS.", hist) is explainer   # named by the question itself
    assert K.card_fits(None, C1[1], C1[1], hist) is None


def test_a_history_of_twelve_turns_is_resolved_well_inside_the_lookup_s_time():
    import time
    hist = []
    for i in range(6):
        hist += [{"role": "user", "content": f"Tell me about Dixon Technologies, part {i}. " + "words " * 40},
                 {"role": "assistant", "content": "An answer. " * 200}]
    t = time.perf_counter()
    for _ in range(20):
        K.carry(C1[1], K.user_turns(hist), NAMES, SYMBOLS)
    assert (time.perf_counter() - t) / 20 < 0.05


def _cards(monkeypatch):
    from finlit.ask import cards
    seen = []

    async def card_for(store, gw, question, levels, page_symbol=None, **k):
        seen.append(question)
        if "Amber" in question and "Dixon" in question:
            return {"kind": "compare", "text": "Dixon Technologies against Amber Enterprises: operating margin 3.8% and 6.1% in Jul-Sep 2026.",
                    "pages": [], "sources": ["get_ratios"], "shared": False}
        if question.startswith("What is TCS's P/E"):
            return {"kind": "figures", "text": "TCS: P/E 29.4x on 18 Dec 2026.", "pages": [], "sources": ["get_ratios"], "shared": False}
        if question.startswith("Repeat"):
            return {"kind": "figures", "text": "The same answer as before.", "pages": [], "sources": [], "shared": False}
        return None
    monkeypatch.setattr(cards, "card_for", card_for)
    monkeypatch.setenv("ASK_CARDS", "on")                               # off by default in the test suite (conftest)
    return seen


def _hist(*pairs):
    out = []
    for q, a in pairs:
        out += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
    return out


def _done(ev):
    return [d for e, d in ev if e == "done"][0]


@pytest.mark.integration
async def test_a_stand_alone_second_question_gets_the_same_card_as_a_first_one(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry3@example.com", plan="gold")
    r, ev = await ask(m, "What is TCS's P/E?")
    first = "".join(d.get("text", "") for e, d in ev if e == "text")
    r, ev = await ask(m, "What is TCS's P/E?", history=_hist((C1[0], "Dixon makes electronics for other brands.")))
    assert _done(ev).get("engine") == "card" and "".join(d.get("text", "") for e, d in ev if e == "text") == first
    assert seen == ["What is TCS's P/E?", "What is TCS's P/E?"]          # its own subject: nothing borrowed
    await m.aclose()


@pytest.mark.integration
async def test_c1_3_reaches_the_compare_card_with_dixon_carried(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry4@example.com", plan="gold")
    r, ev = await ask(m, C1[2], history=_hist((C1[0], "Dixon makes electronics."), (C1[1], "Its margin is thin.")))
    assert _done(ev).get("card") == "compare" and seen[-1] == f"{C1[2]} (about Dixon Technologies)"
    await m.aclose()


@pytest.mark.integration
async def test_a_portfolio_chat_lends_nothing_to_the_card(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry5@example.com", plan="gold")
    r, ev = await ask(m, "Which sectors am I missing?", history=_hist(("Summarise my portfolio", "Your portfolio holds three companies.")))
    assert seen == ["Which sectors am I missing?"]
    await m.aclose()


@pytest.mark.integration
async def test_a_card_that_repeats_the_previous_answer_is_not_served(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry6@example.com", plan="gold")
    r, ev = await ask(m, "Repeat TCS's figures", history=_hist(("Repeat TCS's figures", "The same answer as before.")))
    assert seen == ["Repeat TCS's figures"] and _done(ev).get("engine") != "card"
    await m.aclose()


@pytest.mark.integration
async def test_switch_off_a_chat_s_later_question_gets_no_card_as_before(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.delenv(explain.ENV, raising=False)
    m = await signed_in(app, "carry7@example.com", plan="gold")
    r, ev = await ask(m, "What is TCS's P/E?", history=_hist((C1[0], "Dixon makes electronics.")))
    assert seen == [] and _done(ev).get("engine") != "card"
    await m.aclose()


@pytest.mark.integration
async def test_a_question_back_goes_out_before_any_card(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry8@example.com", plan="gold")
    r, ev = await ask(m, "Why is its margin higher?", history=_hist(("Compare Dixon Technologies with Amber Enterprises", "Both make goods.")))
    assert seen == [] and _done(ev)["engine"] == "clarify"
    await m.aclose()


@pytest.mark.integration
async def test_a_question_back_is_served_alike_on_the_engine_failure_path_and_without_a_key(app, monkeypatch):  # noqa: F811
    """B7's review: on the engine-failure path an ask-back was counted as a failed fallback (engine "finlit-data", stop "fallback",
    served "fallback"); now it is served as in data_answer: engine "clarify", stop "clarify", served "clarify", never in ask:failed."""
    from test_ask import FakeClient, enable
    from finlit.ask import api as A
    kinds = []
    real = A.served

    async def served(store, path, checking=False, **counts):
        kinds.append(path)
        return await real(store, path, checking, **counts)
    monkeypatch.setattr(A, "served", served)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    hist = _hist(("Compare Dixon Technologies with Amber Enterprises", "Both make goods."))
    q = "Why is its margin higher?"
    m = await signed_in(app, "carry9@example.com", plan="gold")
    _, no_key = await ask(m, q, history=hist)                        # no client: the no-key data answer
    no_key_kinds = list(kinds)
    enable(app, FakeClient([{"text": [""]}]))                        # the engine answers nothing: the failure path
    kinds.clear()
    _, failed = await ask(m, q + " ", history=hist)
    a, b = _done(no_key), _done(failed)
    assert a["engine"] == b["engine"] == "clarify" and b["fallback"] == "clarify" and b["counted"] is False
    assert no_key_kinds == kinds == ["clarify"]                      # served as a question back on both paths, never "fallback"
    await m.aclose()


@pytest.mark.integration
async def test_detailed_a_second_question_with_no_key_gets_the_card(app, monkeypatch):  # noqa: F811
    """With B3's depth gate (#2679): under Detailed with no writer (no key), a chat's second question is served its card."""
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    m = await signed_in(app, "carry10@example.com", plan="gold")
    r, ev = await ask(m, "What is TCS's P/E?", depth="deep", history=_hist((C1[0], "Dixon makes electronics.")))
    assert _done(ev).get("engine") == "card" and seen == ["What is TCS's P/E?"]
    await m.aclose()


@pytest.mark.integration
async def test_switch_off_detailed_with_history_gets_no_card_as_on_main(app, monkeypatch):  # noqa: F811
    seen = _cards(monkeypatch)
    monkeypatch.delenv(explain.ENV, raising=False)
    m = await signed_in(app, "carry11@example.com", plan="gold")
    r, ev = await ask(m, "What is TCS's P/E?", depth="deep", history=_hist((C1[0], "Dixon makes electronics.")))
    assert seen == [] and _done(ev).get("engine") != "card"
    await m.aclose()


@pytest.mark.integration
async def test_detailed_a_second_question_with_the_writer_able_gets_the_written_answer(app, monkeypatch):  # noqa: F811
    """The other half of B3's depth gate with history: under Detailed, when the written answer can run, no card is looked up."""
    from test_ask import FakeClient, enable
    seen = _cards(monkeypatch)
    monkeypatch.setattr(C, "load", lambda gw: _index())
    monkeypatch.setenv(explain.ENV, "on")
    # WRITER #2724 (the coordinator, 27 Dec 2026): the writer check passes no figure the evidence does not hold, so the scripted writer first
    # reads the ratios that hold its P/E (29.4x, and 31.0x a year earlier), as a real answer would; every assertion below is as it was
    real = ask_api.tools.run

    async def run(gw, name, args):
        if name != "get_ratios":
            return await real(gw, name, args)
        data = {"symbol": "TCS", "name": "Tata Consultancy Services", "pe": [{"date": "2026-12-18", "value": 29.4}, {"date": "2025-12-18", "value": 31.0}],
                "text": "TCS: P/E 29.4x on 18 Dec 2026; P/E 31.0x on 18 Dec 2025."}
        return {"text": json.dumps({"tool": name, "data": data}), "error": False}
    monkeypatch.setattr(ask_api.tools, "run", run)
    enable(app, FakeClient([{"tools": [("get_ratios", {"symbol": "TCS"})]},
                            {"text": ["TCS's P/E was 29.4x on 18 Dec 2026, against 31.0x a year earlier [ratios]."]}]))
    m = await signed_in(app, "carry12@example.com", plan="gold")
    r, ev = await ask(m, "What is TCS's P/E?", depth="deep", history=_hist(("What is ROE?", "ROE is profit over shareholders' equity.")))
    assert seen == [] and _done(ev).get("engine") not in ("card", "finlit-data", "clarify")
    assert "29.4x" in "".join(d.get("text", "") for e, d in ev if e in ("text", "replace"))
    await m.aclose()
