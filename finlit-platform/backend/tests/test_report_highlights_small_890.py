"""Task #890 (A14; the coordinator's go, 23 Dec 2026): a deep report on a group of 1 to 4 listed companies gets a smaller Key highlights box (3
figures or more) instead of none, with only figures the group really has: no "five largest" share (it is always 100% there), no "how many rose"
count (their median return instead), and for one company its own P/E and share-price return, never a "median" of one. Groups of 5 or more are unchanged (5 to 7 figures)."""
from finlit.learn import highlights as H

AS_OF = "2026-12-18"
Q = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def _figs(n, total=12000.0, pe=21.4, with_pe=None, med_ret=-8.3, rose=None, with_ret=None, top5=100.0):
    with_pe = n if with_pe is None else with_pe
    with_ret = n if with_ret is None else with_ret
    return {"as_of": AS_OF, "group": {"companies": n, "total_value_cr": total, "top5_share_pct": top5, "median_pe_ttm": pe, "with_pe_ttm": with_pe,
                                      "median_return_1y": med_ret, "rose_1y": (n // 2 if rose is None else rose), "with_return_1y": with_ret}}


def _facts(k):
    return {"quarter_sums": {"quarters": Q, "companies": k, "revenue": [800, 820, 900, 880, 920], "net_profit": [60, 55, 70, 66, 75]}}


def keys(items):
    return [i["key"] for i in items]


def test_one_company_gets_a_box_of_its_own_figures_never_a_median_of_one():
    items = H.build(_figs(1), _facts(1))
    assert keys(items) == ["size", "revenue", "profit", "pe", "median_ret"]
    by = {i["key"]: i for i in items}
    assert by["size"]["label"] == "Listed company and its market value" and by["size"]["value"] == "1 company, ₹12,000 Cr"
    assert by["pe"]["label"].startswith("P/E (") and "Median" not in by["pe"]["label"] and by["pe"]["value"] == "21.4×"
    assert by["median_ret"]["label"] == "Share-price return over the past year" and by["median_ret"]["value"] == "−8.3%"
    assert by["revenue"]["period"] == "Jul–Sep 2026, its results" and "largest" not in by["profit"]["period"]
    assert not any("five largest" in i["label"] or "Median" in i["label"] for i in items)
    assert all(i["period"] and i["source"] for i in items)


def test_a_group_of_three_drops_the_five_largest_share_and_keeps_its_medians():
    items = H.build(_figs(3), _facts(3))
    assert "top5" not in keys(items) and keys(items)[:3] == ["size", "revenue", "profit"]
    by = {i["key"]: i for i in items}
    assert by["pe"]["label"].startswith("Median P/E") and "rose" not in by                # "1 of 3 rose" says little of so few:
    assert by["median_ret"]["label"] == "Median share-price return over the past year"   # their median return instead
    assert by["revenue"]["period"] == "Jul–Sep 2026, the 3 companies with five quarters of results"
    assert 3 <= len(items) <= H.MAX_ITEMS


def test_three_figures_are_enough_for_a_small_group_and_fewer_still_show_nothing():
    items = H.build(_figs(1), None)                                       # the night's facts not worked out yet: value, P/E, return
    assert keys(items) == ["size", "pe", "median_ret"]
    assert H.build(_figs(1, pe=None, with_pe=0, med_ret=None, with_ret=0), None) == []   # one figure: no box
    assert H.build(_figs(2, pe=None, with_pe=0), None) == []                              # value and return only: two, no box


def test_a_group_of_five_or_more_is_unchanged():
    items = H.build(_figs(12, top5=71.0), _facts(10))
    assert keys(items)[:4] == ["size", "top5", "revenue", "profit"] and len(items) >= H.MIN_ITEMS
    assert {i["key"]: i for i in items}["size"]["label"] == "Listed companies and their market value"
    assert H.build(_figs(12, top5=71.0, pe=None, with_pe=0, rose=None, with_ret=0, med_ret=None), None) == []   # 2 figures: no box, as before
