"""The corrections to the Learn pack's text (scripts/learn_pack_errata.py, data/pack_errata.json) are in the committed pack, and the pack's B25
(mutual fund and SIP flows) prints November 2026's "All funds" net as AMFI's Grand Total.

Found by KC-1 (24 Dec 2026): the page showed -Rs 4,093 Cr; AMFI's report prints a Grand Total of -4,178.72 crore. The pack's figure is the Grand
Total without the close-ended ELSS row (net -86.01, its mobilised cell "-"). FinLit's stored series (mf_industry_months, from
mf_insights.parse_report) already held AMFI's figure; only the pack's written text was wrong."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import learn_pack_errata as errata  # noqa: E402

from finlit import mf_insights  # noqa: E402

# AMFI's monthly report for November 2026 (portal.amfiindia.com/spages/amnov2026repo.xls, released 10 Dec 2026): the net inflow of each part as
# mf_insights.parse_report reads it, in crore, and the Grand Total AMFI prints.
NOV_2026 = {("open", "equity"): 6929.26, ("open", "debt"): -28667.24, ("open", "hybrid"): 2783.43, ("open", "solution"): 185.05,
            ("open", "other"): 13920.6, ("close", "debt"): 756.20, ("close", "equity"): -86.01, ("interval", "debt"): 0.0}
NOV_2026_GRAND_TOTAL = -4178.72


def _b25() -> str:
    return next(ln for ln in errata.read_lines() if ln.startswith("B25|quick\t"))


def test_every_correction_is_in_the_committed_pack():
    _lines, done = errata.apply(errata.read_lines(), errata.load_errata())
    assert done and all(d.endswith("already applied") for d in done), done


def test_the_manifest_sha_is_the_packs_own():
    raw = errata.raw_of(errata.read_lines())
    assert json.loads(errata.MANIFEST.read_text(encoding="utf-8"))["sha256"] == hashlib.sha256(raw).hexdigest()


def test_amfis_parts_add_up_to_its_grand_total_only_with_the_close_ended_elss_row():
    tol = 0.006 * len(NOV_2026)                                        # each part is printed to 2 decimals (mf_insights._tolerance)
    assert sum(NOV_2026.values()) == pytest.approx(NOV_2026_GRAND_TOTAL, abs=tol)
    assert sum(v for k, v in NOV_2026.items() if k != ("close", "equity")) == pytest.approx(-4092.71, abs=tol)   # the pack's old -Rs 4,093 Cr
    assert mf_insights._num("-") is None and mf_insights._num("86.00729204") == pytest.approx(86.007, abs=1e-3)   # "-" is no figure, not zero


def test_b25_prints_amfis_grand_total_for_all_funds():
    b25 = json.loads(_b25().split("\t", 1)[1])
    text = json.dumps(b25, ensure_ascii=False)
    want = f"−₹{abs(round(NOV_2026_GRAND_TOTAL)):,} Cr"                 # −₹4,179 Cr
    assert "4,093" not in text
    assert text.count("4,179") == 3                                    # the tile, What changed and the category table
    glance = next(s for s in b25["sections"] if s["key"] == "glance")["body_html"]
    assert f"<small>All funds, net</small><b>{want}</b>" in glance
    brk = next(s for s in b25["sections"] if s["key"] == "brk")["body_html"]
    assert f"<b>{want}</b>" in brk and "do not add up to the total for all funds" in brk     # the table's rows are a selection, and it says so


def test_a_correction_applies_once_and_refuses_what_it_cannot_find():
    lines = ['X1|quick\t{"t":"net −₹4,093 Cr"}', 'X2|quick\t{"t":"other"}']
    e = [{"doc": "X1|quick", "old": "−₹4,093 Cr", "new": "−₹4,179 Cr", "why": "test"}]
    out, done = errata.apply(lines, e)
    assert out[0] == 'X1|quick\t{"t":"net −₹4,179 Cr"}' and out[1] == lines[1] and done == ["X1|quick: applied"]
    assert errata.apply(out, e)[1] == ["X1|quick: already applied"]
    with pytest.raises(ValueError):
        errata.apply(['X1|quick\t{"t":"something else"}'], e)
    with pytest.raises(ValueError):
        errata.apply(['X1|quick\t{"t":"−₹4,093 Cr and −₹4,093 Cr"}'], e)
