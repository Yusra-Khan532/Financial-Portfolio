"""Six more base pages whose Jul-Sep 2026 rows held the company's Apr-Jun 2026 quarter, found by the quarter check of 27 Dec 2026 (task #909):
every company figure quoted with a quarter's name compared with that company's stored quarters. Corrected through data/pack_errata.json,
each row from the company's results filing where FinLit holds a readable one (Venky's, Easy Trip Planners, Flair Writing, Highway
Infrastructure), else from FinLit's stored results (CMS Info Systems, VRL Logistics), and the group figures built on the rows with them."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import learn_pack_errata as errata  # noqa: E402


def _text(doc: str, view: str) -> str:
    line = next(ln for ln in errata.read_lines() if ln.startswith(f"{doc}|{view}\t"))
    return json.dumps(json.loads(line.split("\t", 1)[1]), ensure_ascii=False).replace('\\"', '"')


# doc -> (old Apr-Jun figures that must be gone from quick and full, a corrected row or line that must be in the quick view)
PAGES = {
    "A-B-fast-moving-consumer-goods--food-products--meat-products-including-poultry": (
        ["₹1,118 Cr</td>", "+215.8%", "₹3,898 Cr", "+46.1%"], '₹1,066 Cr</td><td class="kd-r"><span class="kd-up">+33.1%</span>'),
    "A-B-consumer-services--leisure-services--tour-travel-related-services": (
        ["₹135 Cr", "+18.4%", "₹5,571 Cr", "+13.2%"], '₹158 Cr</td><td class="kd-r"><span class="kd-up">+33.5%</span>'),
    "A-I-fast-moving-consumer-goods--household-products": (
        ["₹319 Cr", "+10.6%", "₹2,967 Cr", "−56.5%"], '₹340 Cr</td><td class="kd-r"><span class="kd-up">+6.0%</span>'),
    "A-I-services--transport-infrastructure": (
        ["₹303 Cr", "+170.9%", "₹18,145 Cr", "₹4,142 Cr"], '₹217 Cr</td><td class="kd-r"><span class="kd-up">+129.9%</span>'),
    "A-I-services--commercial-services-supplies": (
        ["₹635 Cr", "₹73,241 Cr", "₹2,350 Cr", "33 of 63"], '₹650 Cr</td><td class="kd-r"><span class="kd-up">+6.7%</span>'),
    "A-I-services--transport-services": (
        ["₹879 Cr", "+60.9%", "₹49,104 Cr", "₹2,928 Cr"], '₹962 Cr</td><td class="kd-r"><span class="kd-up">+20.7%</span>'),
}


def test_the_filings_give_the_corrected_rows():
    assert round((106601 / 80087 - 1) * 100, 1) == 33.1 and 106601 + 111838 == 218439                # Venky's, Rs lakh
    assert round((2091 + 382 + 952 - 1168) / 106601 * 100, 1) == 2.1
    assert round((1579.92 / 1183.39 - 1) * 100, 1) == 33.5                                             # Easy Trip, Rs mn
    assert round((38.05 + 11.29 + 39.94 - 100.28) / 1579.92 * 100, 1) == -0.7
    assert round((34012.21 / 32091.32 - 1) * 100, 1) == 6.0                                            # Flair, Rs lakh
    assert round((4225.25 + 131.03 + 1464.42 - 765.34) / 34012.21 * 100, 1) == 14.9
    assert round((2173.81 / 945.70 - 1) * 100, 1) == 129.9 and round((97.26 / 95.87 - 1) * 100, 1) == 1.4  # Highway Infrastructure, Rs mn
    assert round((110.91 + 14.68 + 8.19 - (2228.97 - 2173.81)) / 2173.81 * 100, 1) == 3.6
    assert round(3032.82 / 10) == 303 and round(111838 / 100) == 1118 and round(31924.90 / 100) == 319    # the old rows were Apr-Jun


def test_each_page_gives_jul_sep_and_the_old_figures_are_gone():
    for doc, (gone, row) in PAGES.items():
        q = _text(doc, "quick")
        assert row in q, doc
        for view in ("quick", "full"):
            t = _text(doc, view)
            for g in gone:
                assert g not in t, (doc, view, g)


def test_group_figures_follow_the_corrected_rows():
    assert "Profit grew at 1 of 2; the median company's sales grew 31.0%." in _text(
        "A-B-fast-moving-consumer-goods--food-products--meat-products-including-poultry", "quick")
    assert "the median company's sales grew 24.2%." in _text("A-B-consumer-services--leisure-services--tour-travel-related-services", "quick")
    assert "revenue rose 11.0% and net profit fell 58.1%." in _text("A-I-fast-moving-consumer-goods--household-products", "quick")
    assert "revenue rose 18.6% and net profit rose 13.5%. Profit grew at 4 of 11;" in _text("A-I-services--transport-infrastructure", "quick")
    assert "Profit grew at 34 of 63;" in _text("A-I-services--commercial-services-supplies", "quick")
    assert "the median company's sales grew 19.8%" not in _text("A-I-services--transport-services", "quick")


def test_no_full_view_compares_apr_jun_with_apr_jun_on_the_previous_quarter():
    """The stored quarters do not reproduce these pages' printed change on the previous quarter, so the sentence is taken out."""
    for doc in PAGES:
        f = _text(doc, "full")
        assert "On the previous quarter (Apr–Jun 2026), revenue moved" not in f, doc


def test_meat_products_names_whose_profit_growth_it_gives():
    q = _text("A-B-fast-moving-consumer-goods--food-products--meat-products-including-poultry", "quick")
    assert "net profit rose 16.1% at HMA Agro, the one in profit in both years" in q
    assert "Venky's results of 13 Nov 2026: revenue ₹1,066 Cr and profit ₹14.6 Cr, against a ₹26.5 Cr loss a year earlier." in q


def test_parent_pages_carry_the_corrected_sums_as_about_figures():
    assert "net profit rose about 30%. Profit grew at 243 of 519;" in _text("A-S-services", "quick")
    assert "net profit rose about 0.5%. Profit grew at 69 of 150;" in _text("A-M-fast-moving-consumer-goods", "quick")
    assert "about +9.6% without tobacco" in _text("A-S-fast-moving-consumer-goods", "full")
    assert "net profit rose about 5%. Profit grew at 18 of 41;" in _text("A-I-fast-moving-consumer-goods--food-products", "quick")
    assert 'about <span class="kd-up">+35%</span>' in _text("A-I-services--commercial-services-supplies", "quick")


def test_the_road_assets_page_gives_highway_infrastructures_jul_sep():
    t = _text("A-B-services--transport-infrastructure--road-assets-toll-annuity-hybrid-annuity", "quick")
    assert "<td>₹217 Cr, +129.9%</td><td>₹10 Cr, +1.4%</td>" in t and "₹303 Cr" not in t


def test_railway_wagons_page_gives_jupiters_profit_as_finlits_results_do():
    q = _text("A-B-capital-goods--industrial-manufacturing--railway-wagons", "quick")
    assert "<td>₹47.9 Cr, +2.8%</td>" in q and "46.2" not in q
    assert "<td>₹111 Cr, +72%</td>" in q and "+74%" not in q          # Texmaco: stored 111.33 against 64.63
