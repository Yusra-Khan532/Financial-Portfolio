"""Task #812 (18 Dec 2026): wrong returns from unadjusted splits. JSW Dulux's 1-year return read -91.9%: FinEdge's daily history falls 10 to 1 on
16 Apr 2026, its split's record date is 22 Oct 2026 and FinEdge sent the split with no ratio. A return is never worked out across a one-day break
in the price series that no split or bonus explains: it is blank, with the reason in plain words. A break that a split or bonus of matching size
explains (dated within 10 days) is corrected by its factor."""

from datetime import date, timedelta

from finlit.analytics import returns


def _series(days, before, after, cut):
    start = date(2025, 12, 17)
    t = [(start + timedelta(days=i)).isoformat() for i in range(days)]
    c = [before if i < cut else after for i in range(days)]
    return {"t": t, "c": c}


def _r(rows, period):
    return next(r for r in rows if r["period"] == period)


def test_a_return_across_a_break_nothing_explains_is_blank_with_its_reason():
    h = _series(366, 2975.70, 295.88, 120)                                 # JSW Dulux: the series falls 10 to 1, the split is dated months later
    acts = [{"date": "2026-10-22", "type": "split", "ratio": None}]
    rows = returns.trailing_returns(h, acts)
    one = _r(rows, "1Y")
    assert one["price"] is None and one["total"] is None
    assert "no split or bonus on record matches it" in one["why"] and "2,975.70" in one["why"] and "295.88" in one["why"]
    assert _r(rows, "1M")["price"] == 0.0                                  # a period after the break is unaffected
    assert not any(r["period"] == "Since listing" for r in rows)            # and no "since listing" figure is made across it


def test_a_break_a_matching_split_explains_is_corrected_by_its_factor():
    h = _series(366, 3000.0, 330.0, 120)
    cut_day = (date(2025, 12, 17) + timedelta(days=120)).isoformat()
    rows = returns.trailing_returns(h, [{"date": cut_day, "type": "split", "ratio": "10:1"}])
    assert _r(rows, "1Y")["price"] == 10.0                                  # 3,000 before a 10-for-1 split is 300; 330 is +10%
    rows = returns.trailing_returns(h, [{"date": cut_day, "type": "split", "ratio": "2:1"}])
    assert _r(rows, "1Y")["price"] is None                                  # a split of another size does not explain a 10-to-1 fall


def test_a_bonus_factor_counts_the_new_shares():
    assert returns._factor({"type": "bonus", "ratio": "1:1"}) == 2.0 and returns._factor({"type": "split", "ratio": "1:5"}) == 5.0
    assert returns._factor({"type": "split", "ratio": None}) is None


def test_an_ordinary_series_is_unchanged():
    h = _series(366, 100.0, 120.0, 200)
    assert _r(returns.trailing_returns(h, []), "1Y")["price"] == 20.0 and returns.breaks([date(2026, 1, 1)], [1.0], []) == []


def test_a_run_of_daily_lower_limit_falls_is_a_real_fall_not_a_split():
    """Task #789 (Indo Thai Securities, 18 Dec 2026): its -93.6% was a real fall, day after day at the lower price limit, not a split. No single
    day halves the price, so there is no break to explain: the return is shown as it is, with no "Not shown" reason and no split factor applied."""
    start = date(2025, 12, 17)
    days = 366
    fall_from, falls = 300, 26                               # 26 sessions in a row at a 10% lower limit: 0.9 ** 26 = 0.0646, about -93.5%
    c = [1000.0 * (0.9 ** min(max(i - fall_from, 0), falls)) for i in range(days)]
    h = {"t": [(start + timedelta(days=i)).isoformat() for i in range(days)], "c": c}
    d = [start + timedelta(days=i) for i in range(days)]
    assert returns.breaks(d, c, []) == []                    # every day's fall is 10%, far from the half that marks a break
    assert returns.breaks(d, c, [{"date": d[310].isoformat(), "type": "split", "ratio": "10:1"}]) == []   # a split on record changes nothing
    one = _r(returns.trailing_returns(h, []), "1Y")
    assert one["price"] == round((0.9 ** falls - 1) * 100, 2) and not one.get("why")
    assert -94 < one["price"] < -93
