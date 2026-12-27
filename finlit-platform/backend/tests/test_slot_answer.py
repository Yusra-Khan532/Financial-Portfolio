"""The outside writer chooses from the answer document and FinLit prints the choice (api.slot_answer; the coordinator's slot design, frame B,
27 Dec 2026). Off unless ASK_CITE is on, only with the outside writer allowed; any failure leaves the answer FinLit composed."""
import asyncio
import types

import pytest

from finlit import ai_modes
from finlit.ask import api, answerslots

from test_answer_slots import _titan, _verdict


class _Store:
    pool = None
    redis = None


def _request():
    st = types.SimpleNamespace(ask_effort="low")
    return types.SimpleNamespace(app=types.SimpleNamespace(state=types.SimpleNamespace(settings=st, store=_Store())))


@pytest.fixture
def writer(monkeypatch):
    calls = []
    said = {"text": "{f:np.short}\n{b:bridge}\n{b:table}"}

    async def answer(eng, st, cfg, gw, messages, emit, prefetched, effort, client, **kw):
        calls.append(messages[0]["content"])
        if isinstance(said["text"], Exception):
            raise said["text"]
        await emit("text", {"text": said["text"]})
        return {"text": said["text"]}

    async def setting(pool):
        return {}

    async def load(pool, force=False):
        return {}

    async def served(store, path, checking=False, **counts):
        calls.append(("served", path))
    monkeypatch.setattr(api.engines, "answer", answer)
    monkeypatch.setattr(api.engines, "setting", setting)
    monkeypatch.setattr(api.engines, "choose", lambda *a, **k: "claude")
    monkeypatch.setattr(api, "any_key", lambda st: True)
    monkeypatch.setattr(api, "served", served)
    monkeypatch.setattr(ai_modes, "load", load)
    monkeypatch.setattr(ai_modes, "outside", lambda feature: True)
    monkeypatch.setenv("ASK_CITE", "on")
    return calls, said


def _run(question="Why did Titan's profit rise?", doc=None):
    return asyncio.run(api.slot_answer(_request(), types.SimpleNamespace(user_id="u1"), None, question, doc if doc is not None else _titan()))


def test_the_writer_s_choice_is_printed_by_finlit(writer):
    calls, _ = writer
    got = _run()
    assert _verdict(got).startswith("Net profit rose 113.7% on the year to ₹2,393 crore in Q2 FY27, after")
    assert [b["kind"] for b in got["blocks"]][2:5] == ["howtoread", "bridge", "table"]
    assert "{f:np.short}" in calls[0] and "Titan's profit" in calls[0] and ("served", "slot_built") in calls


def test_off_unless_the_server_says_so(writer, monkeypatch):
    calls, _ = writer
    monkeypatch.delenv("ASK_CITE")
    doc = _titan()
    assert _run(doc=doc) is doc and calls == []


def test_without_the_outside_writer_the_composed_answer_stands(writer, monkeypatch):
    calls, _ = writer
    monkeypatch.setattr(ai_modes, "outside", lambda feature: False)
    doc = _titan()
    assert _run(doc=doc) is doc and calls == []


@pytest.mark.parametrize("text", ["{f:np.short}\n{b:radar}", "Profit rose sharply because of gold.", RuntimeError("busy")])
def test_a_choice_that_cannot_be_built_or_a_failed_writer_leaves_the_composed_answer(writer, text):
    calls, said = writer
    said["text"] = text
    doc = _titan()
    assert _run(doc=doc) is doc
    assert ("served", "slot_failed" if isinstance(text, Exception) else "slot_composed") in calls


def test_line_one_must_be_of_what_was_asked(writer):
    _, said = writer
    said["text"] = "{f:rev.short}\n{b:table}"
    doc = _titan()
    assert _run("Why did Titan's profit rise?", doc) is doc
    assert _verdict(_run("How did Titan's sales do?", _titan())).startswith("Revenue rose")


def test_a_private_document_never_goes_to_the_writer(writer):
    calls, _ = writer
    doc = _titan()
    doc["private"] = True
    assert _run(doc=doc) is doc and calls == []


@pytest.mark.parametrize("q,lines", [("How did Titan do last quarter?", []), ("Why did Dixon's profit fall?", ["np"]),
                                     ("what is Titan's net margin", ["npm"]), ("Titan operating margin and sales", ["opm", "rev"]),
                                     ("how much debt does Titan have?", ["debt"])])
def test_what_a_question_asks_about(q, lines):
    assert answerslots.asked_lines(q) == lines
