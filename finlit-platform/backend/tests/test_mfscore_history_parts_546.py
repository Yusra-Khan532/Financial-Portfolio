"""Task #546 (the FinLit-MF-Report pack, section 02 "What changed"): the weekly history of the Mutual Fund Score carries each part's stored figure that
week (`pillarScores`) beside the unchanged words, so the report draws the four parts as dotted lines under the total. The history answer is Gold's (the
route returns the locked body below Gold before any point is built), so no figure leaks to a lower plan. A part with no stored figure stays None."""

from datetime import date

from finlit.mfscore import scorehist


def row(**kw):
    base = {"run_date": date(2026, 11, 29), "week": date(2026, 11, 23), "final": 58.94, "label": "Average", "status": "RATED",
            "perf": 42.04, "risk": 70, "cost": None, "quality": 59.96, "rank": 14, "rank_of": 36, "percentile": 63}
    base.update(kw)
    return base


def test_point_carries_each_part_figure_beside_its_word():
    p = scorehist.point(row())
    assert p["pillarScores"] == {"performance": 42.0, "risk": 70.0, "cost": None, "quality": 60.0}
    assert p["pillars"] == {"performance": "Weak", "risk": "Strong", "cost": "Not scored", "quality": "Fair"}   # the words other pages read stay as they were
    assert p["final"] == 58.9 and p["rank"] == 14 and p["rankOf"] == 36 and p["date"] == "2026-11-29"


def test_a_week_with_no_part_figures_never_gets_a_made_up_one():
    p = scorehist.point(row(perf=None, risk=None, cost=None, quality=None, final=None, label=None))
    assert p["pillarScores"] == {"performance": None, "risk": None, "cost": None, "quality": None}
    assert p["final"] is None
