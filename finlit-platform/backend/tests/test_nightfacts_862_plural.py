"""For #862 (26 Dec 2026, the coordinator): report 235's "What changed" panel read "the quarter's sums: Sep 2026 (1 companies) -> Sep 2026 (3)".
nightfacts.moved now writes a count with its noun in the right number on both sides ("1 company", "3 companies"), and the panel tidies the
lines the night stored before this fix, so a live page never shows "1 companies"."""
from __future__ import annotations

import re

from finlit.learn import nightfacts, whatchanged

ONE = re.compile(r"(?<![\d,.])1 companies\b")


def _fp(companies=3, sums_n=1, quarter="Sep 2026", latest=None):
    return {"companies": companies, "latest": latest or {}, "sums": {"quarter": quarter, "companies": sums_n, "revenue": 100.0, "net_profit": 10.0},
            "split": {}}


def test_the_quarter_sums_line_takes_the_singular_for_one_and_names_the_noun_on_both_sides():
    got = nightfacts.moved(_fp(sums_n=1), _fp(sums_n=3))
    line = next(m for m in got if m.startswith("the quarter's sums"))
    assert line == "the quarter's sums: Sep 2026 (1 company) -> Sep 2026 (3 companies)", line


def test_every_line_the_night_writes_agrees_in_number():
    old = _fp(companies=1, sums_n=1, latest={"AAA": ["Jun 2026", 1.0, 1.0], "BBB": ["Jun 2026", 1.0, 1.0]})
    new = _fp(companies=2, sums_n=2, quarter="Dec 2026", latest={"AAA": ["Sep 2026", 1.0, 1.0], "BBB": ["Jun 2026", 9.0, 1.0]})
    got = nightfacts.moved(old, new)
    assert got and not any(ONE.search(m) for m in got), got
    assert "companies counted: 1 -> 2" in got
    assert any(m.startswith("a new quarter for 1 of the largest companies") for m in got)       # "1 of the largest companies" is right


def test_a_line_stored_before_the_fix_is_tidied_on_the_panel():
    got = whatchanged.build([], {}, {"moved": ["the quarter's sums: Sep 2026 (1 companies) -> Sep 2026 (3)"], "moved_at": None})
    assert got and got["data_moved"] == ["the quarter's sums: Sep 2026 (1 company) -> Sep 2026 (3 companies)"]


def test_other_stored_lines_are_left_as_they_were():
    lines = ["companies counted: 41 -> 42", "a new quarter for 3 of the largest companies (HDFCBANK, ICICIBANK, SBIN)",
             "the quarter's sums: Jul-Sep 2026 (12 companies) -> Oct-Dec 2026 (12 companies)"]
    got = whatchanged.build([], {}, {"moved": lines, "moved_at": None})
    assert got["data_moved"] == lines
