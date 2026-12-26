"""A live fault (the coordinator, 26 Dec 2026): "What is a stock?" gave Inventory, "What is security?" Collateral, "What is interest?" the
interest coverage ratio. Everyday words now get the meaning a beginner has in mind (cards.EVERYDAY), an entry's exact name never loses to
another entry's alias (cards.glossary_index takes names first, then aliases, then the short forms in a name's brackets), and "Inventory" is
reached by its own name or by stock-in-trade / stock on the balance sheet. One pass of "What is X?" over every Glossary name, bracketed short
form and alias (4,131 forms) changed 93 answers: 45 fixed, 48 by choice (the coordinator's words, OWN-AI's list of plain words and site labels, and an exact name over another entry's alias); no other right answer lost; the cases are pinned below."""
from __future__ import annotations

import pytest

from finlit.ask import cards


@pytest.mark.parametrize("q, want", [
    ("What is a stock?", "Stock (share)"), ("what are stocks", "Stock (share)"), ("meaning of stock", "Stock (share)"),
    ("What is security?", "Securities"), ("What are securities?", "Securities"), ("What is interest?", None),
    ("What is inventory?", "Inventory (stock)"), ("What is stock-in-trade?", "Inventory (stock)"), ("What is stock on the balance sheet?", "Inventory (stock)"),
    ("What is a share?", "Stock (share)"), ("What is interest coverage?", "Interest coverage ratio"),
    ("What is gross margin?", "Gross profit margin"), ("What is a term deposit?", "Fixed deposit"), ("What is a term loan?", "Term loan"),
    ("What is other income?", "Other income"), ("What are per-share figures?", "Per-share figures"), ("What is a leverage ratio?", "Leverage multiple"),
    ("What is industry breadth?", "Stocks rising (industry breadth)"), ("What is PCA?", "Prompt corrective action (PCA)"),
    ("What is Sharpe?", "Sharpe ratio"), ("What is cash?", "Cash and cash equivalents"), ("What is a swap?", "Interest rate swap"),
    # OWN-AI's list: the investor meaning, or no card for a plain word or a site label
    ("What is profit?", "Net income (net profit, PAT)"), ("What is turnover?", "Revenue (sales)"), ("What is a call?", "Option (call and put)"),
    ("What is a put?", "Option (call and put)"), ("What is an offer?", None), ("What is a sponsor?", None), ("What are reserves?", None),
    ("What is delisting?", None), ("What is MoM?", None), ("What is price?", None), ("What is sovereign?", None), ("What is a gap?", None),
    ("What is a share?", "Stock (share)"), ("What is a bond?", "Bond"), ("What is a spread?", "Bid-ask spread"),
])
def test_what_a_beginner_means(q, want):
    t = cards.define_term(q)
    assert (t or {}).get("term") == want, q


def test_an_exact_name_wins_over_another_entrys_alias():
    idx = cards.glossary_index()
    assert idx[cards._gkey("other income")]["term"] == "Other income"
    assert idx[cards._gkey("stock")]["term"] == "Stock (share)"
    assert idx[cards._gkey("Nifty 500, Midcap 150, Smallcap 250")]["term"] == "Broad market indices (Nifty 500, Midcap 150, Smallcap 250)"
