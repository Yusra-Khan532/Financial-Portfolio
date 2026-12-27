"""27 Dec 2026 (the coordinator, after PR #2781): "holdings" now counts securities without cash, so SBI Small Cap's page says 69 where a stored AI
summary may still say 72. The stored summary is not rewritten (no PROMPT_VERSION raise: cost); at read time a line that names a number of holdings,
or a top-10 share, other than the page's own is left out. A line naming any other number is kept."""
from __future__ import annotations

import json

from finlit import mf_ai_swot as S

PAGE = {"count": 69, "cashLines": 3, "top10Pct": 28.54}


def test_a_holdings_count_other_than_the_pages_is_left_out_the_pages_own_is_kept():
    assert S.disagrees("Holdings spread over 72 companies", PAGE)
    assert S.disagrees("72 holdings, none above 5% of the fund", PAGE)
    assert S.disagrees("The fund holds 72 stocks", PAGE)
    assert not S.disagrees("Holdings spread over 69 companies", PAGE)
    assert not S.disagrees("69 holdings, none above 5% of the fund", PAGE)


def test_a_top10_share_other_than_the_pages_is_left_out_the_pages_own_is_kept_at_any_rounding():
    assert S.disagrees("Top 10 holdings make up 40.93% of the fund", PAGE)
    assert S.disagrees("The 10 largest holdings are 40.9% of the fund", PAGE)
    assert not S.disagrees("Top 10 holdings make up 28.54% of the fund", PAGE)
    assert not S.disagrees("Top 10 holdings make up 28.5% of the fund", PAGE)
    assert not S.disagrees("The ten largest holdings are about 29% of the fund", PAGE)
    assert not S.disagrees("The 10 largest holdings are 28.54% of the fund", PAGE)    # "10 ... holdings" is not a count of holdings


def test_a_line_naming_another_number_is_kept():
    for line in ("Financial Services makes up 31.2% of the portfolio", "Largest fall of 18.4% from a peak", "Three-year return of 15.68% a year",
                 "Five-year return below the similar-fund median", "Expense ratio of 0.71% for this plan", "Managed since 2013 by 2 managers"):
        assert not S.disagrees(line, PAGE), line


def test_without_the_pages_figures_nothing_is_left_out():
    assert not S.disagrees("Holdings spread over 72 companies", None)
    assert not S.disagrees("Holdings spread over 72 companies", {})


BODY = {"s": ["Three-year return of 15.68% a year, above the similar-fund median of 14.02%"], "w": ["Five-year return below the similar-fund median"],
        "o": ["Holdings spread over 72 companies", "A long record of NAVs"], "t": ["Top 10 holdings make up 40.93% of the fund", "Largest fall of 18.4% from a peak"],
        "asOf": "2026-12-17", "holdingsAsOf": "2026-11-30"}


def test_the_card_drops_the_72_and_the_40_93_and_keeps_the_rest():
    v = S.view({"body": json.dumps(BODY)}, PAGE)
    assert v["opportunities"] == ["A long record of NAVs"]
    assert v["threats"] == ["Largest fall of 18.4% from a peak"]
    assert v["strengths"] == BODY["s"] and v["weaknesses"] == BODY["w"]
    assert S.view({"body": json.dumps(BODY)}, None)["opportunities"] == BODY["o"]           # no page figures: as stored


def test_a_block_left_empty_hides_the_card():
    body = {**BODY, "o": ["Holdings spread over 72 companies"]}
    assert S.view({"body": body}, PAGE) == {"unavailable": S.NOT_WRITTEN}
    assert S.view({"body": body}, {**PAGE, "count": 72})["opportunities"] == ["Holdings spread over 72 companies"]
