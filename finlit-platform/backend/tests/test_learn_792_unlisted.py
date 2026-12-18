"""Task #792 (FinLit AI plan A12a; the owner, 18 Dec 2026: "In the deep documents there should be also unlisted companies, not only listed
companies"): each deep report covers its unlisted players from a checked, source-cited file; the audit refuses a figure without its source, a
link on a host that may not source it, a price figure for a company that has no price, and an unlisted company linked to a stock page."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from finlit.learn import aspects, checks, pack, unlisted

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _file(**fig):
    f = {"company": "kia-india", "measure": "revenue_from_operations", "label": "Revenue from operations", "period": "FY2026",
         "period_end": "2026-03-31", "value": 1234.5, "unit": "rupees crore", "source_kind": "rating_rationale",
         "link": "https://www.icra.in/Rationale/ShowRationaleReport?Id=1", "page": 2, "quote": "Operating income 1,234.5"}
    f.update(fig)
    return {"doc_id": "x", "checked_on": "2026-12-18",
            "companies": [{"key": "kia-india", "name": "Kia India Private Limited", "cin": None, "basic_industry": "Passenger Cars & Utility Vehicles",
                           "ownership": ["foreign_owned"], "parent": "Kia Corporation", "what": "Makes cars in India.", "aliases": ["Kia India"],
                           "site": "kia.com"}],
            "figures": [f]}


def test_a_sourced_figure_passes_and_each_missing_part_is_refused():
    assert unlisted.validate(_file()) == []
    assert any("no quote" in e for e in unlisted.validate(_file(quote="")))
    assert any("not a number" in e for e in unlisted.validate(_file(value="about 1,200")))
    assert any("does not contain its value" in e for e in unlisted.validate(_file(quote="Operating income rose")))


def test_a_rating_agency_sources_an_unlisted_figure_only_as_a_rationale():
    assert "icra.in" in checks.REGULATED_DISCLOSURE and "icra.in" not in checks.OFFICIAL
    assert any("link host" in e for e in unlisted.validate(_file(source_kind="annual_report")))      # icra.in is not the company's site
    assert unlisted.validate(_file(source_kind="annual_report", link="https://www.kia.com/in/ar.pdf")) == []     # its own site
    assert unlisted.validate(_file(source_kind="industry_body", link="https://www.siam.in/x.pdf")) == []
    assert any("link host" in e for e in unlisted.validate(_file(link="https://unlistedzone.com/kia")))      # a dealer, never


def test_an_unlisted_company_never_gets_a_price_figure():
    assert any("no share price" in e for e in unlisted.validate(_file(measure="market_cap", label="Market value")))
    assert any("no share price" in e for e in unlisted.validate(_file(measure="pe", label="P/E")))


def test_the_audit_refuses_an_unlisted_company_linked_to_a_stock_page_or_marked_live():
    facts = {"unlisted": dict(_file(), status="ok")}
    ok = {"sections": [{"key": "cos", "body_html": '<h3>Kia India</h3><p>Revenue ₹1,234.5 Cr in FY2026 (<a href="https://www.icra.in/x">ICRA</a>).</p>'}],
          "aspects": {"unlisted": {"status": "covered", "section": "cos", "evidence": "Revenue"}}}
    assert deep_report_audit.unlisted_rules(ok, facts) == []
    bad = {"sections": [{"key": "cos", "body_html": '<h3>Kia India</h3><p><a class="kd-lk2" href="/stocks/KIA">Kia</a></p>'}]}
    assert any("stock page" in e for e in deep_report_audit.unlisted_rules(bad, facts))
    no_file = {"sections": [], "aspects": {"unlisted": {"status": "covered", "section": "peer", "evidence": "x"}}}
    assert any("no unlisted players" in e for e in deep_report_audit.unlisted_rules(no_file, {"unlisted": {"figures": []}}))


def test_unlisted_is_an_aspect_of_the_players_group_at_every_level():
    for level, ind in (("macro", None), ("sector", None), ("industry", "Banks"), ("sub", "Cement & Cement Products")):
        assert aspects.applicable(level, ind)["unlisted"]["group"] == "players"


@pytest.mark.parametrize("doc_id", sorted(pack.deep_ids()))
def test_every_published_deep_report_has_its_unlisted_file_and_it_is_valid(doc_id):
    data = unlisted.load(doc_id)
    assert data is not None, doc_id
    assert unlisted.validate(data) == []
    facts = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text("utf-8"))
    assert facts["unlisted"]["figures"] == data["figures"]


def test_an_industry_total_is_sourced_from_an_official_host_only():
    t = {"measure": "commercial_banks", "label": "Commercial banks in India", "period": "2025-03-31", "value": 139, "unit": "banks",
         "source_kind": "regulator_table", "link": "https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23639", "page": None,
         "quote": "139 commercial banks"}
    assert unlisted.validate(dict(_file(), totals=[t])) == []
    assert any("official host only" in e for e in unlisted.validate(dict(_file(), totals=[dict(t, link="https://www.icra.in/x")])))
    assert any("does not contain" in e for e in unlisted.validate(dict(_file(), totals=[dict(t, quote="many banks")])))


def test_a_figure_in_a_table_row_is_found_between_its_neighbours():
    assert unlisted._quote_has("PAT 466 505 343", 505) and not unlisted._quote_has("PAT 466 505 343", 50)
    assert unlisted._quote_has("TOTAL (CI+CII) 1,549,980,831 1,22,334", 1549980831)
