"""Task #610 (owner, 7 Dec 2026: "why the links are been showing into chat ... seems too bad"): the ChatGPT engine's web sources arrive as Markdown links
in brackets with tracking parameters. shape.clean_links keeps each link (the panel draws it as a source label) and drops the brackets, the tracking and the
same link again in a line; every answer goes through it (ask/api.py)."""
from pathlib import Path

from finlit.ask import shape

OWNER = ("- The latest decision I could verify held the federal-funds target at 3.75%–4.00% on 28 Oct 2026; two members preferred a 0.25-point hike. "
         "([federalreserve.gov](https://www.federalreserve.gov/monetarypolicy/files/monetary20261028a1.pdf?utm_source=openai#page=1))")


def test_the_owners_line_keeps_its_link_without_brackets_or_tracking():
    out = shape.clean_links(OWNER)
    assert out.endswith("hike. [federalreserve.gov](https://www.federalreserve.gov/monetarypolicy/files/monetary20261028a1.pdf#page=1)")
    assert "utm_source" not in out and "([" not in out and "))" not in out


def test_repeats_in_a_line_go_and_several_links_in_one_bracket_stay_apart():
    line = ("- Next meeting 8–9 Dec. ([federalreserve.gov](https://www.federalreserve.gov/newsevents/2026-december.htm?utm_source=openai)) "
            "([federalreserve.gov](https://www.federalreserve.gov/newsevents/2026-december.htm))")
    assert shape.clean_links(line) == "- Next meeting 8–9 Dec. [federalreserve.gov](https://www.federalreserve.gov/newsevents/2026-december.htm)"
    two = "- Projections ([RBI](https://rbi.org.in/a?x=1&utm_medium=web&fbclid=abc), [MoSPI](https://mospi.gov.in/b_(1)))"
    assert shape.clean_links(two) == "- Projections [RBI](https://rbi.org.in/a?x=1), [MoSPI](https://mospi.gov.in/b_(1))"


def test_text_without_web_links_is_left_exactly_as_it_was():
    for t in ["- Net profit rose 20.1% to ₹14,843 crore [results filing, 17 Oct 2026, p.26]", "1. Growth", "| ROE | 18.2% | 12.4% |",
              "Sources: Moneycontrol, 18 Nov 2026", "- A ratio (debt to equity) of 0.4", "[not a link](ftp://x)"]:
        assert shape.clean_links(t) == t


def test_every_answer_goes_through_it_whichever_engine_wrote_it():
    src = (Path(__file__).resolve().parents[1] / "finlit" / "ask" / "api.py").read_text()
    at = src.index("shape.clean_links(result[\"text\"])")
    assert src.index("if result[\"text\"]:", at - 200) < at < src.index("if v2 and result[\"text\"]")        # not behind the v2 switch
