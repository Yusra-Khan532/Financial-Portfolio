"""Task #659, the owner's decision of 18 Dec 2026: Consolidating above the 9 EMA keeps its rules and adds three: within 15% of the 52-week high, a six-month
return above zero, and a four-session range no wider than twice the 20-day average daily range (adr20). HINDPETRO (23% under its high on 17 Dec) drops out."""
from datetime import date

from finlit.presets import engine, service
from finlit.presets.registry import BY_ID, E9_TIGHTER
from finlit.screener.data import Table
from test_presets_659 import _pz, _row, syms

DAY = date(2026, 12, 17)
BASE = dict(ret_1y=20, vs_ema50=4, ema_stack=1, ema9_above4=1, vs_ema9=1.5, ema9_near4=1, ema9_touch4=1, range_4d=3.0, turnover20_cr=5,
            pct_from_high=6, ret_6m=12)


def _frame(rows, adr=2.0):
    pz = {r["symbol"]: _pz(70) for r in rows}
    for z in pz.values():
        z["sh_adr20"] = adr
    return engine.Frame(Table(rows, {}, {}, None), pz, DAY)


def test_the_three_rules_are_added_and_worded():
    p = BY_ID["setup-ema9-consolidation"]
    exprs = [e for e, _ in p.derived]
    assert all(e in exprs for e, _ in E9_TIGHTER) and "range_4d <= 6" in exprs
    assert any("15% of the 52-week high" in h for h in p.how_it_works)


def test_hindpetro_drops_out_and_the_others_by_their_own_rule():
    rows = [_row("KEEP", **BASE), _row("HINDPETRO", **{**BASE, "pct_from_high": 23}), _row("FALLING", **{**BASE, "ret_6m": -4}),
            _row("JUMPY", **{**BASE, "range_4d": 4.5}), _row("EDGE", **{**BASE, "pct_from_high": 15, "range_4d": 4.0})]
    fr = _frame(rows)
    assert sorted(syms(engine.run(fr, BY_ID["setup-ema9-consolidation"]))) == ["EDGE", "KEEP"]
    c = service.ema9_counts(fr)
    assert c["before"] == 5 and c["after"] == 2 and c["dropped"] == ["FALLING", "HINDPETRO", "JUMPY"]


def test_no_usual_range_is_never_guessed():
    rows = [_row("A", **BASE)]
    fr = _frame(rows, adr=None)
    assert syms(engine.run(fr, BY_ID["setup-ema9-consolidation"])) == []
