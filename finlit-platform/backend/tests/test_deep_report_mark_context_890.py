"""Task #890 follow-up (the coordinator's [launch] item of 22 Dec 2026): the audit fails a report whose live figure (c:<SYMBOL>:<metric>) is
written into another company's clause or another measure's words: it shows that other company's figure, or another measure, every night after,
though the number matched the day it was written. Made-up companies; the patterns are the four found on main (Cement, Private Sector Bank,
Tour & Travel, Fintech) and the correct pages the check must leave alone."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit as A  # noqa: E402

FACTS = {"companies": [{"symbol": "ALPHACEM", "name": "Alpha Cement Ltd"}, {"symbol": "BETACEM", "name": "Beta Cements Ltd"},
                       {"symbol": "GAMMA", "name": "Gamma Holdings Ltd"}, {"symbol": "DELTAB", "name": "Delta Bank Ltd"},
                       {"symbol": "OMEGAB", "name": "The Omega and Kappa Bank Ltd"}, {"symbol": "SUNPH", "name": "Sunrise Pharmaceutical Industries Ltd"},
                       {"symbol": "SUNPA", "name": "Sunrise Pharma Advanced Research Ltd"}, {"symbol": "ZETA", "name": "Zeta Travels Ltd"}]}


def lv(key: str, text: str) -> str:
    return f'<span class="lv" data-lv="{key}">{text}</span>'


def doc(*paras: str, key: str = "bs") -> dict:
    return {"doc_id": "X", "sections": [{"key": key, "lead": "", "body_html": "".join(paras)}]}


def errors(*paras: str) -> list:
    return A.mark_context(doc(*paras), FACTS)


def test_a_figure_in_another_companys_bracket_is_caught():
    # Cement: Beta's net debt ratio written with Alpha's live P/B (the numbers matched the day it was written)
    e = errors(f"<p>Alpha Cement (0.65, 2.9×), Beta Cements (0.49, {lv('c:ALPHACEM:pb:1', '2.5')}×) and Gamma Holdings (0.38, 2.2×) sit in the middle.</p>")
    assert len(e) == 1 and "ALPHACEM" in e[0] and "BETACEM" in e[0]


def test_a_figure_in_another_companys_place_in_a_list_is_caught():
    # Private banks: the second bank's P/B written with the first bank's mark
    e = errors(f"<p>Two trade below book: Delta Bank ({lv('c:DELTAB:pb:2', '0.92')}×), Omega and Kappa Bank ({lv('c:DELTAB:pb:2', '0.92')}×).</p>")
    assert len(e) == 1 and "OMEGAB" in e[0]


def test_another_measure_of_another_company_is_caught_and_a_live_figure_in_a_group_sum_too():
    e = errors(f"<p>Gamma Holdings' revenue fell from ₹38 Cr in FY25 to ₹{lv('c:ZETA:market_cap:0', '18')} Cr in FY26.</p>",
               f"<p>Banking software (Alpha Cement and Beta Cements) at ₹{lv('c:ZETA:market_cap:2l', '0.08')} lakh Cr.</p>")
    assert len(e) == 2


def test_a_figure_beside_another_measures_words_is_caught_and_its_own_measure_passes():
    e = errors(f"<p>Beta Cements has net debt to operating profit of {lv('c:BETACEM:pb:1', '2.5')}×.</p>")
    assert len(e) == 1 and "debt" in e[0]
    assert errors(f"<p>Beta Cements earns an ROE of 9.9% at {lv('c:BETACEM:pe_ttm:1', '64.4')}× and trades at {lv('c:BETACEM:pb:2', '2.10')}× book.</p>") == []


def test_correct_pages_pass():
    assert errors(  # each company with its own figure, Indian-format numbers, "and" after a figure, a range, a pronoun, a heading
        f"<p>Alpha Cement is worth ₹{lv('c:ALPHACEM:market_cap:0g', '16,440')} Cr ({lv('c:ALPHACEM:share_of_value_pct:1', '18.2')}%) and "
        f"Beta Cements ₹11,957 Cr (13.2%).</p>",
        f"<p>Beta Cements trades at 28.8× and Alpha Cement at {lv('c:ALPHACEM:pe_ttm:1', '29.9')}×, both above the median.</p>",
        f"<p>The smaller makers Alpha Cement, Beta Cements and Gamma Holdings trade between {lv('c:ALPHACEM:pe_ttm:1', '13.3')}× and "
        f"{lv('c:GAMMA:pe_ttm:1', '22.0')}× earnings.</p>",
        f"<p>It is {lv('c:ALPHACEM:share_of_value_pct:1', '65.0')}% of the value, against 2.8% at Beta Cements.</p>",
        f"<h3>Zeta Travels</h3><p>A tour operator with a stake in Gamma Holdings; worth ₹{lv('c:ZETA:market_cap:0g', '7,793')} Cr.</p>",
        f"<p>Sunrise Pharma is the largest at ₹{lv('c:SUNPH:market_cap:0g', '5,06,452')} Cr.</p>",
        f"<p>Alpha Cement is worth ₹29,465 Cr and Beta Cements ₹{lv('c:BETACEM:market_cap:0g', '15,426')} Cr.</p>") == []


def test_the_audit_runs_it():
    import inspect
    assert "mark_context(doc, facts)" in inspect.getsource(A.run)
