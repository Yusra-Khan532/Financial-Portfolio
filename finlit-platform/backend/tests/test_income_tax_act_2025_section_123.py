"""The Income-tax Act, 2025 (No. 30 of 2025) replaced the Income-tax Act, 1961 (section 536(1)); the old regime's ₹1.5 lakh deduction is its section
123, for the sums in Schedule XV (as passed, Gazette of India, 21 Aug 2025, p. 159; amendments checked on India Code up to Act No. 21 of 2026, read
26 Dec 2026: none touches section 123 or Schedule XV). The coordinator, 26 Dec 2026: every page that speaks of today's rules names section 123 and
keeps "80C" beside it, and a question that says "80C" still finds its card."""
import re
from pathlib import Path

import pytest

from finlit.ask import pages, taxcards
from finlit.learn import content

ROOT = Path(__file__).resolve().parents[2]
FILES = ["backend/finlit/ask/taxcards.py", "backend/finlit/normalize/glossary_data.json", "backend/finlit/learn/data/concepts/B82.json",
         "frontend/src/content/glossary.json", "extension/data/glossary.json", "frontend/src/content/pageFaqs.ts", "scripts/data/page-faqs.json",
         "frontend/src/lib/mfCategories.ts", "frontend/src/lib/askFundsText.ts", "frontend/src/pages/Funds.tsx"]
NEAR = re.compile(r"[Ss]ection 123\b[^.;]{0,60}?\b80C\b|\b80C until 31 Mar 2026|\b80C\)? (?:tax )?deduction applies")


def _bare_80c(text: str):
    """Each "80C" not named beside section 123 (or dated to the years before the 2025 Act)."""
    ok = [m.span() for m in NEAR.finditer(text)]
    return [m.start() for m in re.finditer(r"\b80C\b", text) if not any(a <= m.start() < b for a, b in ok)]


@pytest.mark.parametrize("rel", FILES)
def test_every_80c_on_a_page_of_todays_rules_stands_beside_section_123(rel):
    text = (ROOT / rel).read_text(encoding="utf-8")
    assert "80C" in text and "123" in text, rel
    bare = _bare_80c(text)
    assert not bare, [text[max(0, i - 80):i + 40] for i in bare]


@pytest.mark.parametrize("doc_id", ["B36", "D06", "B82"])
def test_the_learn_pages_name_section_123_with_80c_beside_it(doc_id):
    import json
    text = json.dumps(content.stored(doc_id), ensure_ascii=False)
    assert "section 123" in text.lower() and not _bare_80c(text), [text[max(0, i - 80):i + 40] for i in _bare_80c(text)]


def test_b82_cites_the_act_as_passed_and_how_far_amendments_were_checked():
    src = next(s for s in content.stored("B82")["sections"] if s["key"] == "src")["body_html"]
    assert "Income-tax Act, 2025 (No. 30 of 2025, as passed, Gazette of India, 21 Aug 2025)" in src
    assert "amendments checked on India Code up to Act No. 21 of 2026, read 26 Dec 2026" in src
    assert "₹150000" in src and "202(2)(a)(xii)" in src


@pytest.mark.parametrize("q", ["80C", "Section 80C", "section 123"])
def test_a_question_saying_80c_or_section_123_still_finds_the_glossary_cards(q):
    found = {t["term"] for t in pages.find_terms(pages.glossary_terms(), q)}
    assert {"ELSS (equity-linked savings scheme)", "Tax deduction"} <= found, found


def test_the_regime_card_names_both_numbers():
    text = taxcards.regime_card("Old or new tax regime: which is better for my salary and deductions?")["text"]
    assert "section 123 of the Income-tax Act, 2025, earlier Section 80C" in text
