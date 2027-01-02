"""The shared figure check of the qualitative answer shape (B3 and B7, 24 Dec 2026; OWN-AI's rules): one function for the composer, which
falls back to today's lines on any miss, and for the graders' "explains" check, which fails on one. A sentence written for "What it means"
or "Context" may carry only figures a held fact carries, with the same sign (a "rose" on -0.4% fails), only dates a held fact gives, and
no cause ("because", "driven by") unless a held fact gives one. A comparison worked from two held figures ("about 20 times") is checked
by the helper that wrote it, never let through blind."""
import pytest

from finlit.ask import answershape as S

FLOWS = ["- Net sellers of ₹1,253 Cr in 1–11 Dec 2026; DIIs bought ₹25,696 Cr. (FinLit Learn: FPI and DII flows · 24 Dec 2026)",
         "- In November 2026 FPIs bought a net ₹1,35,912 Cr. (FinLit Learn: FPI and DII flows · 24 Dec 2026)"]
NIFTY = ["- The Nifty 50 fell 0.4% on 23 Dec 2026 to 25,526.00 (FinLit's index prices)."]
CAGR = ["- RELIANCE EPS: FY21 ₹23.62, FY26 ₹32.40; compound annual growth (CAGR) of 6.5% a year over 5 years (in all 37.2%)."]


@pytest.mark.parametrize("text, facts", [
    ("Foreign investors sold ₹1,253 Cr in the first eleven days.", FLOWS),
    ("That is 37.2% in all over 5 years, about 6.5% compounded each year.", CAGR),
    ("The Nifty fell 0.4% that day.", NIFTY),
    ("The Nifty was down 0.4% on 23 Dec 2026.", NIFTY),
    ("FPIs bought a net ₹1,35,912 Cr in November 2026.", FLOWS),
])
def test_held_figures_pass(text, facts):
    assert S.figures_held(text, facts) == []


@pytest.mark.parametrize("text, facts, bad", [
    ("Foreign investors sold ₹9,999 Cr.", FLOWS, ["₹9,999 Cr"]),
    ("That is 38% in all over 5 years.", CAGR, ["38%"]),
    ("The Nifty rose 0.4% that day.", NIFTY, ["0.4%"]),                     # the held line says it fell
    ("The Nifty fell 0.4% on 24 Dec 2026.", NIFTY, ["24 Dec 2026"]),         # a date no held fact gives
])
def test_a_figure_or_date_not_held_or_with_the_other_sign_is_named(text, facts, bad):
    assert S.figures_held(text, facts) == bad


def test_a_comparison_worked_from_two_held_figures_is_checked_by_its_helper():
    phrase = S.derived(25696, 1253, "ratio")
    assert phrase == "about 20 times"
    text = f"DIIs bought {phrase} what foreign investors sold."
    assert S.figures_held(text, FLOWS, derived=[phrase]) == []
    assert S.figures_held("DIIs bought about 31 times what foreign investors sold.", FLOWS) == ["31 times"]
    assert S.derived(14.61, 6.5, "ratio") == "about twice"
    assert S.derived(1, 2, "ratio") == "about half"
    assert S.derived(7.4, 2, "ratio") == "about 4 times" and S.derived(48, 2, "ratio") == "about 25 times"
    assert S.derived(1, 0, "ratio") is None and S.derived(13, 10, "ratio") is None          # no ratio worth saying: none


def test_cause_words_only_when_a_held_fact_gives_one():
    assert S.causes_not_held("They sold because of the rupee.", FLOWS) == ["because"]
    held = FLOWS + ["- Yields rose as the RBI raised the repo rate, driven by inflation above 6%. (FinLit Learn: Interest rates · 24 Dec 2026)"]
    assert S.causes_not_held("Yields rose, driven by inflation.", held) == []


# B3's review (24 Dec 2026): a half rounds up, a source bracket is not a claim, and a fall written after the figure reads as negative
def test_a_half_rounds_up_in_both_bands():
    assert S.derived(5, 2, "ratio") == "about 3 times"          # 2.5: Python's round() would give 2, under the "about twice" band
    assert S.derived(25, 2, "ratio") == "about 15 times"        # 12.5
    assert S.derived(35, 10, "ratio") == "about 4 times"        # 3.5


def test_a_source_bracket_is_read_in_neither_the_text_nor_the_facts():
    facts = ["- Revenue rose 12.4% to ₹4,210 Cr in Jul–Sep 2026 (FinLit's results data)."]
    text = "Revenue rose 12.4% to ₹4,210 Cr in Jul–Sep 2026 [results filing, 16 Oct 2026, p.3]."
    assert S.figures_held(text, facts) == []
    cited = ["- Revenue rose 12.4% [results filing, 16 Oct 2026, p.3]."]
    assert S.figures_held("Revenue rose 12.4%.", cited) == []
    assert S.figures_held("Revenue rose 12.9% [results filing, 16 Oct 2026, p.3].", facts) == ["12.9%"]


@pytest.mark.parametrize("text, facts, bad", [
    ("The Nifty closed 0.4% lower on 23 Dec 2026.", NIFTY, []),
    ("Sales were 4.2% down on a year earlier.", ["- Sales fell 4.2% on a year earlier (FinLit's results data)."], []),
    ("Sales were 4.2% below a year earlier.", ["- Sales fell 4.2% on a year earlier (FinLit's results data)."], []),
    ("The Nifty closed 0.4% higher on 23 Dec 2026.", NIFTY, ["0.4%"]),            # the held line says it fell
    ("Sales fell 4.2% on a year earlier.", ["- Sales were 4.2% higher than a year earlier (FinLit's results data)."], ["4.2%"]),
    ("Sales were 4.2% lower than a year earlier.", ["- Sales grew 4.2% on a year earlier (FinLit's results data)."], ["4.2%"]),
])
def test_a_fall_word_after_the_figure_reads_as_negative_both_ways(text, facts, bad):
    assert S.figures_held(text, facts) == bad
