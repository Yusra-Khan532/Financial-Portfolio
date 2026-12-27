"""A14's audit, F4 (26 Dec 2026): a Learn section's lead line (doc_section.answer_line) can hold the page's HTML (a live figure's <span>, a
link, <b>), and the section card showed it raw. The lead is now the text the page shows: inline tags dropped, entities read, block tags a
space, as cards._plain reads a section body; with no lead line, the section's first sentence, as before."""
from __future__ import annotations

from finlit.ask import cards


def test_the_lead_line_is_plain_text():
    raw = 'Defence production reached <b>a record</b> <span class="live-fig" data-k="x">₹1.78 lakh Cr</span> in FY26 &amp; <a href="/l">exports</a> grew.'
    assert cards.lead_text(raw, "ignored") == "Defence production reached a record ₹1.78 lakh Cr in FY26 & exports grew."


def test_a_block_tag_is_a_space_and_no_tag_survives():
    got = cards.lead_text("<p>Two parts.</p><p>Second&nbsp;part.</p>", "")
    assert got == "Two parts. Second\xa0part." or got == "Two parts. Second part."
    assert "<" not in got and ">" not in got


def test_with_no_lead_line_the_first_sentence_of_the_section():
    assert cards.lead_text("", "Zircon prices would show first. Power costs next.") == "Zircon prices would show first."
    assert cards.lead_text(None, "One sentence.") == "One sentence."
    assert cards.lead_text("  <span></span> ", "Falls back. Here.") == "Falls back."
