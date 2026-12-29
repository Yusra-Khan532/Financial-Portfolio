"""The metals and mining deep report: Vedanta Aluminium Metal's share of the sector's value is the held figure, not an unfilled template
(the coordinator, 27 Dec 2026). Section 6 once read "holds {CO['VAML']['share_of_value_pct']}% of the sector's value"; the value is the same
7.1% the page already shows for VAML in its peer table, its risk section and its company card (prices of 20 Dec 2026), in the same live span.
"""
import re

from finlit.learn import pack

SPAN = '<span class="lv" data-lv="c:VAML:share_of_value_pct:1">7.1</span>%'


def test_vaml_share_is_the_held_value_in_the_live_span_and_no_template_is_left():
    doc = pack.doc("A-S-metals-mining", "full")
    peer = next(s for s in doc["sections"] if s["key"] == "peer")["body_html"]
    assert "Vedanta's demerger of 1 May 2026, and holds " + SPAN + " of the sector's value" in peer
    every = " ".join(s.get("body_html") or "" for s in doc["sections"])
    assert "share_of_value_pct']" not in every and not re.search(r"\{CO\[", every)
    assert every.count('data-lv="c:VAML:share_of_value_pct:1">7.1</span>') >= 2
