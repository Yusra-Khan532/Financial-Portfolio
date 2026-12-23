"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B1): with no model, "which sectors turned / shifted / moved into strength"
reads FinLit's Sector Pulse history with NSDL's FPI flows by sector (task #562's get_sector_history) and answers from it: T1 and N3 of the
head-to-head got "not held" because only the model's tool read them. Same fake routes as test_ask_sector_turns."""
from __future__ import annotations

from datetime import date

from test_ask_sector_turns import ADVICE, gold

from finlit.ask import ladder, sector_turns

T1 = "Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the move FII- or DII-led?"
N3 = "Which sectors moved into confirmed strength on Sector Pulse in the last week, and on what date did each change?"


def test_the_read_a_question_asks():
    assert ladder.turns_ask(T1) == {"month": "2026-11"}
    assert ladder.turns_ask(N3, today=date(2026, 12, 4)) == {"start": "2026-11-27", "confirmed": "yes"}
    assert ladder.turns_ask("Which industries turned in the last four weeks?", today=date(2026, 12, 4)) == {"show": "industries",
                                                                                                          "start": "2026-11-06"}
    for q in ("What is the P/E of the IT sector?", "Which sectors have the most debt?", "How did HDFC Bank's margin turn out?",
              "Did the cement industry turn profitable this year?", "Which sectors turned loss-making in Q2?", "How is the steel industry turning?"):
        assert ladder.turns_ask(q) is None, q


async def test_t1_each_shift_with_its_day_the_fpi_flow_and_the_dii_gap():
    out = await sector_turns.get_sector_history(gold(), {"month": "2026-11"})
    lines = ladder.turns_lines(out)
    t = "\n".join(lines)
    assert lines[0].startswith("FinLit's Sector Pulse history, 1 Nov 2026 to 30 Nov 2026 (week closes: 30 Oct 2026 (baseline")
    assert "- Power: Neutral to Confirmed on 4 Nov 2026; FPIs' net investment in the sector, NSDL 1–15 Nov 2026: ₹1,200 Cr (0.48% of their " \
           "holdings), so FII-led." in lines
    hc = next(x for x in lines if x.startswith("- Healthcare:"))
    assert "Washout to Thrust C on 17 Nov 2026, from weak (last Washout or Fading reading 16 Nov 2026); Confirmed at the window's end" in hc
    assert "had not posted" in hc and "(the fortnight before, 1–15 Nov 2026: −₹850 Cr)" in hc
    assert "- From weak to broad strength: Healthcare." in lines and "Realty" not in t        # Realty turned in October
    assert "DII flows by sector are not published" in t and "Market-wide, 1–15 Nov 2026" in t and "No reading for the week of 9 Nov 2026" in t
    assert t.splitlines()[-1].startswith("Source: FinLit's Sector Pulse history") and not ADVICE.search(t.replace("net buyers", ""))


async def test_n3_confirmed_alone_and_a_window_with_none_says_so():
    out = await sector_turns.get_sector_history(gold(), {"month": "2026-11"})
    lines = ladder.turns_lines(out, confirmed=True)
    assert [x.split(":")[0] for x in lines if x.startswith("- ") and " on " in x] == ["- Power", "- Healthcare"]
    out = await sector_turns.get_sector_history(gold(), {"start": "2026-12-01", "end": "2026-12-04"})
    assert "- None of the sectors moved into Confirmed (most stocks trending up together) in this window." in ladder.turns_lines(out, True)


async def test_t1_with_no_model_is_answered_first_from_the_history():
    got = await ladder.no_model(gold(), T1, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"]
    assert "FinLit's Sector Pulse history, 1 Nov 2026 to 30 Nov 2026" in got["text"] and "- Power: Neutral to Confirmed on 4 Nov 2026" in got["text"]
    assert "DII flows by sector are not published" in got["text"]
