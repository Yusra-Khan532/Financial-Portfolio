"""The coordinator (27 Dec 2026): WRITER's general answer document had no caller, so a general question kept its plain text whatever was
counted. It is now last in with_document's order: ANSWER-FORMAT's documents first, then answergeneral from the pieces of the FinLit-data reply
just composed (no second search, the same line one); a refused or missing document leaves the text as it is; behind the same switch. A
written answer's stream is never held for it."""
import pytest

from finlit.ask import api, answergeneral

PIECE = {"role": "lead", "kind": "faq", "text": "**What is the Vega rate?** The rate at which Vega Central Bank lends to banks overnight.",
         "source": "FinLit Learn: Vega rates › Questions people ask › What is the Vega rate?", "link": "finlitventures.com/learn/economy/vega#faq",
         "date": "18 Dec 2026", "doc": "vega", "qa": [{"q": "What is the Vega rate?", "a": "The rate at which Vega Central Bank lends to banks overnight."}],
         "shown": True}


def test_the_general_document_is_built_from_the_reply_s_own_pieces():
    doc = api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE], "followups": []})
    assert doc is not None and doc["blocks"][0]["kind"] == "verdict"
    assert "Vega Central Bank lends to banks overnight" in doc["blocks"][0]["text"]


@pytest.mark.parametrize("reply", [None, {}, {"question": "What is the Vega rate?", "pieces": []}])
def test_no_reply_or_no_pieces_makes_no_document(reply):
    assert api.general_document(reply) is None


def test_a_refused_or_failing_document_leaves_the_text(monkeypatch):
    monkeypatch.setattr(answergeneral, "general", lambda q, p, f=(): None)
    assert api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE]}) is None

    def broken(q, p, f=()):
        raise RuntimeError("no")
    monkeypatch.setattr(answergeneral, "general", broken)
    assert api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE]}) is None


def test_the_closest_question_line_is_carried_as_its_pair_so_the_document_frames_it_once():
    from finlit.ask import explain
    line = ('- The closest question FinLit answers is: "Why did Vega Central Bank raise it?" Prices rose 5.2% in November 2026. (FinLit Learn: '
            "Vega rates › Questions people ask › What is the Vega rate? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq)")
    p = explain.piece_of(line, "lead")
    assert p["kind"] == "faq" and p["text"].startswith("**Why did Vega Central Bank raise it?** Prices rose 5.2%") and p["framed"] == "closest_question"
    assert p["qa"] == [{"q": "Why did Vega Central Bank raise it?", "a": "Prices rose 5.2% in November 2026."}]


# ------------------------------------------------------------------------------------------------ end to end, through the real /api/ask
from test_answer_send import RESULTS_Q  # noqa: E402
from test_ask import ask, pg  # noqa: E402
from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401

GENERAL_Q = "What is the equity risk premium, and what does it say about valuations now?"


@pytest.fixture
def built(monkeypatch):
    """Every general document made, with the question it was made for."""
    made = []
    real = answergeneral.general

    def spy(q, pieces, followups=()):
        doc = real(q, pieces, followups)
        made.append((q, doc))
        return doc
    monkeypatch.setattr(answergeneral, "general", spy)
    return made


@pg
async def test_a_general_question_gets_the_general_document_on_the_finlit_data_reply(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "general@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    names = [e for e, _ in ev]
    assert r.status_code == 200 and ev[-1][1]["engine"] == "finlit-data"
    assert built and built[0][0] == GENERAL_Q                                            # made once, from this reply's pieces
    if built[0][1] is not None:                                                          # the check passed: it is sent, before done
        assert names[-2:] == ["doc", "done"] and dict(ev)["doc"]["type"] == "concept"
    else:                                                                                # refused: the text stands, no doc
        assert "doc" not in names


@pg
async def test_a_company_question_gets_answer_format_s_document_never_the_general_one(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "company@example.com", plan="gold")
    r, ev = await ask(m, RESULTS_Q)
    assert r.status_code == 200 and dict(ev).get("doc", {}).get("type") == "results"
    assert built == []                                                                   # never built when the company side answered


@pg
async def test_a_refused_general_document_leaves_the_text_as_it_was(app, ingested, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(answergeneral, "general", lambda q, p, f=(): None)
    m = await signed_in(app, "refused@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    names = [e for e, _ in ev]
    assert r.status_code == 200 and "doc" not in names and "".join(d["text"] for e, d in ev if e == "text").strip()


@pg
async def test_with_the_switch_off_nothing_changes(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    m = await signed_in(app, "off@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    assert r.status_code == 200 and "doc" not in [e for e, _ in ev] and built == []
