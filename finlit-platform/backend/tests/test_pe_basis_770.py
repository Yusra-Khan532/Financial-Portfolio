"""Task #770 (18 Dec 2026): the P/E basis.

Measured on the 60 largest companies before deciding (18 Dec 2026, live site): the screener's P/E is FinEdge's own (56 of 60), dated 11 to 17 Dec,
and within a median 0.6% of market value / the last four quarters' profit attributable to shareholders (9 differ by more than 2%, 2 by more
than 10%). So the company page and the screener keep FinEdge's dated P/E (docs/KNOWN-ISSUES.md, "Valuation figures: FinEdge wins", fault i),
and FinLit's own P/E (the deep reports and their nightly live figures, learn/figures.pe_ttm) follows the site's rule for every ratio that judges
the business: profit from continuing operations where a quarter's discontinued profit is material. Hindustan Unilever's Oct-Dec 2025 demerger
gain of Rs 4,485 Cr made FinLit's own P/E 33.5 against 47.7 on continuing profit; with the rule, Prism Johnson (21.04) and NCL Industries
(6.48) now equal FinEdge's own P/E exactly. The night reads the four quarters from the stored scores, so every scored company has one, not
only those with a stored report.
"""

import copy

from finlit.learn import figures
from finlit.screener import compute as screener_compute
from finlit.snapshot import build


def test_the_four_quarters_are_continuing_profit_where_a_quarter_had_a_material_discontinued_gain():
    hul = {"net_profit": [2685.0, 6607.0, 2992.0, 2673.0, 2790.0], "net_profit_continuing": [2685.0, 2122.0, 2992.0, 2673.0, 2790.0]}
    assert figures.ttm_rows(hul) == 10577.0                       # not 15,062, which counts the Rs 4,485 Cr demerger gain
    assert figures.ttm_rows({"net_profit": [1, 2, 3, 4]}) == 10    # no discontinued operations: reported profit
    assert figures.pe_ttm({"market_cap": 504125, "ttm_net_profit": figures.ttm_rows(hul)}) == 47.66


def test_the_screener_scores_carry_the_continuing_four_quarters(reliance_bundle):
    s = build(reliance_bundle)
    out = screener_compute.compute(s)
    assert out.get("ttm_net_profit_continuing") is None and out.get("ttm_net_profit") is not None      # no discontinued operations
    s2 = copy.deepcopy(s)
    rows = s2["financials"]["quarterly"]["pl"]["rows"]
    rows["net_profit_continuing"] = [None if x is None else x - 100 for x in rows["net_profit"]]
    out2 = screener_compute.compute(s2)
    assert round(out2["ttm_net_profit_continuing"], 2) == round(out2["ttm_net_profit"] - 400, 2)


def test_the_nights_pe_uses_the_scored_four_quarters_first():
    assert "ttm_net_profit_continuing" in figures.ROWS_SQL and "ttm_scored" in figures.ROWS_SQL
    assert "net_profit_continuing" in figures.TTM_SQL            # the stored financials' fallback follows the same rule
