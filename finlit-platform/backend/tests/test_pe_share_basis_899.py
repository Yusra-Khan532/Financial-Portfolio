"""22 Dec 2026 (for #899, the coordinator after RESULTS-READER's proof): FinLit's P/E is market value over the last four quarters' attributable profit.
The market value counts every listed share, including those held by the company's own trusts, which a filed EPS leaves out (M&M's Mar 2026 quarter:
EPS filed 41.77, stored 37.53), so the P/E says its share basis wherever its basis is explained: the P/E tile's long note and the screener's text."""
from finlit import snapshot
from finlit.screener import catalog

WORDS = ("P/E: market value ÷ last four quarters' profit attributable to shareholders; share count as listed, including any shares held by the "
         "company's own trusts.")


def _pl_q(profits):
    return {"periods": ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "rows": {"net_profit": profits}}


def test_the_pe_note_states_the_share_basis_in_the_coordinators_words():
    assert snapshot.PE_SHARE_BASIS == WORDS
    values, notes = snapshot._fallback_valuation(1000.0, {}, _pl_q([10.0, 10.0, 10.0, 20.0]), {}, {}, set())
    assert values["pe"] == 20.0
    assert notes["pe"].endswith(WORDS) and "market cap Rs 1,000 Cr divided by the last four quarters' net profit" in notes["pe"]


def test_no_pe_no_share_basis_note():
    values, notes = snapshot._fallback_valuation(1000.0, {}, _pl_q([-10.0, 5.0, 2.0, 1.0]), {}, {}, set())
    assert "pe" not in values and "pe" not in notes                     # a four-quarter loss: no P/E, nothing to explain


def test_the_screener_says_the_same_share_basis():
    assert catalog.BY_KEY["pe"].say.endswith("share count as listed, including any shares held by the company's own trusts.")
