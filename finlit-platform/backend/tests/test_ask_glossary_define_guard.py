"""AI-CONTENT's blocker for EST-11 (23 Dec 2026): "Should I trust a target price? What does it actually mean?" is let through the advice gate
(#2513: the meaning of a target price, for no company), and a "target price" Glossary entry says what it is, that it is an opinion, and that
FinLit gives none. But the answers' advice guard (service.ADVICE) holds "target price" itself, so the definition card was dropped whole, and
define_term did not read the "...a target price? What does it mean?" shape. A Glossary definition card is now judged with the term's own name
(and its aliases) taken out, so its other words decide, exactly as the gate already answers "What is a target price?"; when the name alone
tripped the guard, the card is served without its worked example and never when it names a company. A definition whose other words advise is
still dropped."""
import pytest

from finlit.ask import cards

TP = {"id": "target-price", "term": "Target price", "aliases": ["price target", "target prices"], "letter": "T", "topic": "Markets",
      "meaning": "A broker's or analyst's estimate of where a share's price could be after a set period, usually 12 months. It is an opinion, "
                 "not a fact, and FinLit gives none and passes on no broker's call.",
      "why": "Brokers publish them with their reports; they change often and are frequently missed.",
      "how": "Usually worked as the projected earnings per share times an assumed P/E multiple.",
      "formula": "Target price = projected EPS × assumed P/E", "finlit": "FinLit shows a company's own figures and never a target price.",
      "example": ["A broker projects EPS of ₹100 for ABC Ltd and applies a P/E of 20, so its target price for ABC Ltd is ₹2,000."],
      "change": ""}
BAD = dict(TP, id="bad", term="Multibagger", aliases=["multi-bagger"], example=None,
           meaning="A share whose price rises many times over. You should buy small caps early to find one.")


@pytest.fixture(autouse=True)
def gloss(monkeypatch):
    idx = dict(cards.glossary_index())
    for t in (TP, BAD):
        for name in [t["term"], *t["aliases"]]:
            idx[cards._gkey(name)] = t
    monkeypatch.setattr(cards, "glossary_index", lambda: idx)


@pytest.mark.parametrize("q", ["What is a target price?", "What does a target price mean?",
                               "Should I trust a target price? What does it actually mean?"])
def test_the_target_price_definition_is_served(q):
    card = cards.glossary_card(q)
    assert card is not None, q
    assert "an opinion, not a fact, and FinLit gives none" in card["text"]
    assert "ABC Ltd" not in card["text"] and "₹2,000" not in card["text"]       # the worked example with a company's target is left out


def test_a_definition_whose_other_words_advise_is_still_dropped():
    assert cards.glossary_card("What is a multibagger?") is None


def test_an_ordinary_definition_keeps_its_example():
    card = cards.glossary_card("What is the price-to-earnings ratio?")
    assert card is not None and "Example" in card["text"]


def test_the_new_shape_needs_a_glossary_term_and_the_meaning_asked():
    assert cards.define_term("Should I trust a target price? What does it actually mean?")["term"] == "Target price"
    assert cards.define_term("Should I trust a target price?") is None
    assert cards.define_term("Is a zorblax good? What does it mean?") is None


def test_a_definition_that_names_a_company_is_not_freed():
    t = dict(TP, id="tp2", example=None, meaning="A target price, such as the one brokers give for RELIANCE, is an opinion, not a fact.")
    assert cards.define_guard(t) is None                                         # the name is masked; RELIANCE is a company
    assert cards.define_guard(dict(t, meaning="A target price is an opinion, not a fact.")) is not None


@pytest.mark.parametrize("meaning", [
    "An analyst's estimate of a share's future price. You should buy when the price is well below it.",          # advice in the body
    "An analyst's estimate of a share's future price; investors should accumulate below it.",
    "An analyst's estimate of a share's future price, and the best stocks to buy are those far below theirs.",
])
def test_a_target_price_definition_whose_body_advises_is_dropped(meaning):
    assert cards.define_guard(dict(TP, example=None, meaning=meaning)) is None


@pytest.mark.parametrize("meaning", [
    "A broker's estimate of a share's future price; brokers put TCS at ₹4,800, an opinion, not a fact.",          # a company and a figure
    "A broker's estimate of a share's future price, such as Reliance Industries Limited's, an opinion, not a fact.",
    "A broker's estimate of a share's future price; for HDFCBANK it is an opinion, not a fact.",
])
def test_a_target_price_definition_naming_a_company_is_dropped(meaning):
    assert cards.define_guard(dict(TP, example=None, meaning=meaning)) is None


def test_a_target_price_definition_with_a_figure_but_no_company_keeps_no_target():
    # the worked example (a company's target, ₹2,000) is never shown; the meaning alone carries no company and no target figure
    card = cards.define_guard(TP)
    assert card is not None and "₹" not in card["text"] and "ABC" not in card["text"]


@pytest.mark.parametrize("meaning", ["A broker's estimate, such as ₹2,000 for a share, of its future price; an opinion, not a fact.",
                                     "A broker's estimate of a share's price in 12 months, e.g. Rs 450; an opinion, not a fact.",
                                     "A broker's estimate of a share's future price, often a round 1,500; an opinion, not a fact."])
def test_a_target_price_definition_naming_a_price_figure_is_dropped(meaning):
    assert cards.define_guard(dict(TP, example=None, meaning=meaning)) is None
