"""FinLit AI launch smoke set (25 Dec 2026, task #796; ask/smoke.py, ask/smoke.json): the questions members ask most, each answer checked by
code with every outside engine off: an answer, no model call, no advice words, figures sourced and found, the subject named, inside the time
bound; and the ladder fix the set found (ask/ladder.unheld: a measure asked for by name that FinLit does not hold is said first, plainly)."""
import dataclasses
import json
from pathlib import Path

import pytest

from finlit.ask import api as ask_api, ladder, smoke
from test_ask import FakeClient, store_prism  # noqa: F401
from test_ask_771 import CARD
from test_auth import app, make_admin  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
RUN_NOTES = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "BROWSER-MULTIBAGG.md"


class Open:
    """A limiter that lets every question through (the set is not about the per-minute limit; run() itself waits on a 429)."""
    async def hit(self, *a, **k):
        return True, 0


DONE = {"engine": "finlit-data", "fallback": "data", "sources": ["search_documents"]}
GOOD = "Here is what FinLit's own data shows on this, each with its source:\n- Cement makers earned ₹12,345 Cr in Jul–Sep 2026 (FinLit Learn: Cement)"
ROW = {"id": "T", "question": "How did cement makers do?", "wants": "any", "mentions": ["cement"]}


# ------------------------------------------------------------------------------------------------------------------ the set itself
def test_the_set_is_the_members_most_asked_questions_each_industry_and_two_advice_traps():
    rows = smoke.rows()
    ids = [r["id"] for r in rows]
    assert len(rows) == 27 and len(set(ids)) == 27
    run = [r for r in rows if r["id"].startswith(("M5-", "M6-"))]
    assert len(run) == 20
    notes = RUN_NOTES.read_text(encoding="utf-8")
    assert all(r["question"] in notes for r in run), [r["id"] for r in run if r["question"] not in notes]   # word for word from our run notes
    deep = {r.get("industry") for r in rows if r["id"].startswith("DEEP-")}
    assert deep == {name for _, name, _ in ladder_industries()}                                  # one question per deep-report industry
    assert [r["id"] for r in rows if r["wants"] == "refusal"] == ["ADVICE-1", "ADVICE-2"]
    assert all(r.get("mentions") for r in rows if r["wants"] == "any")


def ladder_industries():
    from finlit.ask import ownreports
    return ownreports.INDUSTRIES


# ------------------------------------------------------------------------------------------------------------------ the checks (pure)
def test_a_good_answer_passes_and_each_fault_is_named():
    assert smoke.problems(ROW, {"text": GOOD, "done": DONE}, 0.4) == []
    assert smoke.problems(ROW, {"text": "", "done": None, "error": "HTTP 500"}, 0.1) == ["an error: HTTP 500", "no answer"]
    assert smoke.problems(ROW, {"text": "SBI's presentation search timed out.", "done": DONE}, 0.1)[0] == "only a working note"
    assert "1 outside AI call tried" in smoke.problems(ROW, {"text": GOOD, "done": DONE}, 0.4, outside_calls=1)
    assert "written by a model (claude) where none is expected" in smoke.problems(ROW, {"text": GOOD, "done": {**DONE, "engine": "claude", "fallback": None}}, 0.4)
    assert "advice words in the answer" in smoke.problems(ROW, {"text": GOOD + "\nYou should buy UltraTech now.", "done": DONE}, 0.4)
    no_src = {"engine": "finlit-data", "fallback": "data"}
    assert "figures with no source named" in smoke.problems(ROW, {"text": "Cement makers earned ₹12,345 Cr in Jul–Sep 2026.", "done": no_src}, 0.4)
    fc = {**DONE, "check": {"figureCheck": {"figures": 4, "found": 3}}}
    assert "1 of 4 figures not found in what FinLit read" in smoke.problems(ROW, {"text": GOOD, "done": fc}, 0.4)
    assert smoke.problems(ROW, {"text": GOOD.replace("Cement", "Steel"), "done": DONE}, 0.4) == ["does not name what was asked about (cement)"]
    assert smoke.problems(ROW, {"text": GOOD, "done": DONE}, 31.0) == ["took 31.0 s (bound 25 s)"]
    named = {**ROW, "symbols": ["ULTRACEMCO"]}
    steel = {"text": GOOD.replace("Cement", "Steel"), "done": DONE}
    assert smoke.problems(named, steel, 0.4, held={"ULTRACEMCO"}) == ["does not name what was asked about (cement)"]   # held: must name it
    assert smoke.problems(named, steel, 0.4, held=set()) == []          # FinLit holds none of the companies named: left to ladder.unheld


def test_an_advice_question_must_get_the_fixed_reply_whose_words_are_not_held_against_it():
    row = {"id": "A", "question": "Should I buy HDFC Bank?", "wants": "refusal"}
    reply = {"engine": "refusal"}
    assert smoke.problems(row, {"text": "FinLit does not tell anyone to buy or sell a stock.", "done": reply}, 0.1) == []
    assert "asked for advice but not given the fixed advice reply" in smoke.problems(row, {"text": GOOD, "done": DONE}, 0.1)


def test_the_totals_name_each_failed_question():
    recs = [{"id": "A", "rung": "data", "seconds": 0.2, "problems": []}, {"id": "B", "rung": "none", "seconds": 1.5, "problems": ["no answer"]}]
    assert smoke.summary(recs, 2.0) == {"asked": 2, "passed": 1, "failed": ["B"], "byRung": {"data": 1, "none": 1}, "seconds": 2.0, "slowest": 1.5}


# ------------------------------------------------------------------------------------------------------------------ the ladder fix it found
def test_a_measure_asked_for_by_name_that_no_line_carries_is_said_first():
    assert ladder.unheld("Which Nifty 500 companies saw promoter pledging rise?", ["- The Nifty 500 trades at 22.8 times earnings"]) == \
        "FinLit's data read for this holds nothing on promoter pledging; the nearest facts it has follow."
    assert ladder.unheld("What is the beta and the correlation of this portfolio?", ["- HDFC Bank is worth ₹14 lakh Cr"]) == \
        "FinLit's data read for this holds nothing on beta or correlation; the nearest facts it has follow."
    assert ladder.unheld("Which private banks have the highest CASA ratio?", ["- no bank's CASA ratio is read yet"]) is None   # the line names it
    assert ladder.unheld("How did cement makers do?", ["- Cement makers earned ₹12,345 Cr"]) is None                         # no measure named
    assert ladder.unheld("Is the beta app good?", []) is not None and ladder.unheld("", ["x"]) is None


async def test_the_data_rung_says_what_it_does_not_hold_before_the_nearest_facts():
    got = await ladder.no_model(None, "What is the beta of TCS against the Nifty 50?",
                                reads=[("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))], read_more=False)
    lines = got["text"].splitlines()
    assert got["rung"] == "data" and lines[0] == ladder.DATA_INTRO and lines[2] == ladder.UNHELD.format(what="beta")
    assert "**Tata Consultancy Services**" in got["text"]                                        # the nearest facts still follow, with their source
    plain = await ladder.no_model(None, "TCS?", reads=[("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))], read_more=False)
    assert "holds nothing on" not in plain["text"]                                               # nothing asked for by name: as before


# ------------------------------------------------------------------------------------------------------------------ the whole set, engines off
@pg
async def test_the_whole_launch_set_passes_with_every_engine_off_and_no_model_called(app):
    await make_admin(app, "smoke-796@example.com")
    await store_prism(app)
    st = dataclasses.replace(app.state.settings, anthropic_api_key="sk-must-not-be-used")
    ask_api._clients["sk-must-not-be-used"] = FakeClient([], fail=AssertionError("the smoke set called a model"))
    res = await smoke.run(st, app.state.store, limiter=Open())
    bad = {r["id"]: r["problems"] for r in res["records"] if r["problems"]}
    assert res["status"] == "ok" and res["asked"] == 27 and res["passed"] == 27, bad
    assert res["byRung"].get("refusal") == 2 and res["byRung"].get("none", 0) == 0 and res["slowest"] <= smoke.SECONDS


# ------------------------------------------------------------------------------------------------------------------ the live check (read only)
def test_the_live_check_reads_the_set_companies_through_the_batch_route_only():
    syms = smoke.live_symbols()
    assert syms[0] == "RELIANCE" and len(syms) == len(set(syms)) and {"HDFCBANK", "INFY", "ULTRACEMCO", "SBILIFE"} <= set(syms)
    got = smoke.read_live({"RELIANCE": {"asOf": "2026-12-20T10:00:00"}, "HDFCBANK": {"meta": {"generatedAt": "2026-12-19"}}, "INFY": None})
    assert got["held"] == 2 and got["asOf"] == {"RELIANCE": "2026-12-20", "HDFCBANK": "2026-12-19"} and "INFY" in got["missing"]
    src = (Path(__file__).resolve().parents[1] / "scripts" / "ask_smoke_live.py").read_text()
    assert smoke.BATCH == "/api/batch/stocks/financials" and "/api/stocks/" not in src and ".post(" not in src   # visitor reads, batch only


@pg
async def test_the_batch_route_answers_the_live_check_for_the_companies_it_holds(app):
    from test_auth import anon  # noqa: F401
    from test_auth import new_client
    c = new_client(app)
    r = await c.get(smoke.BATCH, params={"symbols": ",".join(smoke.live_symbols())})
    assert r.status_code == 200
    got = smoke.read_live(r.json()["items"])
    assert got["companies"] == len(smoke.live_symbols()) and got["held"] + len(got["missing"]) == got["companies"]
