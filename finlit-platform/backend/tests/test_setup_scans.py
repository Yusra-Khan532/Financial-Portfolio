"""The Setups screens (task #37): the nightly price fields, the rule language's missing(), the rank direction, and the six cards."""
from finlit.presets import expr
from finlit.presets.engine import rank_scores_of
from finlit.presets.registry import BY_ID, DISCLAIMER, GROUPS, PRESETS
from finlit.screener import catalog
from finlit.screener.price_fields import FIELDS, price_fields


def _series():
    """A rise to 100, a 60-session base under it, a breakout on 3x volume 7 sessions ago, then a pullback towards the old high."""
    rise = [60 + 40 * i / 179 for i in range(180)]
    base = [97 + (i % 5) * 0.5 for i in range(60)]
    brk = [101, 104, 106, 107, 105, 103, 102, 101.5]
    c = rise + base + brk
    v = [1e6] * (len(rise) + len(base)) + [3e6, 2e6, 1.4e6, 1.2e6, 8e5, 7e5, 7e5, 6e5]
    return [x * 1.01 for x in c], [x * 0.99 for x in c], c, v


def test_price_fields_find_the_breakout_and_the_pullback():
    h, l, c, v = _series()
    f = price_fields(h, l, c, v)
    assert set(f) == set(FIELDS)
    assert f["breakout_age"] == 7 and f["breakout_level"] == 100.0 and f["days_since_high"] == 4
    assert f["b2_age"] == 7 and f["b2_level"] == 100.0 and f["b2_pullback"] > 0 and f["b2_vol_x"] > 2.5 and f["range_4d"] > 0 and f["turnover20_cr"] > 0
    assert all(f[k] in (0.0, 1.0) for k in ("ema9_above4", "ema9_near4", "ema9_touch4"))
    assert f["breakout_vol_ratio"] > 2.5 and 0 < f["vs_breakout"] < 4 and f["ema_stack"] == 1.0
    assert f["vs_ema20"] is not None and f["range_10d"] > 0 and f["vol_ratio_5_50"] < 1


def test_price_fields_say_nothing_on_a_short_or_gappy_history():
    h, l, c, v = _series()
    assert all(x is None for x in price_fields(h[:40], l[:40], c[:40], v[:40]).values())
    c2 = list(c)
    c2[100] = None
    assert price_fields(h, l, c2, v)["breakout_age"] == 7          # a missing close is skipped, not guessed
    flat = price_fields([10.0] * 100, [10.0] * 100, [10.0] * 100, [1.0] * 100)
    assert flat["breakout_age"] is None and flat["breakout_level"] is None   # nothing broke out


def test_new_fields_are_in_the_catalog_with_plain_wording():
    keys = {m.key: m for m in catalog.CATALOG}
    for k in FIELDS:
        if k == "ema9_cons":
            continue
        assert k in keys and keys[k].group == "trading", k
        assert not any(w in keys[k].say.lower() for w in ("buy", "sell", "best", "target")), k


def test_missing_in_the_rule_language_is_never_unknown():
    get = {"breakout_age": None, "days_since_high": 20.0}.get
    assert expr.passes("missing(breakout_age) = 1", get)
    assert not expr.passes("missing(days_since_high) = 1", get)
    assert expr.passes("missing(days_since_high) = 0 and days_since_high >= 15", get)
    assert "breakout_age" in expr.fields_in(expr.parse("missing(breakout_age) = 1"))


def test_a_term_with_a_minus_ranks_the_lower_figure_higher():
    class T:
        n = 4
        cap = ["Large"] * 4
    class Fr:
        t = T()
        vals = {"d": [1.0, 2.0, 3.0, 4.0]}
        def get(self, i, name):
            return self.vals[name][i]
    s = rank_scores_of(Fr(), [("-d", 1.0)], lambda i: True)
    assert s[0] > s[1] > s[2] > s[3]
    up = rank_scores_of(Fr(), [("d", 1.0)], lambda i: True)
    assert up[3] > up[0]


def test_the_setups_cards_exist_and_describe_never_advise():
    assert ("setups", "Setups") in GROUPS               # task #243 (screeners pack v4, L14): the tab holding the three setups reads "Setups" (was "New highs")
    ids = [p.id for p in PRESETS if p.group == "setups"]
    assert ids == ["setup-pre-breakout", "setup-breakout-pullback", "setup-ema9-consolidation"]          # task #283: the Basic copies, on the retired FinLit IQ, are gone
    for i in ids:
        p = BY_ID[i]
        text = " ".join([p.name, p.card_text, *p.how_it_works]).lower()
        assert not any(w in text for w in ("buy", "sell", "multibagger", "top pick", "best")), i
        assert p.kind == "rules", i
        assert p.limit == 25 and p.rank_score, i
        for rule, _ in p.derived:
            expr.parse(rule)               # every rule reads
    assert "basic-setup-ema9-consolidation" not in BY_ID and BY_ID["setup-ema9-consolidation"].tab == "advanced"


def test_no_breakout_setup_or_entry_in_anything_a_reader_sees_on_the_screeners():
    """Task #64, 14 Nov N-12: the nine filters are renamed as in the mock-up; the keys (breakout_age and so on) can stay. Task #243 (pack L14) names the
    group itself "Setups"; "breakout" and "entry" stay out of everything a reader sees, and no screen, card or rule says "setup"."""
    import re
    from finlit.screener.catalog import CATALOG as METRICS
    from finlit.presets.registry import _PLAIN
    plain_for = _PLAIN.get
    banned = re.compile(r"\b(breakout|breakouts|setup|setups|entry)\b", re.I)
    for _, label in GROUPS:
        assert not banned.search(label) or label == "Setups", label
    for p in PRESETS:
        words = [p.name, p.card_text, *p.how_it_works, *(c.label for c in p.columns), *(t for _, t in p.derived)]
        words += [x for x in (plain_for(p.id) or {}).get("how", [])] + [(plain_for(p.id) or {}).get("text") or ""]
        if p.group == "sectors":       # task #243 (pack v4) names "Setups with the sector behind them": "Setups" there is the group's own name (L14), capitalised
            words = [(w or "").replace("Setups", "") for w in words]
        if p.group == "combined":      # task #659: the All-rounders pack's own words, kept exactly: the name "Strong results with a setup", "a setup or chart pattern" (cards), "Setup or pattern" (its
            # column) and the Setups group's name; nothing else of these screens may say it
            words = [(w or "").replace("Strong results with a setup", "").replace("a setup or chart pattern", "").replace("Setup or pattern", "").replace("Setups", "") for w in words]
        for w in words:
            assert not banned.search(w or ""), (p.id, w)
    names = {m.key: m.label for m in METRICS}
    assert names["breakout_age"] == "Sessions since it last closed above its range" and names["breakout_level"] == "Top of the range it closed above"
    assert names["vs_breakout"] == "Price against that range top" and names["breakout_vol_ratio"] == "Volume on the day it closed above its range"
    assert names["b2_age"] == "Sessions since a recent close above its range" and names["b2_level"] == "Range top it closed above, recent 25 sessions"
    assert names["b2_vs_level"] == "Price against that recent range top" and names["b2_pullback"] == "Below the highest close since then"
    assert names["b2_vol_x"] == "Volume on that day, recent 25 sessions"
    for m in METRICS:
        assert not banned.search(m.label) and not banned.search(m.say or ""), m.key


# ---- the cards run through the real engine
from datetime import date
import json

import pytest

from finlit.presets import engine
from finlit.screener.data import Table


def _row(sym, **m):
    m.setdefault("market_cap", 5000)
    return {"symbol": sym, "name": sym.title(), "sector": "S", "industry": "Pharmaceuticals", "band": "mixed", "metrics": json.dumps(m)}


def _pz(**over):
    z = {"prism_final": 70, "prism_status": "RATED", "prism_label": "HEALTHY", "prism_fundamental": 70, "prism_valuation": 60, "prism_quality": 75, "prism_risk": 70,
         "prism_st_score": 25, "prism_lt_score": 30, "prism_st": "Positive", "prism_lt": "Positive", "sh_adr20": 2.0}
    z.update(over)
    return z


def _frame(rows, prism):
    return engine.Frame(Table(rows, {}, {}, None), prism, date(2026, 10, 30), None, None, None)


PRE = dict(ret_1y=30, vs_ema50=4, vs_ema200=9, pct_from_high=5, days_since_high=20, range_10d=5, atr_ratio=0.7, rsi14=55, market_cap=5000)
PULL = dict(b2_vol_x=2.0, ret_1y=30, vs_ema50=3, vs_ema200=8, b2_age=8, b2_pullback=6, b2_vs_level=1, vs_ema20=-1, rsi14=50, market_cap=5000)
EMA9 = dict(turnover20_cr=5.0, ret_1y=30, vs_ema50=6, ema_stack=1, ema9_above4=1, vs_ema9=1.5, ema9_near4=1, ema9_touch4=1, range_4d=3, rsi14=60, market_cap=5000,
            pct_from_high=5, ret_6m=10)       # task #659 (owner's decision, 18 Dec): near the high, six-month return above zero


def _ids(body):
    return [r["symbol"] for r in body["rows"]]


@pytest.mark.parametrize("card,base,fails", [
    ("setup-pre-breakout", PRE, [dict(pct_from_high=9), dict(days_since_high=10), dict(range_10d=11), dict(atr_ratio=1.2), dict(rsi14=70), dict(market_cap=500), dict(vs_ema200=3), dict(ret_1y=None)]),
    ("setup-breakout-pullback", PULL, [dict(b2_age=2), dict(b2_age=26), dict(b2_vol_x=1.2), dict(b2_pullback=1), dict(b2_pullback=13), dict(b2_vs_level=7), dict(b2_vs_level=-4), dict(vs_ema20=-6),
                                       dict(vs_ema50=-1), dict(rsi14=70), dict(market_cap=500)]),
    ("setup-ema9-consolidation", EMA9, [dict(ema_stack=0), dict(turnover20_cr=0.5), dict(ema9_above4=0), dict(vs_ema9=3.5), dict(ema9_near4=0), dict(ema9_touch4=0), dict(range_4d=7), dict(vs_ema50=-1),
                                        dict(market_cap=500), dict(pct_from_high=16), dict(ret_6m=-1), dict(range_4d=4.5)]),
])
def test_setup_cards_keep_a_company_that_meets_every_rule_and_drop_one_that_misses_any(card, base, fails):
    syms = ["OK", "BAD", "F0", "F1", "F2"]
    for i, bad in enumerate(fails):
        rows = [_row("OK", **base), _row("BAD", **{**base, **bad})] + [_row(f"F{j}", **{**base, "pct_from_high": 3 + j}) for j in range(3)]
        body = engine.run(_frame(rows, {s: _pz() for s in syms}), BY_ID[card])
        assert "OK" in _ids(body), (card, bad)
        assert "BAD" not in _ids(body), (card, bad)
    assert body["count"] >= 1 and all("rank_score" not in r or r["rank_score"] is not None for r in body["rows"])


def test_a_company_without_the_new_price_fields_is_left_out_not_guessed():
    rows = [_row("NEW", **PRE), _row("OLD", vs_ema50=4, vs_ema200=9, pct_from_high=5, rsi14=55, ret_1y=30)]
    body = engine.run(_frame(rows, {"NEW": _pz(), "OLD": _pz()}), BY_ID["setup-pre-breakout"])
    assert _ids(body) == ["NEW"]


def test_advanced_setup_cards_need_a_prism_rating_and_the_long_term_view():
    rows = [_row("OK", **PRE), _row("UNRATED", **PRE), _row("WEAKLT", **PRE)]
    prism = {"OK": _pz(), "WEAKLT": _pz(prism_lt_score=10), "UNRATED": _pz(prism_status="NOT RATED", prism_final=None)}
    body = engine.run(_frame(rows, prism), BY_ID["setup-pre-breakout"])
    assert _ids(body) == ["OK"]
    pull = [_row("OK", **PULL), _row("WEAKLT", **PULL)]
    body = engine.run(_frame(pull, {"OK": _pz(), "WEAKLT": _pz(prism_lt_score=0)}), BY_ID["setup-breakout-pullback"])
    assert _ids(body) == ["OK"]


def test_the_closer_to_the_level_ranks_first():
    rows = [_row("NEAR", **{**PULL, "b2_vs_level": 0.2}), _row("FAR", **{**PULL, "b2_vs_level": 5.5}), _row("MID", **{**PULL, "b2_vs_level": 2})]
    body = engine.run(_frame(rows, {s: _pz() for s in ("NEAR", "FAR", "MID")}), BY_ID["setup-breakout-pullback"])
    assert _ids(body)[0] == "NEAR" and _ids(body)[-1] == "FAR"


def test_rating_upgrades_lists_a_band_up_or_an_eight_point_rise_and_says_how_long_the_history_is():
    from finlit.presets.service import band_of
    assert [band_of(x) for x in (80, 79.9, 65, 50, 35, 34.9)] == [4, 3, 3, 2, 1, 0]
    rows = [_row(s, market_cap=5000) for s in ("UP", "RISE", "FLAT", "DOWN", "NEW")]
    pz = {"UP": _pz(prism_rise_30d=4, prism_band_up=1), "RISE": _pz(prism_rise_30d=9, prism_band_up=0), "FLAT": _pz(prism_rise_30d=2, prism_band_up=0),
          "DOWN": _pz(prism_rise_30d=-6, prism_band_up=0), "NEW": _pz()}
    fr = _frame(rows, pz)
    fr.history_days = 12
    body = engine.run(fr, BY_ID["rating-upgrades"])
    assert _ids(body) == ["RISE", "UP"]                       # ranked by the size of the rise; no history means left out
    assert any("12 days" in n for n in body["notes"])
    assert "4 companies have an earlier score of the same scoring version to compare with; 4 of them have a different score now." in body["notes"]
    still = _frame(rows, {"UP": _pz(prism_rise_30d=0, prism_band_up=0), "RISE": _pz(prism_rise_30d=1.5, prism_band_up=0), **{s: _pz() for s in ("FLAT", "DOWN", "NEW")}})
    empty = engine.run(still, BY_ID["rating-upgrades"])          # task #659: a list of 0 says whether anything was compared
    assert _ids(empty) == [] and "2 companies have an earlier score of the same scoring version to compare with; 1 of them has a different score now." in empty["notes"]
    fr.history_days = 30
    assert any("last 30 days" in n for n in engine.run(fr, BY_ID["rating-upgrades"])["notes"])
