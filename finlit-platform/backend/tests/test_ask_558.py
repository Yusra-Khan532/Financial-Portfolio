"""Task #558 (the 6 Dec FinLit vs Multibagg head-to-head, prompts S4 and S2): "Multi-company or multi-quarter questions hit the 40-second deadline.
The ITC question returned 'This answer took too long'."

What should happen: "detect heavy questions (multi-period, multi-company, "bridge", "reconcile", "compare", "stress") and give them a longer
deadline and more tool rounds. On timeout, return what was found, labelled incomplete, never an empty "took too long"." (ask/service.py: heavy,
budget_for, Budget; the last request after the time runs out; the same in ask/openai_engine.py; ask/api.py picks the budget.)"""
import asyncio

from finlit.ask import openai_engine, service
from test_ask import RATIOS, FakeClient, FakeGateway, FakeStream
from test_ask_engine import OAClient, OAStream

S4 = ("Compute ITC's EPS growth from FY24 to FY26 on a like-for-like basis excluding the hotels business, and show how the hotels demerger "
      "changes the figures.")
S2 = "Build a margin bridge for HDFC Bank: how did its net interest margin move from Q1 FY27 to Q2 FY27, and what drove it?"


def test_heavy_questions_are_known_by_their_periods_companies_and_words():
    for q in (S4, S2, "Compare TCS and Infosys on margins", "Reconcile Reliance's reported and adjusted profit", "Stress test my portfolio for a 20% fall",
              "How has Bajaj Finance's ROE moved over the last 4 quarters?", "TCS revenue in FY24 and FY26", "Infosys vs Wipro"):
        assert service.heavy(q), q
    for q in ("What is TCS's ROE?", "What is P/E?", "Show Reliance's FY26 results", "Is HDFC Bank's NIM above 3%?"):
        assert not service.heavy(q), q
    assert service.heavy("How are they doing?", companies=2) and not service.heavy("How is it doing?", companies=1)
    assert service.budget_for(S4) == service.HEAVY and service.budget_for("What is P/E?") == service.normal()


def test_a_heavy_question_has_more_time_and_rounds_and_all_of_it_fits_the_panels_120_seconds():
    assert (service.normal().deadline, service.normal().tools_until, service.normal().rounds) == (40.0, 30.0, 4)        # the rest are as before
    assert service.HEAVY.deadline > service.normal().deadline and service.HEAVY.rounds > service.normal().rounds
    assert service.HEAVY.tools_until > service.normal().tools_until and service.HEAVY.heavy
    from finlit.ask import api
    assert api.PREREAD_SECONDS + service.HEAVY.deadline + service.WRITE_RESERVE <= 115          # the panel stops waiting at 120 s (askAi.ASK_TIMEOUT_MS)


async def collect(client, budget, question="What is TCS's ROE?", gw=None):
    events = []

    async def emit(e, d):
        events.append((e, d))
    res = await service.answer(client, "claude-haiku-5-5", gw or FakeGateway({"/api/stocks/TCS/ratios": RATIOS}),
                               service.build_messages([], question, None, "gold"), emit, budget=budget)
    return res, events


async def test_a_heavy_question_may_read_for_seven_rounds_where_others_stop_at_four():
    def turns():
        return [{"tools": [("get_ratios", {"symbol": "TCS"})]} for _ in range(6)] + [{"text": ["Done."]}]
    normal = FakeClient(turns())
    await collect(normal, service.normal())
    assert normal.calls[4].get("tool_choice") == {"type": "none"}                        # after 4 rounds the answer is written
    heavy = FakeClient(turns())
    res, _ = await collect(heavy, service.HEAVY)
    assert all(c.get("tool_choice") is None for c in heavy.calls[:7]) and res["text"] == "Done." and len(heavy.calls) == 7


class SlowStream(FakeStream):
    def __aiter__(self):
        inner = super().__aiter__()

        async def gen():
            await asyncio.sleep(self.turn.get("sleep", 0))
            async for ev in inner:
                yield ev
        return gen()


class SlowClient(FakeClient):
    def stream(self, **params):
        self.calls.append({**params, "messages": list(params["messages"])})
        return SlowStream(self.turns.pop(0))


QUICK = service.Budget(deadline=3.0, tools_until=1.0, rounds=4)    # the loop keeps 2 s back, so 1 s is left for a request


async def test_when_time_runs_out_the_answer_is_written_from_what_was_read_and_labelled_incomplete(monkeypatch):
    monkeypatch.setattr(service, "WRITE_RESERVE", 1.0)
    client = SlowClient([{"tools": [("get_ratios", {"symbol": "TCS"})]}, {"sleep": 6, "text": ["never seen"]}, {"text": ["TCS's ROE was 41.2% in FY2026."]}])
    res, events = await collect(client, QUICK)
    last = client.calls[2]
    assert last["tool_choice"] == {"type": "none"} and service.WRITE_NOW in str(last["messages"][-1]["content"])
    assert res["text"] == f"TCS's ROE was 41.2% in FY2026.\n\n{service.INCOMPLETE}" and res["stop"] == "deadline"
    assert ("status", {"text": "Writing the answer from what was read"}) in events and ("text", {"text": "\n\n" + service.INCOMPLETE}) in events


async def test_if_even_that_writes_nothing_the_answer_says_what_was_read_never_an_empty_took_too_long(monkeypatch):
    monkeypatch.setattr(service, "WRITE_RESERVE", 0.3)
    client = SlowClient([{"tools": [("get_ratios", {"symbol": "TCS"})]}, {"sleep": 6, "text": ["x"]}, {"sleep": 6, "text": ["y"]}])
    res, events = await collect(client, QUICK)
    assert res["text"].startswith("FinLit AI ran out of time before it could write this answer. It had read: Reading the ratios (TCS).")
    assert "Ask about one part at a time" in res["text"] and service.CUT_SHORT not in res["text"] and ("text", {"text": res["text"]}) in events


async def test_an_answer_written_in_time_is_unchanged():
    client = SlowClient([{"text": ["TCS's ROE was 41.2% in FY2026."]}])
    res, events = await collect(client, service.HEAVY)
    assert res["text"] == "TCS's ROE was 41.2% in FY2026." and res["stop"] == "end_turn" and len(client.calls) == 1
    assert ("status", {"text": "Writing the answer from what was read"}) not in events


class SlowOAStream(OAStream):
    def __aiter__(self):
        inner = super().__aiter__()

        async def gen():
            await asyncio.sleep(self.turn.get("sleep", 0))
            async for ev in inner:
                yield ev
        return gen()


class SlowOA(OAClient):
    def stream(self, **params):
        self.calls.append({**params, "input": list(params["input"])})
        return SlowOAStream(self.turns.pop(0))


async def test_chatgpt_has_the_same_budget_and_the_same_last_request(monkeypatch):
    monkeypatch.setattr(service, "WRITE_RESERVE", 1.0)
    oa = SlowOA([{"calls": [("get_ratios", {"symbol": "TCS"})]}, {"sleep": 6, "text": ["never"]}, {"text": ["TCS's ROE was 41.2%."]}])
    events = []

    async def emit(e, d):
        events.append((e, d))
    res = await openai_engine.answer(oa, "gpt-6-luna", FakeGateway({"/api/stocks/TCS/ratios": RATIOS}), service.build_messages([], "TCS ROE?", None, "gold"),
                                     emit, budget=QUICK)
    assert oa.calls[2]["tool_choice"] == "none" and oa.calls[2]["input"][-1] == {"role": "user", "content": service.WRITE_NOW}
    assert res["text"] == f"TCS's ROE was 41.2%.\n\n{service.INCOMPLETE}"


# ------------------------------------------------------------------------------------------------------------------ with task #557's rewrite check
from finlit.ask import api as ask_api  # noqa: E402
from test_ask import ask, enable, pg  # noqa: E402,F401
from test_ask_557 import Q5, WRONG, fake_financials  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401


@pg
async def test_with_no_time_left_for_a_rewrite_the_checked_figure_goes_under_the_answer(app, monkeypatch):
    monkeypatch.setattr(ask_api, "REWRITE_BY", 0.0)                    # as after a long heavy answer: a rewrite could not finish inside 120 s
    fake_financials(monkeypatch, [])
    client = FakeClient([{"tools": [("get_financials", {"symbol": "RELIANCE", "period": "annual"})]}, {"text": [WRONG]}])
    enable(app, client)
    m = await signed_in(app, "h558a@example.com", plan="gold")
    _, ev = await ask(m, Q5)
    shown = [d["text"] for e, d in ev if e == "replace"][-1]
    assert len(client.calls) == 2 and shown.startswith(WRONG.splitlines()[0]) and "26.9%" not in shown and "10.4% a year" in shown and ev[-1][0] == "done"
