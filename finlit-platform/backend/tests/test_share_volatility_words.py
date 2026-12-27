"""The share Volatility metric says what it is (coordinator, 27 Dec 2026, PR #2759).

Volatility is the standard deviation of daily price moves, restated as a yearly
figure. "How much the price swings in a year" reads as the range over a year,
which it is not. The screener's three copies carry the same words as the fund
page's NAV volatility line.
"""
import json
from pathlib import Path

from finlit.screener import catalog

ROOT = Path(__file__).resolve().parents[2]
WORDS = "How much the price moves from day to day, as a yearly figure"


def test_the_catalog_volatility_metric_says_day_to_day_as_a_yearly_figure():
    assert catalog.BY_KEY["volatility"].say.rstrip(".") == WORDS


def test_the_preset_words_and_the_list_key_carry_the_same_line():
    words = (ROOT / "backend/finlit/presets/screener_words.json").read_text(encoding="utf-8")
    key = (ROOT / "frontend/src/components/screener/presets/listKey.tsx").read_text(encoding="utf-8")
    json.loads(words)
    for text in (words, key):
        assert WORDS in text
        assert "swings in a year" not in text
