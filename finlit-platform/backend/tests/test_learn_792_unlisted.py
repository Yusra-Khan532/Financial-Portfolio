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


def test_a_company_is_placed_by_an_nse_basic_industry_the_a12b_loader_can_read():
    """The A12b loader (unlisted/store.place) skips a whole file whose company names a basic industry outside NSE's list (the Banks pilot's
    "Foreign Bank" stopped every per-industry file loading in the nightly job): refused where the file is written."""
    good = _file()
    assert unlisted.validate(good) == []
    for bad in ("Foreign Bank", "Life Insurance (Insurance)", ""):
        f = json.loads(json.dumps(good))
        f["companies"][0]["basic_industry"] = bad
        assert any("not an NSE basic industry" in e for e in unlisted.validate(f)), bad
    f = json.loads(json.dumps(good))
    f["companies"][0]["basic_industry"] = "Other Bank"
    assert unlisted.validate(f) == []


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


def test_a_figure_carries_its_sign_as_the_source_writes_it():
    """Task #817 (coordinator's rule, 18 Dec 2026): a minus sign, accounts' brackets and "a loss of" all read as negative; a sign that
    differs is refused; a table whose brackets hold shares says so; a loss-named measure is refused (the signed profit measure instead)."""
    from finlit.learn.unlisted import _quote_has, validate
    assert _quote_has("Profit after tax (PAT) Rs crore -1,091 (987)", -1091)          # minus sign
    assert _quote_has("Profit after tax (4,122) 26,283 (4,624) 23,609", -4624)       # accounts' brackets
    assert _quote_has("HFCL reported loss of Rs 232 crore on a total income of Rs 7,258 crore", -232)    # "a loss of"
    assert _quote_has("a loss of Rs.1953 crore", -1953) and _quote_has("crude 152.180 MT", 152.18)
    assert _quote_has("Profit after tax (PAT) was negative Rs 273 crore in fiscal 2026", -273)       # Crisil's "negative"
    assert not _quote_has("Profit after tax (4,122) 26,283 (4,624) 23,609", 4624)    # the sign differs
    assert not _quote_has("Total 3,00,61,781 2,80,26,362 -6.8", 6.8)
    assert not _quote_has("1,23,456", 23456)
    assert _quote_has("Bank borrowings 18.8 16.3 (38.6) (37.2) (36.9)", 36.9, "share")
    assert not _quote_has("Bank borrowings 18.8 16.3 (38.6) (37.2) (36.9)", 36.9)
    assert _quote_has("2024 -25 254.51 50.18 19.73 150.13 193.52 (13.54) 186.79", 13.54, "figure")
    data = {"companies": [{"key": "x", "name": "X Ltd", "what": "Makes things.", "ownership": ["private"]}],
            "figures": [{"company": "x", "measure": "net_loss", "label": "Loss", "period": "FY26", "unit": "₹ Cr", "value": 53,
                         "source_kind": "rating_rationale", "link": "https://www.careratings.com/a.pdf", "quote": "a loss of 53"}]}
    assert any("negative profit" in e for e in validate(data))


def test_brickworks_rationale_on_its_document_host_is_accepted_only_as_a_rationale_on_that_path():
    # the coordinator, 21 Dec 2026: brickworkratings.com links its rationales at bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationale... (seen there)
    link = "https://bcrisp.in///BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=225423"
    assert unlisted.validate(_file(link=link)) == []
    assert unlisted.validate(_file(link="https://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleReview?id=225838")) == []
    assert unlisted.validate(_file(link="https://bcrisp.in/Home/Index")), "any other bcrisp.in page is refused"
    assert unlisted.validate(_file(link="http://bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationaleInitial?id=1")), "https only"
    assert unlisted.validate(_file(link=link, source_kind="annual_report")), "a rationale host never sources another kind"
    assert "bcrisp.in" not in checks.REGULATED_DISCLOSURE and "bcrisp.in" not in checks.OFFICIAL          # not a general host anywhere
