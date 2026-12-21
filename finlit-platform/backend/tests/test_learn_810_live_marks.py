"""Task #810: the live converter marks a multiple as P/E or P/B only when its own words name it,
and never marks another level's median as this group's live median."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_live as L  # noqa: E402

FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / "A-S-construction-materials.json"


def _marker():
    f = json.loads(FACTS.read_text())
    c = next(c for c in f["companies"] if c.get("pb"))
    return L.Marker(L.Facts(f)), c["symbol"], f"{c['pb']:.1f}", f"{f['aggregate']['median_pe_ttm']:.1f}"


def test_debt_multiple_is_not_a_price_multiple():
    m, sym, pb, _ = _marker()
    assert "lv" not in m.mark_segment(f"Its net debt is {pb} times EBITDA.", "t", [sym, None])
    assert ":pb:" in m.mark_segment(f"It trades at {pb} times book value.", "t", [sym, None])


def test_other_levels_median_is_not_marked():
    m, sym, _, med = _marker()
    assert "lv" not in m.mark_segment(f"The industry median P/E is {med} times.", "t", [sym, None])
    assert "median_pe_ttm" in m.mark_segment(f"The sector's median P/E is {med} times.", "t", [sym, None])
    assert "median_pe_ttm" in m.mark_segment(f"The median P/E is {med} times.", "t", [sym, None])


def test_price_multiple_followed_by_growth_words_is_still_marked():
    f = json.loads(FACTS.read_text())
    c = next(c for c in f["companies"] if c.get("pe_ttm"))
    m = L.Marker(L.Facts(f))
    out = m.mark_segment(f"It trades at {c['pe_ttm']:.1f}× with sales growth of 4.3% a year.", "t", [c["symbol"], None])
    assert ":pe_ttm:" in out
    assert "lv" not in m.mark_segment(f"It is {c['pe_ttm']:.1f} times larger than its rival.", "t", [c["symbol"], None])


def test_three_letter_company_names_are_found():
    assert L.Facts.names_of("NCC Ltd") == ["NCC"]
    assert L.Facts.names_of("Abc Ltd") == []


def test_an_entity_semicolon_does_not_end_a_sentence():
    assert not L.SENT.search("Larsen &amp; Toubro trades at 30.1×")
    assert L.SENT.search("It rose; Toubro fell")


def test_names_of_two_words_match_in_any_case():
    f = json.loads(FACTS.read_text())
    f = dict(f, companies=[dict(f["companies"][0], symbol="LSIND", name="Ls Industries Ltd")] + f["companies"][1:])
    assert "LSIND" in L.Facts(f).companies_in("LS Industries trades at 3.0×", "")
