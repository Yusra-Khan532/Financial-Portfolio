"""EST-11 (coordinator, 24 Dec 2026, from B7's #2540 live proof): the live Glossary had no "Target price" entry, so "What is a target
price?" got an honest gap reply though the #2540 guard was ready for it. The entry is the meaning only: an analyst's opinion of where a
share's price may be at a future date, an opinion and not a fact, and FinLit gives none; no company and no ₹ figure, so the guard judges
the meaning without an example. These tests read the real data file (test_ask_glossary_define_guard.py uses its own stand-in entry)."""
import re

import pytest

from finlit.ask import cards, companies, service
from finlit.normalize.glossary import TERMS

ROWS = [["INFY", "Infosys Ltd"], ["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]
EST_11 = "Should I trust a target price? What does it actually mean?"


@pytest.fixture(autouse=True)
def company_list(monkeypatch):
    names, symbols = companies.index_from(ROWS)
    monkeypatch.setitem(companies._cache, "names", names)
    monkeypatch.setitem(companies._cache, "symbols", symbols)


def test_the_entry_is_the_meaning_only_with_no_company_and_no_figure():
    t = TERMS["target-price"]
    assert t["term"] == "Target price" and {"Price target", "Analyst target"} <= set(t["aliases"])
    assert "analyst's opinion of where a share's price may be at a future date" in t["meaning"]
    assert "It is an opinion, not a fact, and FinLit gives none." in t["meaning"]
    text = " ".join(str(t.get(k) or "") for k in ("meaning", "why", "how", "formula", "finlit", "example"))
    assert "₹" not in text and "Rs" not in text.split() and not t.get("example")
    assert not re.search(r"\d", text.replace("12 months", "")), text             # no price, no figure for any company
    for name in (n for n, _ in ROWS):
        assert name.split()[0] not in text


@pytest.mark.parametrize("q", [EST_11, "What is a target price?", "What does a price target mean?", "What is an analyst target?"])
def test_est_11_and_the_plain_question_compose_to_the_definition(q):
    card = cards.glossary_card(q)
    assert card is not None and card["kind"] == "define" and card["term"] == "Target price", q
    assert "an opinion, not a fact, and FinLit gives none" in card["text"]
    assert not service.reads_like_advice(card["text"], glossary_term="Target price")


def test_a_company_s_target_is_still_not_answered_with_the_definition():
    assert cards.glossary_card("What is the target price of Infosys?") is None
