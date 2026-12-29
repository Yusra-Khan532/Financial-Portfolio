"""Task #873 (head-to-head, D9): the grader read FinLit's own no-model answers as naming no source.

Run 6 of ai-h2h-check (22 Dec 2026, FinLit's own path, graded by code) noted "no source named" on 84 of 130 answers (15 points off each).
The own path's data rung cites each FinLit Learn line in brackets after it: "- <fact> (FinLit Learn: Cement › Key highlights · 22 Dec 2026,
finlitventures.com/learn/...)" (ask/ladder.piece_lines, learn/search.cite_of). bankcheck.CITE knew square brackets, "Source:", "(source ...)"
and "according to", not this. A line that names FinLit Learn or links a FinLit page in its brackets names its source; a bare aside in brackets
still does not, and a company card line with no source still counts as unsourced.
"""
from __future__ import annotations

from datetime import date

from finlit.ask import bankcheck, ladder
from finlit.learn.search import cite_of

QUESTION = "How concentrated is India's cement industry? What share of capacity do the top five companies hold?"


def _learn_piece() -> dict:
    return {"text": "The five largest cement makers hold 54.2% of the industry's capacity at 31 Mar 2026.",
            "doc": "Cement & Cement Products", "heading": "Key highlights", "as_of": "2026-12-22",
            "cite": cite_of("Cement & Cement Products", "Key highlights", "", date(2026, 12, 22)),
            "link": "/learn/sectors/construction-materials/cement-cement-products"}


def _own_answer(lines: list) -> str:
    return "\n".join([ladder.DATA_INTRO_NO_MODEL, "", "From FinLit Learn:"] + lines)


def test_a_data_rung_learn_line_names_its_source():
    lines = ladder.piece_lines([_learn_piece()], QUESTION)
    assert lines and "(FinLit Learn: Cement & Cement Products › Key highlights · 22 Dec 2026, finlitventures.com/learn/" in lines[0]
    assert bankcheck.measures(_own_answer(lines))["cited"] is True


def test_the_code_checks_no_longer_take_15_off_a_cited_own_answer():
    row = {"intent": "FACT", "freshness": "L", "refusal": None, "question": QUESTION}
    fixed = bankcheck.fixed(_own_answer(ladder.piece_lines([_learn_piece()], QUESTION)), None, row, "local")
    assert "no source named" not in fixed["notes"]


def test_a_finlit_page_link_in_brackets_names_its_source():
    t = "- Cement makers sold 112 million tonnes in Jul–Sep 2026 (Cement report, finlitventures.com/learn/sectors/construction-materials)"
    assert bankcheck.measures(t)["cited"] is True


def test_a_bare_aside_in_brackets_is_still_no_source():
    for t in ("- The top five hold 54.2% of capacity (about half) in 2026.",
              "- UltraTech is the largest (by capacity, 31 Mar 2026) at 183 million tonnes.",
              "- FinLit Learn says the top five hold 54.2% of capacity in 2026."):
        assert bankcheck.measures(t)["cited"] is False, t


def test_a_company_card_line_with_no_source_is_still_unsourced():
    t = "\n".join(["**UltraTech Cement** (ULTRACEMCO), Cement & Cement Products", "- Price: ₹11,850 (+0.42% on the day), as of 22 Dec 2026",
                   "- P/E 48.2x (TTM)"])
    assert bankcheck.measures(t)["cited"] is False
    row = {"intent": "FACT", "freshness": "L", "refusal": None, "question": QUESTION}
    assert "no source named" in bankcheck.fixed(t, None, row, "local")["notes"]


# B7's review of 248 served own-path answers (23 Dec 2026): 22 still read as unsourced. A doc or section title with its own brackets ("Real Estate
# Investment Trusts (REITs)", "The industry today (part 1)") broke the bracket match, and a "?view=full#..." link could pass 200 characters.
SERVED = (
    "- REITs held ₹1.2 lakh Cr of assets in Sep 2026 (FinLit Learn: Real Estate Investment Trusts (REITs) › Who is in it · 22 Dec 2026, "
    "finlitventures.com/learn/sectors/realty/reits)",
    "- GDP grew 7.1% in Jul–Sep 2026 (FinLit Learn: Indian economy › The industry today (part 1) · 22 Dec 2026, finlitventures.com/learn/economy)",
    "- The repo rate is 6.00% since 4 Dec 2026 (FinLit Learn: RBI monetary policy and interest rates › Method and sources (part 3) · 22 Dec 2026, "
    "finlitventures.com/learn/economy/rbi-monetary-policy-and-interest-rates?view=full#meth-the-rate-decisions-and-the-dates-of-the-next-meetings"
    "-with-their-sources-and-each-figure-as-the-release-gives-it)",
)


def test_a_served_learn_cite_with_brackets_in_its_title_or_a_long_link_names_its_source():
    for t in SERVED:
        assert bankcheck.measures(t)["cited"] is True, t


def test_a_half_written_or_bare_finlit_bracket_is_still_no_source():
    for t in ("- Bank credit rose 11.8% in the year to 5 Dec 2026 (FinLit)", "- Bank credit rose 11.8% in 2026 (FinLit Learn: Banks"):
        assert bankcheck.measures(t)["cited"] is False, t
