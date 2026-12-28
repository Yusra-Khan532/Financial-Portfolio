"""The coordinator's ruling (28 Dec 2026, #2873): with the explained answers off the reply is main's, word for word, apart from the question
back ("Which company do you mean?"), the approved honest sentences with the found page, the member-word clean-up and a question's own FAQ
leading. Every other rule of the branch runs with the switch on only, read once per answer (ladder.branch_rules). Pieces are invented."""
import pytest

from finlit.ask import clarify, explain, ladder
from finlit.ask.sentsplit import drop_brackets


def _off(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)


def test_the_word_gate_is_main_s_with_the_switch_off_and_wider_with_it_on(monkeypatch):
    q = "What are the three categories of AIFs, and what does each do?"
    pieces = [{"doc": "Private equity", "heading": "How does an individual reach private equity?",
               "text": "Through a Category II AIF, with at least ₹1 crore.", "link": "/learn/economy/pe"},
              {"doc": "AIFs", "heading": "What are the three categories of AIFs?", "text": "Category I, II and III.", "link": "/learn/economy/aif"}]
    _off(monkeypatch)
    assert not ladder.branch_rules()
    assert ladder.relevant(pieces, q) == ladder._relevant_main(list(pieces), q)
    monkeypatch.setenv(explain.ENV, "on")
    assert ladder.branch_rules()


def test_a_reached_faq_keeps_main_s_form_with_the_switch_off(monkeypatch):
    p = {"heading": "Why did Vega prices lead the bank to raise it?", "section": "Questions people ask", "text": "Prices rose 5.2% in November 2026."}
    _off(monkeypatch)
    got = ladder.piece_text(p, "What were Vega prices in November 2026?")
    assert "FinLit answers this as" not in got and "The closest question" not in got


def test_the_income_tax_doc_is_reached_with_the_switch_on_only(monkeypatch):
    q = "How are equity and debt mutual funds taxed now?"
    _off(monkeypatch)
    assert all(slug != "/learn/economy/income-tax-and-capital-gains" for slug, _ in ladder.economy_docs(q))
    monkeypatch.setenv(explain.ENV, "on")
    assert any(slug == "/learn/economy/income-tax-and-capital-gains" for slug, _ in ladder.economy_docs(q))


def test_main_s_question_back_stands_with_the_switch_off(monkeypatch):
    q = "What is this fund's expense ratio, and what does it cost me over 20 years?"        # MFD-16
    _off(monkeypatch)
    assert clarify.unanchored(q, [], None) == "this fund"
    got = clarify.which_one("this fund", q)["text"]
    assert got.startswith("Which fund do you mean?") and "\n\n" not in got
    assert clarify.unanchored("Why is this ETF trading at a 5% premium to its NAV?", [], None) == "this ETF"   # a new one back: kind 1


def test_brackets_are_dropped_by_position():
    assert drop_brackets("Price to book (P/B) ratio") == "Price to book ratio"
    assert drop_brackets("Basel III (capital, liquidity) rules (BCBS)", comma=True) == "Basel III rules (BCBS)"
    assert drop_brackets("no brackets  here") == "no brackets  here"
    assert drop_brackets(" " * 5000 + "x") == " " * 5000 + "x"


def test_a_line_s_closing_cite_is_found_by_position():
    line = "Text here (FinLit Learn: X › Y · 1 Dec 2026, finlitventures.com/learn/x)."
    assert explain._tail_cite(line) == (9, "FinLit Learn: X › Y · 1 Dec 2026, finlitventures.com/learn/x")
    assert explain._tail_cite("Text (part 1)") is None and explain._tail_cite("(" + " " * 5000) is None


# The coordinator (28 Dec 2026): a question for a meaning is never asked back, switch off or on
@pytest.mark.parametrize("q, term", [("What is a dividend yield and how is it worked out?", "dividend yield"),
                                     ("What is dividend yield and how is it calculated?", "dividend yield"),
                                     ("How is dividend yield worked out?", "dividend yield"), ("What does dividend yield mean?", "dividend yield"),
                                     ("What is an IPO?", "IPO")])
def test_a_meaning_asked(q, term):
    from finlit.ask import ladder
    assert ladder.meaning_asked(q) == term


@pytest.mark.parametrize("q", ["What is its dividend yield?", "What is the dividend yield?", "What P/E does the company trade at?",
                               "What is a good debt to equity ratio?"])
def test_near_misses_still_ask(q):
    from finlit.ask import ladder
    assert ladder.meaning_asked(q) == ""


def test_with_the_switch_on_the_glossary_meaning_and_formula_lead_and_that_company_s_line_goes():
    from finlit.ask import ladder
    zinc = ("- **What is Hindustan Zinc's dividend yield?** About 5%. (FinLit Learn: Metals › Questions people ask › What is Hindustan Zinc's "
            "dividend yield? · 1 Dec 2026, finlitventures.com/learn/x#faq)")
    got = ladder.meaning_formula_leads(["From FinLit Learn:", zinc], "What is a dividend yield and how is it worked out?", zinc)
    assert got[1].startswith("- Dividend yield: Annual dividend per share divided by the current share price. Dividend yield % = ")
    assert zinc not in got


@pytest.mark.parametrize("symbol", ["TCS", "M&M", "A.*", "(", "", None])
def test_an_unknown_symbol_is_no_exchange(symbol):
    # CodeQL (#2873): no pattern is built from the symbol; only NSE, BSE and MCX have patterns, made once
    from finlit.ask import ladder
    assert ladder.exchange_as_exchange("What is the difference between NSE and BSE? A.* M&M (", symbol) is False
