"""OWN-AI (22 Dec 2026): Learn pieces stored HTML-escaped are served as a reader sees them, and their words reach the relevance gate.

83 of 1,081 drilled no-key answers showed "&amp;" or "&gt;" to the member ("F&amp;O traders", "Oil &amp; Natural Gas Corporation"), and the
escaped "F&amp;O" hid SEBI's F&O finding from the gate and the on-topic guard as off its subject (TRD-20)."""
from __future__ import annotations

import json

from finlit.ask import ladder

LINK = "/learn/sectors/financial-services/exchange-and-data-platform?view=full&amp;tab=faq#faq"


def _read(text, cite):
    return ("search_documents", {"query": "q"}, json.dumps({"tool": "search_documents", "data": {"learn": [
        {"text": text, "doc": "Exchange and Data Platform", "heading": "Questions people ask", "cite": cite,
         "link": "/learn/sectors/financial-services/exchange-and-data-platform?view=full#faq"}]}}))


SEBI = _read("Yes. SEBI found that 87.7% of individual F&amp;O traders lost money in FY26. Their losses were ₹91,685 Cr, down from ₹1.12 lakh Cr.",
             "FinLit Learn: Exchange and Data Platform › Questions people ask › Do most F&amp;O traders lose money? · 22 Dec 2026")


def test_the_pieces_are_unescaped_once_and_the_link_is_left_as_it_is():
    got = ladder.plain_pieces([{"text": "Oil &amp; Natural Gas &gt; Coal India", "cite": "A &amp; B", "link": LINK, "rank": 2}, "not a piece"])
    assert got == [{"text": "Oil & Natural Gas > Coal India", "cite": "A & B", "link": LINK, "rank": 2}, "not a piece"]
    assert ladder.plain_pieces([{"text": "Already & plain"}]) == [{"text": "Already & plain"}]      # once: a plain "&" stays as it is
    assert ladder.plain_pieces(None) == []


def test_a_member_sees_f_and_o_and_the_finding_is_kept_on_its_subject():
    q = "What share of individual F&O traders lose money, according to SEBI?"
    lines, used = ladder.facts_of([SEBI], q)
    text = "\n".join(lines)
    assert used and "87.7% of individual F&O traders" in text and "Do most F&O traders lose money?" in text
    assert "&amp;" not in text and "&gt;" not in text
