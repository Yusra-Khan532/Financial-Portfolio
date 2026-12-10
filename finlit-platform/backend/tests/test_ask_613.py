"""Task #613: complete answers at the level the question needs (ask/depth.py; the owner, 7 Dec 2026: "remove the limit of answer content as in
answers everything is not covered, think more how answer can be more best as multibag gives best answers and have proper strategies of answering
level").

What must hold:
- No 200-word cap: the instructions ask for the whole question to be covered, at the level the note gives (Brief, Standard or Detailed).
- The level: the member's choice wins; else words asking for detail or for little, then the question's kind and weight.
- Each level has its shape (key takeaways and complete sections at Detailed, tables for figures over periods), its reading plan, time, room and
  thinking; the shape check and the Answer check judge an answer against its own level.
- The deadline bounds reading, not writing: an answer being written may finish (up to the level's write_until), but a stream that stops sending
  words is still stopped.
- The panel's choice reaches the answer, and is part of the cache key."""

import asyncio
import dataclasses
import re

import pytest

from finlit.ask import api as ask_api, blueprints, depth, qbank, service, shape
from test_ask import FakeClient, ask, enable
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------------------------ the level of a question

@pytest.mark.parametrize("q,kind,heavy,want", [
    ("What is TCS's market cap?", "lookup", False, "brief"),
    ("Hi", "greeting", False, "brief"),
    ("What is P/E?", "concept", False, "brief"),
    ("Explain P/E ratio in detail with an example", "concept", False, "deep"),
    ("How is HDFC Bank doing?", "bank", False, "deep"),
    ("Is Infosys fundamentally strong?", "company", False, "deep"),
    ("Give me a full analysis of Reliance", "company", False, "deep"),
    ("Reliance ka analysis vistar se batao", "company", False, "deep"),
    ("Why did Tata Motors fall today?", "move", False, "standard"),
    ("What did Infosys management say on the last call?", "results", False, "standard"),
    ("Compare HDFC Bank and ICICI Bank", "compare", True, "deep"),
    ("HDFC Bank vs ICICI Bank NIM", "compare", False, "standard"),
    ("Bridge HDFC Bank's NIM over the last six quarters", "bank_results", True, "deep"),
    ("How is TCS doing, in one line?", "company", False, "brief"),
])
def test_the_level_follows_the_question(q, kind, heavy, want):
    assert depth.level_of(q, kind, heavy=heavy) == want


def test_the_members_choice_wins():
    assert depth.level_of("What is TCS's market cap?", "lookup", chosen="deep") == "deep"
    assert depth.level_of("Give me a full analysis of Reliance", "company", chosen="brief") == "brief"
    assert depth.level_of("How is HDFC Bank doing?", "bank", chosen="auto") == "deep"
    assert depth.level_of("x", None, chosen="nonsense") == "standard"


def test_each_level_says_its_shape_and_never_drops_a_part():
    b, s, d = depth.note("brief"), depth.note("standard"), depth.note("deep")
    assert "one to four sentences" in b and "answer each part" in b
    assert "every part the question asks" in s and "Never drop a part" in s and "3 to 6" in s and "table" in s
    assert "Key takeaways" in d and "valuation against its own history and peers" in d and "in a table" in d and "complete beats short" in d
    assert "Never drop a part" in d
    assert depth.note("unknown") == s


def test_each_level_gets_its_time_room_and_thinking():
    normal = service.normal()
    st = dataclasses.make_dataclass("S", [("ask_max_tokens", int)])(6000)
    std, deep_, brief = depth.budget("standard", normal), depth.budget("deep", normal), depth.budget("brief", normal)
    assert (std.deadline, std.write_until) == (service.DEADLINE, 110.0)
    assert deep_.heavy and deep_.rounds == service.HEAVY_ROUNDS and deep_.write_until == 170.0
    assert brief.write_until == 60.0
    assert (depth.max_tokens("brief", st), depth.max_tokens("standard", st), depth.max_tokens("deep", st)) == (6000, 8000, 14000)
    assert depth.max_tokens("deep", dataclasses.replace(st, ask_max_tokens=16000)) == 16000
    assert (depth.effort("deep", "low"), depth.effort("deep", "high"), depth.effort("standard", "low")) == ("medium", "high", "low")


def test_the_instructions_have_no_200_word_cap_and_ask_for_the_whole_question():
    s = service.SYSTEM
    assert "200 words" not in s and "Say less rather than stop half-way" not in s and "2 to 4 numbered sections" not in s
    assert "Cover the whole question" in s and "never leave a part out to keep the answer short" in s
    assert "The note with the question gives the answer level (Brief, Standard or Detailed)" in s
    assert "Figures for three or more periods" in s and "A table never replaces the explanation" in s
    assert "Answer level" not in s                         # the level itself is in the note with the question, after the cached prefix


def test_the_shapes_follow_the_level():
    deep, std = blueprints.blueprint("company", "deep"), blueprints.blueprint("company", "standard")
    assert "Key takeaways" in deep and "Three to six points" in deep and "what management said against what it delivered" in deep
    assert "Key takeaways" not in std and "Two to five points" in std
    assert "1. What it is" in blueprints.blueprint("concept", "standard") and "No sections" in blueprints.blueprint("concept", "brief")
    for k in blueprints.kinds_list():
        for lv in depth.LEVELS:
            assert not re.search(r"\b(buy|sell|recommend\w*|target price|you should)\b", blueprints.blueprint(k, lv), re.I), (k, lv)


def test_a_deep_comparison_note_asks_for_the_rest_of_the_question_too():
    label = qbank.classify("Compare HDFC Bank and ICICI Bank")
    std = qbank.note(label, ["company"], "Compare HDFC Bank and ICICI Bank")
    deep = qbank.note(label, ["company"], "Compare HDFC Bank and ICICI Bank", level="deep")
    assert "at most three numbered sections" in std and "No other tables." in std
    assert "cover everything else the question asks" in deep and "except one more for figures over several years" in deep


def _answer(sections: int, points: int, words_per_point: int, lead: str = "TCS grew steadily in FY26 with stable margins.") -> str:
    out = [lead]
    for i in range(1, sections + 1):
        out.append(f"{i}. Section {i}")
        out += [f"- {' '.join(['word'] * words_per_point)} 12% [results filing, 17 Oct 2026]" for _ in range(points)]
    return "\n".join(out)


def test_the_shape_check_judges_an_answer_against_its_own_level():
    std = shape.measure(_answer(5, 4, 18))                 # about 450 words in five sections: fine at Standard, too long for Brief
    assert shape.problems(std, "company", "standard") == []
    assert any("words" in p for p in shape.problems(std, "lookup", "brief"))
    deep = shape.measure(_answer(8, 5, 25))                # about 1,100 words in eight sections: fine at Detailed
    assert shape.problems(deep, "company", "deep") == []
    assert any("sections" in p for p in shape.problems(deep, "company", "standard"))
    thin = shape.measure(_answer(2, 2, 10))
    assert any("at least 4" in p for p in shape.problems(thin, "company", "deep"))


# ------------------------------------------------------------------------------------------------------------------ writing is never cut

async def _writer(sink, chunks, gap):
    for c in chunks:
        await asyncio.sleep(gap)
        sink.append(c)
    return "finished"


async def test_an_answer_being_written_finishes_past_the_deadline():
    sink: list = []
    got = await service.bounded(_writer(sink, ["a"] * 10, 0.05), sink, 0, left=0.12, extra=5.0)
    assert got == "finished" and len(sink) == 10


async def test_reading_that_has_written_nothing_still_stops_at_the_deadline():
    sink: list = []

    async def reading():
        await asyncio.sleep(5)
        return "late"
    with pytest.raises(asyncio.TimeoutError):
        await service.bounded(reading(), sink, 0, left=0.1, extra=5.0)


async def test_a_stream_that_stops_sending_words_is_stopped(monkeypatch):
    monkeypatch.setattr(service, "STALL_SECONDS", 0.2)
    sink: list = []

    async def stalls():
        sink.append("first words")
        await asyncio.sleep(5)
        return "never"
    with pytest.raises(asyncio.TimeoutError):
        await service.bounded(stalls(), sink, 0, left=0.05, extra=5.0)


async def test_no_grace_beyond_write_until():
    sink: list = []
    with pytest.raises(asyncio.TimeoutError):
        await service.bounded(_writer(sink, ["a"] * 50, 0.05), sink, 0, left=0.1, extra=0.3)
    assert 0 < len(sink) < 50


# ------------------------------------------------------------------------------------------------------------------ with the database

@pg
async def test_a_detailed_answer_gets_its_note_room_and_level_and_the_choice_is_part_of_the_cache_key(app):
    from test_ask_engine import fresh_switch
    await fresh_switch(app)
    client = FakeClient([{"text": ["P/E compares a share's price with its earnings per share."]},
                         {"text": ["P/E is price over earnings."]}])
    enable(app, client)
    m = await signed_in(app, "lvl1@example.com", plan="silver")
    r, ev = await ask(m, "What is a P/E ratio?", depth="deep")
    assert r.status_code == 200 and ev[-1][0] == "done" and ev[-1][1]["level"] == "deep"
    call = client.calls[0]
    note = " ".join(b.get("text", "") for msg in call["messages"] if isinstance(msg.get("content"), list) for b in msg["content"] if isinstance(b, dict))
    note += " ".join(msg["content"] for msg in call["messages"] if isinstance(msg.get("content"), str))
    assert "Answer level: Detailed" in note and "Key takeaways" in note
    assert call["max_tokens"] == 14000 and call["output_config"] == {"effort": "medium"}
    m2 = await signed_in(app, "lvl2@example.com", plan="silver")       # the same question at Brief is not served the Detailed answer
    r2, ev2 = await ask(m2, "What is a P/E ratio?", depth="brief")
    assert ev2[0][1]["cached"] is False and ev2[-1][1]["level"] == "brief" and len(client.calls) == 2
    assert client.calls[1]["max_tokens"] == ask_api.depth.max_tokens("brief", app.state.settings)
    assert (await m.post("/api/ask", json={"question": "x", "depth": "huge"})).status_code == 422
