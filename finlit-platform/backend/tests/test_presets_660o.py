"""Task #660, part O (the Advanced stock screener rows of the 13 Dec UI/UX pack): whole sessions (09-s4), Top gainers named for what they hold (09-s31),
the figure a screen picks on under "This screen" (09-s10), Columns > Any figure (09-s11) and the move of a company that left (09-s27). Each fails before."""
from datetime import date, timedelta

from finlit.presets import api, engine, record
from finlit.presets.registry import BY_ID, REGISTRY_VERSION


def own(pid):
    return [(c["key"], c["label"], c["format"]) for c in engine._columns(BY_ID[pid]) if c.get("band") == "This screen"]


def test_sessions_are_whole_numbers():
    fmt = {c.key: c.format for p in BY_ID.values() for c in p.columns}
    assert fmt["days_since_high"] == "num0" and fmt["b2_age"] == "num0"      # the page writes num0 as "20", num1 as "20.0"


def test_top_gainers_say_what_they_hold_and_have_a_card_text():
    for w, words in (("day", "today"), ("week", "this week"), ("month", "this month")):
        p = BY_ID[f"gainers-{w}"]
        assert p.name == f"Joined {words}: gain since"
        assert p.card_text.startswith("Companies that joined a screen on this page") and "risen since" in p.card_text
    assert REGISTRY_VERSION >= 20


def test_each_screen_shows_the_figure_it_picks_on():
    assert ("pct_from_high", "From high", "pct_down") in own("at-52-week-high")
    assert ("pct_from_high", "From high", "pct_down") in own("quality-off-highs")
    assert {"pe", "pe_vs_median_5y"} <= {k for k, _, _ in own("value-with-quality")}
    assert {"volatility", "max_drawdown"} <= {k for k, _, _ in own("low-risk-compounders")}
    assert ("risk_why", "Why on it", "text") in own("higher-risk-list")
    std = [c["key"] for c in engine._columns(BY_ID["at-52-week-high"]) if c.get("band") == "Returns"]
    assert "pct_from_high" not in std          # shown once, under This screen


class _Fr:
    def __init__(self, z):
        self.z = z

    def get(self, i, k):
        return self.z.get(k)


def test_why_a_company_is_on_the_higher_risk_list():
    assert engine.risk_why(_Fr({"prism_risk": 31, "prism_final": 50, "pct_from_high": 44.4, "prism_lt_score": -60}), 0) == "Low Safety index · 44% below its high, long-term downtrend"
    assert engine.risk_why(_Fr({"prism_risk": 60, "prism_final": 30}), 0) == "Low Prism Fundamental score"
    assert engine.risk_why(_Fr({"prism_risk": 60, "prism_final": 50}), 0) is None


class _Table:
    def __init__(self):
        self.pos = {"AAA": 0, "BBB": 1}
        self.cols = {"roe": [18.25, float("nan")], "pe": [21.0, 9.5], "div_paying": [1.0, 0.0], "ev_ebitda": [8.0, 9.0]}


def test_any_figure_adds_a_column_and_the_rows_values_only_for_figures_the_plan_has():
    body = {"columns": [{"key": "name"}], "rows": [{"symbol": "AAA"}, {"symbol": "BBB"}, {"symbol": "ZZZ"}]}
    out = api.with_figures(body, _Table(), "roe,pe,roe,nope,div_paying", "gold")
    assert out["figures"] == ["roe", "pe", "div_paying"]
    cols = {c["key"]: c for c in out["columns"][1:]}
    assert cols["roe"]["band"] == "Your figures" and cols["roe"]["format"] == "pct" and cols["div_paying"]["format"] == "text"
    assert [r.get("roe") for r in out["rows"]] == [18.25, None, None]
    assert [r.get("div_paying") for r in out["rows"]] == ["Yes", "No", None]
    assert api.with_figures(body, _Table(), "", "gold") is body
    assert len(api.fig_keys(",".join(["roe", "pe", "pb", "roce", "div_paying", "market_cap", "price", "ret_1y", "ret_3m", "ret_6m"]), "gold")) == api.FIG_MAX


def test_a_figure_a_plan_does_not_have_is_left_out():
    from finlit.screener.catalog import BY_KEY, allowed
    locked = next(m.key for m in BY_KEY.values() if not allowed("basic", m.tier) and m.group not in ("model", "checks"))
    assert locked not in api.fig_keys(locked, "basic")


def test_a_company_that_left_after_one_close_moved_to_its_close_the_day_it_left_not_0():
    t = date.today()
    d1, d2, d3 = t - timedelta(days=3), t - timedelta(days=2), t - timedelta(days=1)
    sv = record.make([(d1, 1, 1), (d2, 1, 1), (d3, 1, 1)], [(d1, "AAA", 1, 100.0, "A"), (d2, "BBB", 1, 50.0, "B"), (d3, "BBB", 1, 55.0, "B")],
                     [("AAA", d2, 104.0, "its trend weakened")], {})
    left = [x for c in record.changes(sv, {}) for x in c["left"]]
    assert left == [{"symbol": "AAA", "added_on": d1.isoformat(), "lists_on": 1, "change_pct": 4.0, "reason": "its trend weakened"}]
    sv2 = record.make([(d1, 1, 1), (d2, 1, 1)], [(d1, "AAA", 1, 100.0, "A"), (d2, "BBB", 1, 50.0, "B")], [], {})
    assert [x["change_pct"] for c in record.changes(sv2, {}) for x in c["left"]] == [None]      # no close the day it left: nothing, never 0.0%


def test_a_prism_score_of_0_is_a_real_score_and_a_missing_one_never_reaches_the_higher_risk_list():
    """09-s34: the Prism model never turns missing inputs into 0 (a missing figure takes the group fill or 50 points; too little data gives NOT RATED
    with final null). So a stored 0 on a RATED or PROVISIONAL report is a computed score (loss rules give 0 points), kept as 0; a missing one is excluded."""
    from finlit import prism_screen
    z = [prism_screen.shape({"symbol": s, "final": f, "label": lab, "status": st, "generated_at": None, "card": {}})
         for s, f, lab, st in (("ZERO", 0, "POOR", "RATED"), ("PROV0", 0.0, "POOR", "PROVISIONAL"), ("NOTR", None, "NOT RATED", "NOT RATED"), ("ODD", 0, "POOR", "NOT RATED"))]
    assert [r["prism_final"] for r in z] == [0.0, 0.0, None, 0.0]       # 0 stays 0, never None; null stays None

    class Fr(engine.Frame):
        def __init__(self, pz):
            self.pz = pz
            self.t = type("T", (), {"n": len(pz)})()
    fr = Fr(z)
    assert [fr.has_prism(i) for i in range(4)] == [True, True, False, False]
    rule = [r for r in engine.prism_rules(fr, dict(BY_ID["higher-risk-list"].prism_filters)) if r.label == "Rated by Prism"][0]
    assert rule.ok == [True, True, False, False]


def test_worst_fall_reads_the_snapshot_stats_as_a_number():
    """09-s10: Low-risk compounders shows Worst fall (max_drawdown). The snapshot's stats keep it as {"pct", "date"} (pricestats.drawdown), which the
    screener read as None for every company; the column was always blank."""
    from finlit.analytics import pricestats
    from finlit.screener.compute import compute
    dates = [f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(60)]
    closes = [100.0 + i for i in range(30)] + [129.0 - 2 * i for i in range(30)]       # a high of 129, then down to 71: -45.0%
    stats = pricestats.build({"t": dates, "c": closes})
    assert isinstance(stats["drawdown"]["max"], dict)
    assert compute({"stats": stats})["max_drawdown"] == -45.0
    assert compute({"stats": {"drawdown": {"max": -12.5}}})["max_drawdown"] == -12.5      # an older stored number still reads
