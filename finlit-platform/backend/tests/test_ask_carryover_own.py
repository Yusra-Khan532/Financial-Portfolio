"""OWN-AI (the owner's member run M9/M10, 25 Dec 2026; the coordinator and B7, 24 Dec 2026): a follow-up in a chat takes the subject of the
member's last question when it has none of its own (finlit/ask/carryover.py), behind ASK_EXPLAIN, at both no-model calls of the ask route.
The four chats word for word (B3's M9 set, ask/iris_h2h.json), and as many questions that must not borrow: a new subject named, a pronoun
with no history, a question that stands alone, the member's saved lists. Two companies and "its": asked back once."""
from __future__ import annotations

import pytest

from finlit.ask import carryover as K, companies as C, explain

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
        assert "carryover.carry_in(gw, question, body.history)" in src[max(0, at - 1600):at]
