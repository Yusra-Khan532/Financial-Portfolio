"""Task #504 (developer file 45, S14): the Top gainers note reads in plain words, with the day as the page writes it."""
from finlit.presets.api import gainers_heading


def test_gainers_heading_plain_words():
    assert gainers_heading(20, "2026-12-02") == "The 20 biggest rises among companies that joined an Advanced screen before 2 Dec."
    assert gainers_heading(1, "2026-11-05") == "The biggest rise among companies that joined an Advanced screen before 5 Nov."


def test_gainers_heading_none_without_rows():
    assert gainers_heading(0, "2026-12-02") is None
