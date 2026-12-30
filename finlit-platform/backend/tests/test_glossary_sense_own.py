"""OWN-AI (the coordinator's C3, 27 Dec 2026, ESG-05): a Glossary entry that describes one of FinLit's own features is not the general idea its
plain name also means. "What governance red flags matter most for Indian companies?" opened its explained reply with "Red flags: FinLit
screener filters for warning signs ...". Such an entry answers a question that names FinLit or its screener, or asks the entry whole."""
import pytest

from finlit.ask import nearest


@pytest.mark.parametrize("q", [
    "What governance red flags matter most for Indian companies?",          # ESG-05
    "Which red flags should a lender look for in a borrower's accounts?",
])
def test_a_finlit_feature_is_not_the_general_idea(q):
    assert nearest.glossary_term(q) is None
    assert nearest.have_opener(q) is None


@pytest.mark.parametrize("q, want", [
    ("What red flags does FinLit show?", "Red flags"),
    ("Which red flags does the screener use?", "Red flags"),
    ("What are red flags?", "Red flags"),                                   # asked whole: on FinLit's own pages, its feature
    ("What is company size on FinLit?", "Company size"),
    ("What is the Mutual Fund Score?", "Mutual Fund Score"),
    ("How is the FinLit Prism built?", "FinLit Prism"),                     # its own name carries FinLit
])
def test_it_answers_a_question_about_finlit_or_asked_whole(q, want):
    assert nearest.glossary_term(q)["term"].startswith(want)


def test_only_the_featured_entries_are_held_back():
    from finlit.ask.pages import glossary_terms
    featured = [t["term"] for t in glossary_terms() if nearest._feature_elsewhere(t, "What is it?")]
    assert "Red flags" in featured and len(featured) <= 15                  # 11 of 1,228 on 27 Dec 2026
    assert nearest.glossary_term("What is the bank's CASA ratio, and why does it matter?")["term"] == "CASA ratio"


def test_a_list_of_terms_gives_each_held_one_in_order_and_names_the_rest():
    q = "What are IRR, TVPI, DPI and PME, and why can IRR mislead?"                                  # PEQ-12
    assert nearest.asked_list(q) == ["IRR", "TVPI", "DPI", "PME"]
    lines = nearest.have_opener(q).split("\n")
    assert [x.split(":")[0] for x in lines[:3]] == ["- Internal rate of return (IRR)", "- Total value to paid-in (TVPI)", "- Distributed to paid-in (DPI)"]
    assert lines[3] == "- FinLit's Glossary holds no entry for PME yet." and len(lines) == 4
    from finlit.ask.ladder import _NOT_HELD_LINE
    assert _NOT_HELD_LINE.match(lines[3])                                                            # a not-held line, as the reply reads it


def test_a_shared_noun_and_one_term_are_not_lists_of_missing_terms():
    one = nearest.have_opener("What are large cap, mid cap and small cap funds?")
    assert one.count("\n") == 0 and one.startswith("- Large cap, mid cap, small cap and micro cap:")   # "small cap funds": the same entry
    assert nearest.asked_list("What is beta and how is it measured?") == []
    for q in ("What is the difference between price-return and total-return indices?", "What are Zomato's P/E, EV/EBITDA and price-to-sales ratios now?",
              "What are ICICI Bank's gross and net NPAs, and its provision coverage?", "What is opportunity cost, with an investing example?",
              "What are typical seed and Series A round sizes and valuations in India now?", "What is in this sector or thematic ETF, and how concentrated is it?",
              "What are small and medium REITs and fractional ownership platforms, and how are they regulated?"):
        assert nearest.asked_list(q) == [], q                     # phrases, a company's figures, a noun two words share: never a list
    assert nearest.asked_list("What is the bank's CASA ratio, and why does it matter?") == []
    assert nearest.have_opener("What is the bank's CASA ratio, and why does it matter?").startswith("- CASA ratio:")


def test_at_most_four_terms():
    q = "What are CET1, Tier 2 capital, IRR, TVPI and DPI?"
    assert nearest.have_opener(q).count("\n") <= nearest.LIST_TERMS - 1


async def test_a_list_opener_leads_whole_before_the_gap(monkeypatch):
    from finlit.ask import ladder
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    text, _ = ladder.have_text("What are IRR and TVPI?", [], opener=nearest.have_opener("What are IRR and TVPI?"))
    head = text.split("\n")
    assert head[0].startswith("- Internal rate of return (IRR):") and head[1].startswith("- Total value to paid-in (TVPI):")
