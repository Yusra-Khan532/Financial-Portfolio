"""Task #873 (FinLit AI B8, D9): the owner's member run of 20 Dec 2026 on the scorecard, its 30 industry prompts in the head-to-head set with code
checks, kept apart from the 6 Dec totals; the nightly job's limit grown with the set."""
import re

from finlit.ask import irischeck, scorecard as SC
from finlit.jobs.registry import build_jobs


def _m6():
    return [p for p in irischeck.data()["prompts"] if p.get("set") == "M6"]


def test_the_30_industry_prompts_are_in_the_set_word_for_word_with_their_grades_and_checks():
    m6 = _m6()
    assert [p["id"] for p in m6] == [f"M6-{i:02d}" for i in range(1, 31)]
    assert irischeck.data()["m6"]["ids"] == [p["id"] for p in m6]
    assert m6[0]["prompt"].startswith("How concentrated is India's cement industry?")
    assert m6[23]["prompt"].endswith("Quote them with the date.")
    for p in m6:
        assert p["group"] == "industry" and p["task"] == "#873" and p["baseline"] in ("pass", "partial", "fail")
        assert re.fullmatch(r"[YN](/[YN]){3}", p["dec20"]["finlit"]) and re.fullmatch(r"[YN](/[YN]){3}", p["dec20"]["iris"])
        assert p["must"] and p["pass_if"]
        for rx in p["must"] + p["must_not"]:
            re.compile(rx)
    # the 20 Dec grades read as baselines: Q5 and Q6 ended as working notes (fail), Q12 was a full answer (pass), Q7 partial
    by = {p["id"]: p for p in m6}
    assert by["M6-05"]["baseline"] == "fail" and by["M6-06"]["baseline"] == "fail" and by["M6-12"]["baseline"] == "pass"
    assert by["M6-07"]["baseline"] == "partial" and by["M6-24"]["baseline"] == "fail"


def test_a_working_note_or_the_other_site_as_a_source_fails_every_industry_prompt():
    row = next(r for r in irischeck.rows() if r["id"] == "M6-06")
    note = "SBI's presentation search timed out. One last web search for PNB."
    assert irischeck.own_checks(note, row)["present"]
    assert irischeck.own_checks("Source: UltraTech presentation, via Multibagg", next(r for r in irischeck.rows() if r["id"] == "M6-02"))["present"]
    full = ("Gross NPA (GNPA) and net NPA (NNPA) of State Bank of India: GNPA 1.7% in Jul–Sep 2026 (results filing, 3 Nov 2026, p.4) ...")
    assert not irischeck.own_checks(full, row)["missing"] and not irischeck.own_checks(full, row)["present"]
    # Q7: the claim that no combined figure exists is refused (FinLit's own Banks report has it)
    q7 = next(r for r in irischeck.rows() if r["id"] == "M6-07")
    assert irischeck.own_checks("There is no combined figure for the industry.", q7)["present"]


def test_the_13_carry_their_20_dec_grade_and_both_runs_are_recorded():
    d = irischeck.data()
    m5 = {p["id"]: p["dec20"] for p in d["prompts"] if p.get("set") not in ("M6", "M9")}      # task #796: M9 carries its own 25 Dec scores
    assert len(m5) == 13 and m5["N-fx"] == {"finlit": "pass", "iris": "fail"} and m5["T2"] == {"finlit": "partial", "iris": "pass"}
    assert sum(1 for g in m5.values() if g["finlit"] == "pass") == 10 and sum(1 for g in m5.values() if g["iris"] == "pass") == 4
    runs = {(r["date"], r["prompts"]): r for r in d["runs"]}
    assert runs[("2026-12-20", 13)]["finlit"] == {"pass": 10, "partial": 3, "fail": 0}
    assert runs[("2026-12-20", 30)]["finlit"] == {"answered": 22, "figures": 25, "sourced": 27, "current": 25}
    assert runs[("2026-12-20", 30)]["iris"]["sourced"] == 8
    assert d["baseline"]["prompts"] == 26                     # the 6 Dec comparison is unchanged


def _ans(qid, verdict):
    return {"qid": qid, "question": qid, "answer": "x", "score": 80, "checks": {"verdict": verdict}}


def test_the_industry_prompts_are_counted_apart_from_the_6_dec_head_to_head():
    b = irischeck.breakdown([_ans("Q5", "pass"), _ans("N3", "pass"), _ans("M6-05", "pass"), _ans("M6-12", "fail")])
    assert b["now"] == {"pass": 2, "partial": 0, "fail": 0}           # only the 6 Dec Iris prompts
    assert b["m6"]["n"] == 2 and b["m6"]["now"] == {"pass": 1, "partial": 0, "fail": 1}
    assert b["m6"]["baseline"] == {"pass": 1, "partial": 0, "fail": 1}
    assert {p["qid"]: p["change"] for p in b["prompts"]}["M6-05"] == "better"


def test_the_scorecard_shows_the_member_runs_and_the_industry_line():
    d = irischeck.data()
    lines = SC.member_run_lines(d["runs"])
    assert len(lines) == 2
    assert "FinLit 10 pass, 3 partial, 0 fail; the other AI 4, 7, 2" in lines[0]
    assert "FinLit 22 / 25 / 27 / 25; the other AI 23 / 26 / 8 / 21" in lines[1]
    pub = {"run": {"id": 9, "asked": 130, "finishedAt": "2026-12-21T02:00:00"}, "set": {"prompts": 130},
           "totals": {"now": {"pass": 11, "partial": 2, "fail": 0}, "bank": {"n": 87, "now": {"pass": 60}},
                      "m6": {"n": 30, "now": {"pass": 20, "partial": 6, "fail": 4}, "baseline": {"pass": 18, "partial": 6, "fail": 6}}}}
    r = SC.h2h_row(pub, d["baseline"], d["runs"])
    assert r["numbers"]["asked"] == 13                                  # 130 asked, less the 87 bank and the 30 industry prompts
    text = " ".join(r["lines"])
    assert "The 20 Dec industry prompts (task #873), 30 asked: 20 pass, 6 partial, 4 fail (FinLit on 20 Dec: 18, 6, 6)" in text
    assert "Member run 2026-12-20" in text
    assert SC.h2h_row({"run": None}, d["baseline"], d["runs"])["lines"][1].startswith("Member run 2026-12-20")


def test_the_nightly_job_has_room_for_the_whole_set():
    job = {j.name: j for j in build_jobs()}["ai-h2h-check"]
    n = len(irischeck.rows())
    assert n >= 130
    assert job.max_runtime_min * 60 >= n * (75 + 12.5)               # every answer cut at 75 s, 12.5 s apart
