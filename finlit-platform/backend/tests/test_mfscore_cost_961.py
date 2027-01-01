"""Task #961, fix 7: with everything else equal a lower expense ratio never gives a lower Cost score, and a weak Cost part says why, per fund."""

from __future__ import annotations

import itertools
import re
from datetime import timedelta

import pytest

from finlit.mfscore import job
from finlit.mfscore.engine import score_universe
from finlit.mfscore.reasons import cost_note
from finlit.mfscore.scorehist import part_word
from finlit.mfscore.sheets import WEIGHTS
from mfscore_synth import END, fund

RUN = END + timedelta(days=2)
PPFAS = ("10% of the units may be redeemed without any exit load from the date of allotment. Any redemption or switch-out in excess of the limit shall be "
         "subject to the following exit load: 2.00% if redeemed within 365 days; 1.00% if redeemed after 365 days but on or before 730 days; Nil after 730 days.")
TERS = [0.01, 0.05, 0.1, 0.2, 0.35, 0.5, 0.68, 0.8, 0.96, 1.1, 1.29, 1.6, 2.0, 2.4, 3.0]


def _universe(group, plan, ter, age=10, load="Nil", fresh=10, r3y=12.0):
    out = []
    for i in range(10):
        f = fund(f"p{i}", group, "x", plan=plan, seed=50 + i)
        f.ter, f.ter_date, f.exit_text, f.r3y = 0.9 + i / 50, RUN - timedelta(days=fresh), "Nil", 12.0
        out.append(f)
    t = fund("t", group, "x", plan=plan, seed=5)
    t.ter, t.ter_date, t.exit_text, t.r3y = ter, None if ter is None else RUN - timedelta(days=age), load, r3y
    return [t] + out


def _score(*a, **kw):
    s = score_universe(_universe(*a, **kw), RUN, rank=False)[0]
    return s.pillars["cost"], job.breakdown(s)["metrics"]


@pytest.mark.parametrize("group", sorted(WEIGHTS))
@pytest.mark.parametrize("plan", ["Direct", "Regular"])
def test_a_lower_expense_ratio_never_gives_a_lower_cost_score(group, plan):
    for load, r3y in itertools.product(("Nil", PPFAS), (12.0, -2.0)):
        got = [_score(group, plan, t, load=load, r3y=r3y)[0] for t in TERS]
        assert all(a >= b - 1e-9 for a, b in zip(got, got[1:])), (group, plan, got)


def test_the_last_filed_ratio_still_counts_when_amfis_file_is_late():
    """The fault of 27 Dec 2026: on the same filed figures, a file passing 45 days old took the yearly cost out of the score."""
    fresh, late = _score("EQ-BROAD", "Direct", 0.68, load=PPFAS), _score("EQ-BROAD", "Direct", 0.68, age=54, fresh=54, load=PPFAS)
    assert late[0] == pytest.approx(fresh[0]) and part_word(late[0]) != "Weak"
    assert {m["state"] for m in late[1] if m["id"].startswith("TER_")} == {"A"}


def test_every_weak_cost_part_says_why_and_no_other_does():
    seen = set()
    for group, plan, ter, age, load, r3y in itertools.product(sorted(WEIGHTS), ("Direct", "Regular"), (None, 0.3, 0.8, 1.2, 2.6), (10, 400), ("Nil", PPFAS, None), (12.0, -2.0)):
        pts, ms = _score(group, plan, ter, age=age, load=load, r3y=r3y)
        note = cost_note(ms, pts, plan)
        assert (note is not None) == (part_word(pts) == "Weak"), (group, plan, ter, age, load, pts, note)
        if note:
            seen.add(note)
            assert not re.search(r"weight|points|out of 100|score|None|nan|\b(buy|sell|should|avoid|hold)\b", note.replace("when the score was worked out", "").replace("if sold", "")), note
    assert len(seen) > 10   # each fund's own figures and cause, not one sentence reused


def _m(mid, **kw):
    return {"id": mid, "pillar": "cost", "state": "A", "weight": 1.0, "points": 0.0, **kw}


def test_the_reason_is_the_funds_own():
    load = _m("EXIT_LOAD", own=2.0, peer=730.0, weight=5.0, points=10.0)
    cheap = [_m("TER_VS_PEER", own=0.86, peer=0.96, points=67.0), _m("TER_ABS", own=0.86, points=49.0), load]
    assert cost_note(cheap, 40.0, "Direct") == ("The yearly cost of 0.86% is below the median of similar Direct plans (0.96%). "
                                                "The exit load (up to 2% if sold within 2 years) pulls this part down.")
    assert cost_note(cheap, 55.0, "Direct") is None and cost_note(cheap, None, "Direct") is None
    stale = [_m("TER_VS_PEER", state="F", why="ter_stale", own=None, peer=None), _m("TER_ABS", state="F", why="ter_stale", own=None), load]
    assert cost_note(stale, 35.1, "Direct").startswith("The yearly cost is not counted, because the expense ratio on file was too old to use when the score was worked out. The exit load")
    dear = [_m("TER_VS_PEER", own=2.1, peer=1.5), _m("TER_ABS", own=2.1)]
    assert cost_note(dear, 5.0, "Regular").startswith("The yearly cost of 2.10% is above the median of similar Regular plans (1.50%).")
