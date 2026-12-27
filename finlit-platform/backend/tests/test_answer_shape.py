"""The qualitative answer shape (ask/answershape.py; the owner, 24 Dec 2026: answers that explain, not bare values). Render and parse agree,
a part with nothing held stands as a reason line, "What to watch" names a measure and a dated event and never a price or a trade, the
follow-ups are two or three plain questions that ask for no advice, and `problems` names every gap. Nothing answers with it yet."""
from __future__ import annotations

import pytest

from finlit.ask import answershape as A

LEAD = "Infosys's revenue grew 7.9% year on year in Q2 FY27, to ₹44,490 crore. [results filing, 16 Oct 2026, p.3]"
GOOD = A.Parts(
    lead=LEAD,
    meaning=["Revenue grew faster than in the quarter before, so the business sold more in this quarter than a year earlier."],
    context=["The median growth of the IT services companies FinLit holds was 5.1% in the same quarter. [FinLit KPI registry, Q2 FY27]",
             "Growth was 6.2% in Q1 FY27. [results filing, 17 Jul 2026, p.3]"],
    watch=["Revenue growth in the Q3 FY27 results, due on 15 Jan 2027."],
    followups=["How did Infosys's operating margin change in Q2 FY27?", "How does Infosys's revenue growth compare with TCS's?"],
)
Q = "How fast did Infosys's revenue grow last quarter?"


def test_render_writes_the_lead_and_numbered_sections():
    text = A.render(GOOD)
    assert text.split("\n") == [
        LEAD, "", "1. What it means", "- " + GOOD.meaning[0], "", "2. Context", "- " + GOOD.context[0], "- " + GOOD.context[1],
        "", "3. What to watch", "- " + GOOD.watch[0]]


def test_parse_reads_back_what_render_wrote():
    p = A.parse(A.render(GOOD), GOOD.followups)
    assert (p.lead, p.meaning, p.context, p.watch, p.followups, p.missing) == (
        GOOD.lead, GOOD.meaning, GOOD.context, GOOD.watch, GOOD.followups, {})


def test_parse_takes_the_house_heading_forms():
    text = f"{LEAD}\n\n**1. What it means**\n• A line.\n\n## 2. Context\n* A point. [FinLit KPI registry, Q2 FY27]"
    p = A.parse(text)
    assert p.meaning == ["A line."] and p.context == ["A point. [FinLit KPI registry, Q2 FY27]"] and p.watch == []


def test_parse_stops_at_another_numbered_section():
    text = f"{LEAD}\n\n1. Context\n- A point. [FinLit KPI registry]\n\n2. Sources\n- not a context point"
    assert A.parse(text).context == ["A point. [FinLit KPI registry]"]


def test_a_part_with_nothing_held_stands_as_one_reason_line():
    p = A.Parts(lead=LEAD, meaning=GOOD.meaning, missing={"context": "No earlier quarter is held to compare."})
    text = A.render(p)
    assert "2. Context\n- No earlier quarter is held to compare." in text and "What to watch" not in text
    back = A.parse(text)
    assert back.context == [] and back.missing == {"context": "No earlier quarter is held to compare."}
    assert back.as_dict() == {"meaning": GOOD.meaning, "context": [], "watch": [], "missing": {"context": "No earlier quarter is held to compare."}}


@pytest.mark.parametrize("parts,why", [
    (A.Parts(lead=""), "the lead"),
    (A.Parts(lead="two\nlines"), "the lead"),
    (A.Parts(lead=LEAD, meaning=["a", "b", "c"]), "at most 2"),
    (A.Parts(lead=LEAD, context=["a", "b", "c", "d"]), "at most 3"),
    (A.Parts(lead=LEAD, watch=["a", "b", "c"]), "at most 2"),
    (A.Parts(lead=LEAD, context=["a [x y z]"], missing={"context": "No earlier quarter."}), "not both"),
    (A.Parts(lead=LEAD, missing={"context": "Sadly the data is thin."}), "reason line"),
])
def test_render_refuses_a_writers_slip(parts, why):
    with pytest.raises(ValueError, match=why):
        A.render(parts)


def test_a_complete_answer_explains():
    assert A.problems(A.render(GOOD), GOOD.followups, Q) == []


def test_a_bare_value_does_not():
    got = A.problems(LEAD, [], Q)
    assert "no 'What it means'" in got and "no 'Context' (or its reason line)" in got and "0 follow-up questions (2 to 3)" in got


def test_the_lead_names_its_source_and_its_figures_date():
    assert "the lead line names no source" in A.problems("Revenue grew 7.9% in Q2 FY27.", GOOD.followups, Q)
    assert "the lead line's figure has no date" in A.problems("Revenue grew 7.9%. [results filing]", GOOD.followups, Q)
    # a definition carries no figure, so no date is asked of it
    assert not any("date" in x for x in A.problems("P/E is price divided by earnings per share. [FinLit Glossary: P/E]", [], ""))


@pytest.mark.parametrize("line,why", [
    ("Investors should buy the stock while growth lasts.", "reads like advice"),
    ("Revenue will rise again next quarter.", "forecasts"),
    ("Margins are expected to improve.", "forecasts"),
])
def test_what_it_means_describes_never_advises_or_forecasts(line, why):
    p = A.Parts(lead=LEAD, meaning=[line], context=GOOD.context, followups=GOOD.followups)
    assert any(why in x for x in A.problems(A.render(p), p.followups, Q)), line


def test_a_context_point_names_its_source():
    p = A.Parts(lead=LEAD, meaning=GOOD.meaning, context=["Peers grew 5.1%."], followups=GOOD.followups)
    assert any("names no source" in x for x in A.problems(A.render(p), p.followups, Q))


@pytest.mark.parametrize("line,why", [
    ("Watch whether the price breaks above ₹1,900 before 15 Jan 2027.", "trading words"),
    ("A good entry point may come after the Q3 FY27 results.", "trading words"),
    ("Support near 1,750 into the 15 Jan 2027 results.", "trading words"),
    ("Analysts' target price after 15 Jan 2027.", "reads like advice"),
    ("Accumulate before the Q3 FY27 results.", "trading words"),
    ("The stock could rally after the 15 Jan 2027 results.", "trading words"),
    ("Watch the price around 1,850 on 15 Jan 2027.", "a price figure"),
    ("Revenue growth in the coming quarters.", "no dated event"),
    ("You should hold through the 15 Jan 2027 results.", "reads like advice"),
])
def test_what_to_watch_is_strict(line, why):
    got = A.watch_problem(line)
    assert got and why in got, (line, got)


@pytest.mark.parametrize("line", [
    "Revenue growth in the Q3 FY27 results, due on 15 Jan 2027.",
    "The RBI's policy decision on 6 Feb 2027, which sets the repo rate banks borrow at.",
    "Debt levels in the FY27 annual report, filed by Jun 2027.",
    "Management's commentary on the Q3 FY27 earnings call on 15 Jan 2027.",
])
def test_a_measure_and_a_dated_event_pass(line):
    assert A.watch_problem(line) is None, line


@pytest.mark.parametrize("qs,why", [
    (["How did margins change in Q2 FY27?"], "1 follow-up questions"),
    (["a?", "b?", "c?", "d?"], "4 follow-up questions"),
    (["How did margins change in Q2 FY27", "How does it compare with TCS?"], "not a plain question"),
    ([Q, "How does it compare with TCS?"], "repeats a question"),
    (["How does it compare with TCS?", "How does it compare with TCS?"], "repeats a question"),
    (["Should I buy Infosys now?", "How does it compare with TCS?"], "asks for advice"),
    (["What is the target price of Infosys?", "How does it compare with TCS?"], "asks for advice"),
])
def test_follow_ups_are_two_or_three_plain_questions_that_ask_no_advice(qs, why):
    assert any(why in x for x in A.followup_problems(Q, qs)), (qs, A.followup_problems(Q, qs))


@pytest.mark.parametrize("q", ["Is the Nifty 50 expensive?", "Is Infosys cheap now?", "Is TCS a good company?", "Is HDFC Bank worth it?",
                               "Is Infosys safe?", "Which is the best IT company?", "Is TCS overvalued?", "Is it the right time for IT stocks?"])
def test_a_follow_up_never_invites_a_judgement(q):
    got = A.followup_problems(Q, [q, "How does it compare with TCS?"])
    assert any("invites a judgement" in x or "asks for advice" in x for x in got), (q, got)


def test_good_follow_ups_pass():
    assert A.followup_problems(Q, ["How is the Nifty 50 valued against its history?", "How did TCS's margin change in Q2 FY27?"]) == []
    assert A.followup_problems(Q, ["How did HDFC Bank's bad loans change in Q2 FY27?", "What is a good-and-services tax credit?"]) == []
    assert A.followup_problems(Q, GOOD.followups) == []
    assert A.followup_problems(Q, GOOD.followups + ["What does operating margin mean?"]) == []


def test_nothing_answers_with_it_yet():
    """The graders read it (P2, report-only) and the cards use it only with ASK_EXPLAIN on (P3); the composer's follow-ups use its judgement
    rule (B7, 24 Dec 2026: the same rule the graders apply to them); nothing else does."""
    import pathlib
    root = pathlib.Path(A.__file__).resolve().parent
    users = sorted(f.name for f in root.rglob("*.py") if f.name != "answershape.py" and "answershape" in f.read_text(encoding="utf-8"))
    SINCE = {"sectorcard.py": "B3, 26 Dec 2026: the house shape with ASK_EXPLAIN on, the plain card form with it off",
             "pricemoves.py": "B3, 26 Dec 2026 (#2708): the house shape with the switch on and off; nothing answered these questions before",
             "pledgecard.py": "B3, 26 Dec 2026 (#2701): the house shape with the switch on and off; nothing answered these questions before",
             "debtcard.py": "B3, 26 Dec 2026 (#2704): the house shape with the switch on and off; nothing answered these questions before"}
    assert set(SINCE) <= set(users)                       # a name that no longer uses the shape leaves the register
    users = [u for u in users if u not in SINCE]
    assert users == ["cards.py", "check.py", "companyexplain.py", "explain.py", "explainsgrade.py", "groupresults.py", "ipocards.py", "kpicards.py",
                     "resultscard.py", "shapedcards.py", "smoke.py"]       # companyexplain.py (B7, 25 Dec 2026): the company explainer card renders in the house shape



# The coordinator's ruling (24 Dec 2026, from WRITER's finding in #2620 via B7): a "Source(s):" line is the answer's close or a table's source, never
# a point of a part. parse() filed a trailing "Sources: ..." line after the last part into that part (What to watch), and watch_problem then
# flagged it for "no dated event". A "Source(s):" line is now never filed; a bare "Sources:" heading takes the list of points under it with it; a
# point after a table's source line inside a part stays in that part.
WATCHED = ("TCS's Q2 FY27 revenue was ₹65,799 Cr, up 6.1% [results filing, 9 Oct 2026].\n\n1. What it means\n- Revenue grew while the margin "
           "slipped [FinLit Learn: IT services].\n\n2. What to watch\n- The operating margin in the Q3 FY27 results, due on 9 Jan 2027 "
           "[NSE results calendar].")


def test_a_trailing_sources_line_is_never_a_point_of_the_last_part():
    p = A.parse(WATCHED + "\nSources: TCS results filing, 9 Oct 2026; NSE results calendar.")
    assert p.watch == ["The operating margin in the Q3 FY27 results, due on 9 Jan 2027 [NSE results calendar]."]
    assert A.watch_problem(p.watch[0]) is None
    assert A.parse(WATCHED + "\n**Sources:** TCS results filing, 9 Oct 2026.").watch == p.watch           # the bold form too
    assert A.parse(WATCHED + "\n\nSource: FinLit company report.").watch == p.watch


def test_a_sources_heading_takes_its_list_with_it():
    p = A.parse(WATCHED + "\n\nSources:\n- TCS results filing, 9 Oct 2026\n- NSE results calendar")
    assert p.watch == ["The operating margin in the Q3 FY27 results, due on 9 Jan 2027 [NSE results calendar]."]


def test_a_point_after_a_tables_source_line_stays_in_its_part():
    text = ("HDFC Bank's margin was lower than ICICI Bank's in Q2 FY27 [results filings, Oct 2026].\n\n1. Context\n| | HDFC Bank | ICICI Bank |\n"
            "|---|---|---|\n| NIM | 3.4% | 4.3% |\nSource: the banks' results filings, Oct 2026.\n- Both margins moved less than 0.2 points from Q1 FY27 "
            "[results filings, Oct 2026].")
    p = A.parse(text)
    assert p.context[-1].startswith("Both margins moved less than 0.2 points") and not any(c.startswith("Source") for c in p.context)


def test_a_sources_line_in_the_lead_is_no_lead_point():
    p = A.parse("ICICI Bank had the higher margin [results filings, Oct 2026].\n- NIM 4.3% against 3.4%\nSources:\n- results filings, Oct 2026")
    assert p.lead_points == ["NIM 4.3% against 3.4%"]
