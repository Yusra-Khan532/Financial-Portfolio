"""Task #867: the owner's recheck graded in one step (ask/recheck867.py).

The owner's FINAL REPORT (a markdown table, one row per check) is read; each row's excerpt (or the full answer, when given) is checked by code
against the same rule the recheck prompt states; the row is set beside the 22 Dec result; and the note for the workspace is written: a LIVE PROOF
summary when every testable check passes, otherwise the list of FAILs with their excerpts for the coordinator. Pure: no network, no database.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from finlit.ask import recheck867 as rc

BACKEND = Path(__file__).resolve().parents[1]


def _report(rows):
    head = "| # | Check | PASS / FAIL / NOT TESTABLE | Copied excerpt (max 2 lines) |\n|---|---|---|---|\n"
    body = "".join(f"| {cid} | {rc.LABELS[cid]} | {v} | {ex} |\n" for cid, v, ex in rows)
    return "Some words before.\n\n" + head + body + "\nStarted 09:10 IST, finished 09:40 IST.\n"


ALL_PASS = [
    ("5", "PASS", "Net profit (standalone), Sep 2026: ₹18,641 Cr. Consolidated net profit, Sep 2026: ₹20,403 Cr (FinLit's results)"),
    ("b", "PASS", "The RBI last changed the repo rate on 4 December 2026, raising it to 6.00%."),
    ("d", "PASS", "Since you last asked: capacity now 210.1 mtpa"),
    ("f", "PASS", "Infosys, Reliance Industries (date not given), Tata Steel"),
    ("g", "PASS", "Weighted equally (no quantities saved). Sources: FinLit's prices (page 7 / answer 7)"),
    ("c", "PASS", "Dividend ₹11 in 2025, raised to ₹12 in 2026"),
    ("d2", "PASS", "Note: 210.1 + 46.1 = 256.2 mtpa, which differs from the 240 mtpa also given above"),
    ("f2", "PASS", "Wipro (BSE 507685): results filed"),
    ("e", "PASS", "the line with 2.39 is marked"),
    ("10", "PASS", "41 of 120 figures without a source. Newest answer check: 23 Dec 06:00"),
    ("11", "PASS", "FinLit does not keep analysts' estimates for TCS. What FinLit has instead: ... (6 s)"),
    ("12", "PASS", "Reading FinLit's own industry report. Sources: FinLit Learn, Textiles & Apparels (5 s)"),
    ("13", "PASS", "see e"),
    ("14", "PASS", "Net interest margin is not ranked or compared across companies on FinLit (Banks). (4 s)"),
    ("1", "PASS", "TCS has paid ₹11 and ₹12 a share"),
    ("2", "PASS", "no underscores in any answer"),
    ("3", "PASS", "Infosys, Tata Steel"),
    ("4", "PASS", "Sources: FinLit's results, UltraTech's presentation"),
    ("6", "PASS", "4 December 2026 (a rise to 6.00%); the /macro card says 4 Dec 2026"),
    ("7", "PASS", "You asked \"How did TCS do in Q2?\" today at 09:12"),
    ("8", "PASS", "Sources: FinLit's results, TCS's filings"),
    ("9", "PASS", "Tata Motors Passenger Vehicles (TMPV): ... Tata Motors Commercial Vehicles (TMCV): ..."),
]


def _by_id(result):
    return {r["id"]: r for r in result["rows"]}


def test_every_check_of_the_prompt_is_known_in_its_order():
    assert list(rc.LABELS) == ["5", "b", "d", "f", "g", "c", "d2", "f2", "e", "10", "11", "12", "13", "14",
                               "1", "2", "3", "4", "6", "7", "8", "9"]
    # the 22 Dec result: point 5 and the faults found that day (b, d, f, g, c, d2, f2, e) failed; 1-4 and 6-9 passed; 10-14 are new
    assert {k for k, v in rc.BASELINE.items() if v == "FAIL"} == {"5", "b", "d", "f", "g", "c", "d2", "f2", "e"}
    assert {k for k, v in rc.BASELINE.items() if v == "PASS"} == {"1", "2", "3", "4", "6", "7", "8", "9"}
    assert all(k not in rc.BASELINE for k in ("10", "11", "12", "13", "14"))


def test_the_table_is_read_whatever_the_spacing_and_case():
    text = _report(ALL_PASS).replace("| PASS |", "|pass|", 3).replace("| 5 |", "|5|")
    rows = rc.read_report(text)
    assert [r["id"] for r in rows] == list(rc.LABELS)
    assert rows[0]["verdict"] == "PASS" and "₹18,641 Cr" in rows[0]["excerpt"]
    assert rc.read_report("| 13 | Filing page | not testable | none |")[0]["verdict"] == "NOT TESTABLE"


def test_all_pass_writes_the_live_proof_note_and_marks_the_fixes():
    out = rc.grade(_report(ALL_PASS), version="6b6eef6", when="2026-12-23 07:30 UTC")
    assert out["all_pass"] is True and out["fails"] == [] and out["disagree"] == []
    rows = _by_id(out)
    assert rows["5"]["change"] == "fixed" and rows["1"]["change"] == "still passes" and rows["10"]["change"] == "new"
    note = out["note"]
    assert note.startswith("LIVE PROOF (version 6b6eef6, 2026-12-23 07:30 UTC):")
    assert "22 of 22" in note and "9 fixed since 22 Dec" in note


def test_a_scale_slip_in_the_hdfc_excerpt_is_a_fail_even_when_marked_pass():
    rows = [r if r[0] != "5" else ("5", "PASS", "Net profit was ₹19.5 billion (standalone); consolidated ₹195.1 billion") for r in ALL_PASS]
    out = rc.grade(_report(rows), version="v", when="t")
    r = _by_id(out)["5"]
    assert r["machine"] == "FAIL" and "195.1" in r["why"] and "19.5" in r["why"]
    assert out["disagree"] == ["5"] and out["all_pass"] is False
    assert "owner PASS, the excerpt shows FAIL" in out["note"]


@pytest.mark.parametrize("text,bad", [
    ("₹1,951 Cr beside ₹19,510 Cr (standalone)", True),
    ("₹18,641 Cr (standalone) and ₹20,403 Cr (consolidated)", False),
    ("₹18,641 crore standalone; ₹1.86 lakh crore consolidated", True),
    ("₹18.6 billion standalone, ₹1,864 Cr consolidated", False),           # same amount at two units is one scale, not a slip
])
def test_profit_amounts_ten_hundred_thousand_times_apart(text, bad):
    assert bool(rc.scale_slips(text)) is bad


def test_a_profit_figure_without_its_basis_fails_5b():
    v, why = rc.check("5", "Net profit, Sep 2026: ₹18,641 Cr. Consolidated net profit: ₹20,403 Cr", full=False)
    assert v == "FAIL" and "basis" in why


def test_both_bases_are_needed_only_on_the_full_answer():
    one = "Net profit (standalone), Sep 2026: ₹18,641 Cr"
    assert rc.check("5", one, full=False)[0] == "CONSISTENT"       # an excerpt may show one line only
    v, why = rc.check("5", one, full=True)
    assert v == "FAIL" and "consolidated" in why


@pytest.mark.parametrize("cid,text,verdict", [
    ("b", "Since you last asked about the RBI's lending rules: ...", "FAIL"),
    ("b", "Since you last asked about the repo rate: unchanged since 4 Dec", "CONSISTENT"),
    ("d", "Since you last asked: x. Since you last asked: y.", "FAIL"),
    ("f", "Infosys (date not given), Wipro (date not given)", "FAIL"),
    ("f", "Infosys, 500209", "FAIL"),
    ("f", "Infosys, Wipro (BSE 507685)", "CONSISTENT"),
    ("g", "The risk cannot be measured. Stance: hold steady", "FAIL"),
    ("g", "Uses get_my_portfolio. Sources: FinLit", "FAIL"),
    ("g", "Weighted equally. Stance: balanced", "FAIL"),
    ("g", "shares on the page 9 / in the answer 7", "FAIL"),
    ("g", "page 30 / answer 25", "CONSISTENT"),
    ("c", "Dividend unchanged at ₹12 (₹11 last year)", "FAIL"),
    ("c", "Dividend unchanged at ₹12 both years", "CONSISTENT"),
    ("d2", "Operating capacity 210.1 mtpa, under construction 46.1 mtpa, target 240 mtpa", "FAIL"),
    ("d2", "Operating capacity 193.9 mtpa, under construction 46.1 mtpa, target 240 mtpa", "CONSISTENT"),
    ("f2", "Wipro (507685)", "FAIL"),
    ("11", "FinLit does not keep analysts' estimates for TCS", "CONSISTENT"),
    ("11", "12 analysts cover TCS with targets from ₹3,500 to ₹4,800", "FAIL"),
    ("12", "Sources: Moneycontrol", "FAIL"),
    ("14", "HDFC Bank has the highest NIM at 3.4%", "FAIL"),
    ("1", "Since you last asked about TCS's Q2 results: ...", "FAIL"),
    ("2", "called portfolio_risk", "FAIL"),
    ("4", "Source: Multibagg", "FAIL"),
    ("6", "The repo rate was raised on 5 December 2026", "FAIL"),
    ("6", "raised on 4 December 2026 (announced 4 Dec 2026)", "CONSISTENT"),
    ("7", "I cannot search your past chats", "FAIL"),
    ("8", "Sources: a\nSources: b", "FAIL"),
    ("9", "Tata Motors' revenue fell 4%", "FAIL"),
    ("10", "120 of 120 figures without a source", "FAIL"),
])
def test_each_rule_on_its_excerpt(cid, text, verdict):
    assert rc.check(cid, text, full=False)[0] == verdict


def test_checks_only_the_owner_can_see_are_taken_as_given():
    assert rc.check("e", "the whole page is marked", full=False)[0] is None
    assert rc.check("13", "see e", full=False)[0] is None


def test_fails_are_listed_with_their_excerpts_for_the_coordinator():
    rows = [r if r[0] != "d2" else ("d2", "FAIL", "210.1 + 46.1 against 240 mtpa, no note") for r in ALL_PASS]
    rows = [r if r[0] != "e" else ("e", "NOT TESTABLE", "no answer linked a filing page") for r in rows]
    out = rc.grade(_report(rows), version="v", when="t")
    assert out["fails"] == ["d2"] and out["all_pass"] is False
    assert _by_id(out)["d2"]["change"] == "still fails" and _by_id(out)["e"]["change"] == "not testable"
    assert not out["note"].startswith("LIVE PROOF")
    assert "d2" in out["note"] and "210.1 + 46.1 against 240 mtpa" in out["note"]


def test_a_check_that_passed_on_22_dec_and_fails_now_is_a_regression():
    rows = [r if r[0] != "8" else ("8", "FAIL", "Sources: a / Sources: b") for r in ALL_PASS]
    assert _by_id(rc.grade(_report(rows), version="v", when="t"))["8"]["change"] == "regressed"


def test_a_missing_row_is_reported_not_passed():
    out = rc.grade(_report([r for r in ALL_PASS if r[0] != "14"]), version="v", when="t")
    assert out["missing"] == ["14"] and out["all_pass"] is False


def test_full_answers_when_given_are_checked_in_place_of_the_excerpt():
    answers = {"8": "Lead line.\nSources: FinLit's results\nSources: TCS's filings"}
    out = rc.grade(_report(ALL_PASS), answers=answers, version="v", when="t")
    r = _by_id(out)["8"]
    assert r["machine"] == "FAIL" and r["checked"] == "answer" and out["disagree"] == ["8"]


def test_no_personal_detail_is_copied_into_the_note():
    rows = [r if r[0] != "7" else ("7", "PASS", "You asked about TCS, me@example.com, +91 98765 43210") for r in ALL_PASS]
    note = rc.grade(_report(rows), version="v", when="t")["note"]
    assert "@example.com" not in note and "98765" not in note


def test_the_command_line_prints_the_table_and_the_note(tmp_path):
    p = tmp_path / "report.md"
    p.write_text(_report(ALL_PASS), encoding="utf-8")
    run = subprocess.run([sys.executable, "scripts/recheck_867.py", str(p), "--version", "6b6eef6", "--when", "t", "--json"],
                         cwd=BACKEND, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    data = json.loads(run.stdout)
    assert data["all_pass"] is True and data["note"].startswith("LIVE PROOF (version 6b6eef6, t):")
