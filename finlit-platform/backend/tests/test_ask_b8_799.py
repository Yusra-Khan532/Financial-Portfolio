"""Task #799 (FinLit AI plan B8): the head-to-head again. The prompts not passed on 11 Dec fixed at their cause (Q7: Jaguar Land Rover read no
company; T2: a table whose header states the period was read as figures without a period; N3: a question that asks on what date was marked "no
figure" for answering with dates); the set grown to 100 with the question bank (its own group, the Iris totals kept apart); a run only in the
quiet hours."""
from datetime import datetime, timezone

from finlit.ask import bankcheck, companies, irischeck, irisjob, scorecard as SC

NAMES = [("tata motors passenger vehicles", "TMPV", False), ("tata motors", "TMCV", False)]


def test_q7_jaguar_land_rover_reads_its_listed_parent_and_the_animal_does_not():
    assert companies.find("Compare Jaguar Land Rover's guidance with its actual results for each of the last four quarters.", NAMES, {"TMPV", "TMCV"}) == ["TMPV"]
    assert companies.find("How did JLR do last quarter?", NAMES, {"TMPV", "TMCV"}) == ["TMPV"]
    assert companies.find("Is the jaguar population in India growing?", NAMES, {"TMPV", "TMCV"}) == []


def test_t2_a_table_header_or_lead_line_gives_its_rows_their_period():
    t = ("| Stock | MF ownership change, Jun to Sep 2026 | FPI ownership change, Jun to Sep 2026 |\n|---|---|---|\n"
         "| HDFCBANK | +1.4% | -1.6% |\n| ICICIBANK | +1.1% | -1.2% |\n\nSource: NSE shareholding pattern filings.")
    assert bankcheck.measures(t)["datedShare"] == 1.0
    assert bankcheck.measures("Between June and September 2026:\n- HDFCBANK MF +1.4%\n- ICICIBANK MF +1.1%")["datedShare"] == 1.0
    assert bankcheck.measures("| Stock | MF change |\n|---|---|\n| HDFCBANK | +1.4% |")["datedShare"] == 0.0   # no period anywhere: still flagged
    assert bankcheck.measures("Holdings changed:\n- HDFCBANK 1.4%\n\nTCS 2%")["dated"] == 0


def test_n3_dates_answer_a_question_that_asks_on_what_date():
    row = [r for r in irischeck.rows(["N3"])][0]
    text = "Aerospace & Defense turned Confirmed on 3 Dec 2026 and Healthcare Services on 3 Dec 2026 [FinLit Sector Pulse, 6 Dec 2026]."
    assert "no figure" not in bankcheck.fixed(text, None, row)["notes"]
    plain = dict(row, question="Which sectors are strong on Sector Pulse?")
    assert "no figure" in bankcheck.fixed(text, None, plain)["notes"] or plain["intent"] not in ("FACT", "CMP", "SCR", "NEWS")


def test_the_set_is_100_the_bank_prompts_kept_apart_from_the_iris_totals():
    every = irischeck.rows()
    rows = [r for r in every if r.get("set") not in ("M6", "M9")]   # task #873: the owner's 30 industry prompts of 20 Dec (set "M6") are counted apart;
    # task #796: so are the 35 questions of the owner's 25 Dec member run (set "M9")
    bank = [r for r in rows if r["group"] == "bank"]
    assert len(rows) == 100 and len(bank) == 87 and len({r["id"] for r in rows}) == 100
    assert len(every) == 165 and len({r["id"] for r in every}) == 165 and sum(r.get("set") == "M6" for r in every) == 30
    assert sum(r.get("set") == "M9" for r in every) == 35
    assert {r["bucket"] for r in bank} >= {"MAC", "COM", "MFD", "BND", "REG", "EDU"} and all(r["baseline"] is None for r in bank)
    answers = [{"qid": "Q5", "question": "q", "score": 90, "answer": "x", "checks": {"verdict": "pass"}},
               {"qid": bank[0]["id"], "question": "b", "score": 20, "answer": "y", "checks": {"verdict": "fail"}}]
    b = irischeck.breakdown(answers)
    assert b["now"] == {"pass": 1, "partial": 0, "fail": 0} and b["bank"] == {"n": 1, "now": {"pass": 0, "partial": 0, "fail": 1}}
    pub = {"run": {"id": 3, "asked": 2, "finishedAt": "2026-12-19 01:00"}, "set": {"prompts": 13},
           "totals": {"now": b["now"], "bank": b["bank"]}}
    r = SC.h2h_row(pub, irischeck.data()["baseline"])
    assert r["numbers"]["asked"] == 1 and any("question-bank prompts" in x for x in r["lines"]) and any("not in the repository" in x for x in r["lines"])


def test_a_run_of_the_big_set_starts_only_in_the_quiet_hours():
    utc = lambda h, m: datetime(2026, 12, 18, h, m, tzinfo=timezone.utc)   # noqa: E731  IST = UTC + 5:30
    assert irisjob.quiet_hours(utc(16, 0)) and irisjob.quiet_hours(utc(2, 59))        # 21:30 and 08:29 IST
    assert not irisjob.quiet_hours(utc(3, 0)) and not irisjob.quiet_hours(utc(15, 59))   # 08:30 and 21:29 IST
