"""Task #660 part R (22-3): the FII & DII page says "₹ Cr", never "crore". The source notes ("covers") and the disclaimer this module sends are shown
on the page as they are, so they say "₹ Cr" too (they said "Rs crore")."""
import inspect
from datetime import date

from finlit import flows


def test_the_fii_source_note_says_cr():
    out = flows.notes_for([], [], {}, None, {}, date(2026, 12, 17))
    fii = next(o for o in out if o["id"] == "fii")
    assert "₹ Cr" in fii["covers"] and "crore" not in fii["covers"].lower()


def test_no_rs_crore_in_what_the_page_shows():
    # the DII note and the disclaimer are built inside notes_for and build from a live store; their wording is checked in the source
    for fn in (flows.notes_for, flows.build):
        src = inspect.getsource(fn)
        assert "Rs crore" not in src, fn.__name__
    assert "in ₹ Cr, or worked out from them as described" in inspect.getsource(flows.build)
