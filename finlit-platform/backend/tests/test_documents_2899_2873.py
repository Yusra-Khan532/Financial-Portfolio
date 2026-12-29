"""#2899 and #2873 together in with_document (the coordinator, 28 Dec 2026): with the explained answers on, each question gets exactly one
document, in this order: ANSWER-FORMAT's company document, WRITER's general document for a FinLit-data reply, and #2899's honest
document only where neither made one. With them off, none, as each pull request has it on its own."""
import pytest

from test_answer_send import RESULTS_Q
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

QUESTIONS = [(RESULTS_Q, "results"),                                          # a company question: ANSWER-FORMAT's document
             ("What is WPI inflation now?", "concept"),                       # a general question with a held answer: the general document
             ("What are Reliance Industries' carbon emissions?", "honest")]    # nothing held about the company: #2899's honest document


@pg
@pytest.mark.parametrize("q, kind", QUESTIONS)
async def test_switch_on_each_question_gets_exactly_one_document(app, ingested, monkeypatch, q, kind):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    from finlit.ask import answersend
    made, real = [], answersend.honest

    async def spy(*a, **k):
        doc = await real(*a, **k)
        made.append(doc)
        return doc
    monkeypatch.setattr(answersend, "honest", spy)
    m = await signed_in(app, "docs-on@example.com", plan="gold")
    r, ev = await ask(m, q)
    docs = [d for e, d in ev if e == "doc"]
    assert r.status_code == 200 and len(docs) == 1, [e for e, _ in ev]
    if kind == "honest":                                                     # made through with_doc's `instead`, neither side having one
        assert made and made[-1] is not None and docs[0]["type"] == "figure"
        assert docs[0]["blocks"][0]["text"].startswith(("This answer doesn't have", "FinLit doesn't hold"))
    else:
        assert docs[0]["type"] == kind and made == []                        # the honest document never stands over a made one


@pg
@pytest.mark.parametrize("q, kind", QUESTIONS)
async def test_switch_off_no_document(app, ingested, monkeypatch, q, kind):  # noqa: F811
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    m = await signed_in(app, "docs-off@example.com", plan="gold")
    r, ev = await ask(m, q)
    assert r.status_code == 200 and "doc" not in [e for e, _ in ev]
