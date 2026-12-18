"""FinLit AI plan F3: earnings-call answers by quote retrieval (no outside model), checked by the same check_answer as the model's, compared with
the model's answers in shadow (the job's run summary), and used only in local mode (EARNINGS_MODE=local, the team's switch)."""
import pytest

from earnings_fakes import FakeProvider, fixture_pdf, honest_answers
from finlit.earnings import local as EL
from finlit.earnings.questions import BY_ID, QUESTIONS
from finlit.earnings.transcripts import extract_pages
from finlit.earnings.validate import Transcript, check_answer


def _pages():
    return extract_pages(fixture_pdf(), 120)


def test_the_transcripts_own_sentences_answer_the_questions_and_pass_the_quote_check():
    pages = _pages()
    raw = EL.answers(QUESTIONS, pages)
    assert "what-changed" not in raw                                   # needs two calls compared in words: left to the model
    cur = Transcript.from_pages("this call", pages)
    checked = {q: check_answer(a, cur) for q, a in raw.items()}
    covered = [q for q, c in checked.items() if c.covered]
    assert {"guidance-outlook", "margins-costs", "capex-debt"} <= set(covered)
    for q in covered:
        assert not checked[q].dropped                                    # every local sentence is a real excerpt, no advice word
        for s in checked[q].sentences:
            assert s["text"] == s["quote"] and s["quote_ref"].startswith("page ")


def test_the_comparison_counts_coverage_and_the_models_quotes_found():
    model = {"capex-debt": {"covered": True, "sentences": [{"quote": "we plan to spend 1,200 crore rupees this year"}]},
             "risks-raised": {"covered": False, "sentences": []}}
    local = {"capex-debt": {"covered": True, "sentences": [{"quote": "On capital expenditure, we plan to spend 1,200 crore rupees this year on the new plant."}]},
             "risks-raised": {"covered": True, "sentences": [{"quote": "Chinese imports remain a concern for the industry."}]}}
    c = EL.compare(local, model)
    assert c == {"questions": 2, "coverageAgreePct": 50.0, "modelQuotes": 1, "quotesFoundPct": 100.0}


def test_local_mode_is_the_teams_switch_and_never_calls_a_model():
    assert EL.mode({}) == "outside" and EL.mode({"EARNINGS_MODE": "local"}) == "local"
    p = EL.LocalProvider()
    assert p.configured and p.model == "local-quotes-1"


from test_earnings_job import ENV, answers, run, seed, small_texts  # noqa: E402,F401  (fixtures and helpers)
from test_integration import store  # noqa: E402,F401


@pytest.mark.integration
async def test_in_local_mode_the_job_answers_from_the_transcript_and_the_shadow_compares_with_the_model(store, monkeypatch):  # noqa: F811
    await seed(store)
    res = await run(store, EL.LocalProvider(), env={**ENV, "EARNINGS_MODE": "local"})
    assert res["status"] == "ok" and res.get("llm_requests", 0) == 0                     # no model asked
    a = await answers(store)
    assert a and all(x["model"] == "local-quotes-1" for x in a.values())
    assert a["capex-debt"]["validated"] and a["capex-debt"]["answer"]["covered"]
    # with the model's answers stored (another run with the fake model), the shadow compares the two on the same calls
    await seed(store)
    res2 = await run(store, FakeProvider(honest_answers))
    sh = res2["localShadow"]
    assert sh["calls"] >= 1 and sh["model"] == "local-quotes-1" and sh["coverageAgreePct"] is not None
