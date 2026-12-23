"""23 Dec 2026: the exchanges send some characters as web codes ("ABB wins &#8377;271 crore order") and the site printed them as they came. A title is
decoded once, where it is read for display (feed.shown_title); the stored row keeps the exchange's own text."""
from datetime import date

import pytest

from finlit.auth.routes import feed_json
from finlit.feed import FILING_SOURCE, shown_title
from finlit.mailer import escape


@pytest.mark.parametrize("raw, shown", [
    ("ABB wins &#8377;271 crore order", "ABB wins ₹271 crore order"),
    ("ABB wins &#x20B9;271 crore order", "ABB wins ₹271 crore order"),
    ("Larsen &amp; Toubro", "Larsen & Toubro"),
    ("A &lt;b&gt;bold&lt;/b&gt; claim", "A <b>bold</b> claim"),          # plain text: pages and e-mails escape it
    ("Read &amp;lt;b&amp;gt; once", "Read &lt;b&gt; once"),              # decoded once, never in a loop
    ("&amp;#8377;5", "&#8377;5"),
    ("R&D spend; Q&A; Profit&notes; AT&T", "R&D spend; Q&A; Profit&notes; AT&T"),   # an ordinary "&" is left alone
    ("Crosses &#8", "Crosses…"), ("Proposes &#", "Proposes…"), ("Adds &#8377", "Adds…"),   # a title cut inside a code
    ("No codes here", "No codes here"), ("", ""), (None, None)])
def test_a_title_is_decoded_once(raw, shown):
    assert shown_title(raw) == shown


def test_a_decoded_tag_is_escaped_in_an_email():
    assert escape(shown_title("&lt;b&gt;")) == "&lt;b&gt;"


def row(title, category="Press Release", line=None):
    return dict(id=1, kind="news", title=title, symbol="ABB", company="ABB India Limited", source=FILING_SOURCE, link=None, item_date=date(2026, 12, 21),
                category=category, period=None, summary=None, auto=True, topic="orders", line=line, line_kind="Update" if line else None)


def test_the_feed_shows_the_character_and_keeps_the_cut_mark():
    long = "ABB India Limited has informed the Exchange regarding a press release dated December 21, 2026, titled \"ABB wins &#8377;271 crore order to supply"
    stored = f"Press Release: {long[:140]}"
    got = feed_json(row(stored, line="ABB wins &#8377;271 crore order to su"))
    assert "₹271 crore" in got["title"] and "&#" not in got["title"] and got["title"].endswith("…")
    assert got["line"] == "ABB wins ₹271 crore order to su"
    # a filing the line job has not reached: the line made on the spot is decoded too
    assert "&#" not in feed_json(row(stored))["line"]
    # a cut title that stays long enough is left for the page to mark (one "…", never two)
    amp = f"Press Release: {('Margin &lt; 5 per cent this year ' + 'x' * 140)[:140]}"
    assert not feed_json(row(amp))["title"].endswith("…") and "Margin < 5" in feed_json(row(amp))["title"]
    assert feed_json(row("Board meeting outcome"))["title"] == "Board meeting outcome"
