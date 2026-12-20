"""Task #817: an unlisted figure's quote must show its value as written, sign included ("Rs.1953", "152.180", "-6.8")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finlit.learn.unlisted import _quote_has  # noqa: E402


def test_written_forms_are_found():
    assert _quote_has("a loss of Rs.1953 crore", -1953)        # a loss reads as negative (#792 sign rule)
    assert _quote_has("crude steel 152.180 MT", 152.18)
    assert _quote_has("₹2,43,124 Cr", 243124)
    assert _quote_has("PAT −1,697.8", -1697.8)


def test_sign_and_part_numbers_are_not_accepted():
    assert not _quote_has("Total 3,00,61,781 2,80,26,362 -6.8", 6.8)
    assert not _quote_has("1,23,456", 23456)
    assert not _quote_has("v 12.5", 2.5)
    assert not _quote_has("1953.4 crore", 1953)
