"""The KPI table never says a company did not print a figure (the coordinator, 27 Dec 2026: the registry's "not_printed" means FinLit's reader
found nothing; A13 counted 1,768 such blanks and none was checked against the page; A13 renames the code "not_found"; both read "not found in
the filing by FinLit"). Earlier: never says a company did not print a figure that is in its filing (the coordinator, 27 Dec 2026: "telling a member a bank
didn't print a figure that is in its filing is a false statement, and it's live").

The live registry's blank for HDFC Bank's gross NPA (read 27 Dec 2026) has reason "not_printed" and says: "Not read from the results filing of
17 Oct 2026: its format requires Gross NPA, so FinLit could not read the line by rules; the figure is in the filing." The table printed "not
printed in the filing" in the cell and "no filing kept" in the "filed in" column: both false. Now the cell says the figure is in that filing
and FinLit has not read it yet, and the "filed in" column names the filing kept and looked in. A figure the company really leaves out keeps its
words; "no filing kept" stays only when FinLit keeps none. Made-up figures beside the live wording."""
from __future__ import annotations

from finlit.ask import kpitable as KT

UNREAD = {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "kpi": "gnpa", "label": "Gross NPA", "value": None, "status": "not_filed",
          "reason": "not_printed", "why": "Not read from the results filing of 17 Oct 2026: its format requires Gross NPA, so FinLit could not read the "
                                          "line by rules; the figure is in the filing.",
          "document": {"kind": "Results filing", "filed": "2026-10-17", "link": "https://nsearchives.nseindia.com/x.pdf", "title": "t"}}
NOT_PRINTED = {"quarter": "Q2 FY27", "kpi": "casa", "value": None, "status": "not_filed", "reason": "not_printed",
               "why": "The investor presentation of 24 Oct 2026 does not print a CASA ratio.",
               "document": {"kind": "Investor presentation", "filed": "2026-10-24", "link": "https://nsearchives.nseindia.com/y.pdf"}}


def _filed(value, page=6):
    return {"quarter": "Q2 FY27", "kpi": "gnpa", "value": value, "valueText": f"{value:.2f}%", "unit": "%", "status": "filed",
            "document": {"kind": "Results filing", "filed": "2026-10-18", "page": page, "link": "https://nsearchives.nseindia.com/z.pdf"}}


def _old(value):
    return dict(_filed(value), quarter="Q1 FY27", document={"kind": "Results filing", "filed": "2026-07-18", "page": 6})


BLOCK = {"kpis": [{"id": "gnpa", "name": "Gross NPA", "definition": "Gross non-performing assets as a % of gross advances."}],
         "quarters": [{"quarter": "Q2 FY27"}, {"quarter": "Q1 FY27"}],
         "companies": [{"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "kpis": {"gnpa": [UNREAD, dict(UNREAD, quarter="Q1 FY27")]}},
                       {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd", "kpis": {"gnpa": [_filed(1.67), _old(1.97)]}},
                       {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "kpis": {"gnpa": [_filed(1.48), _old(1.49)]}}]}


def test_a_figure_finlits_reader_found_nothing_for_is_never_called_not_printed():
    assert KT._blank(UNREAD) == "not found in the filing by FinLit"
    assert KT._blank(NOT_PRINTED) == "not found in the filing by FinLit"               # decided by the code alone, never by the registry's words
    assert KT._blank(dict(UNREAD, reason="not_found", why="It may be printed there in a form FinLit doesn't read yet.")) == "not found in the filing by FinLit"
    assert KT._blank({"reason": "not_read"}) == "filing not read yet" and KT._blank({"reason": "no_document"}) == "no filing kept yet"


def test_the_filed_in_column_names_the_filing_a_blank_cell_was_looked_for_in():
    assert KT.kept_in(UNREAD) == "Results filing, filed 17 Oct 2026 (not found by FinLit)"
    assert KT.kept_in(NOT_PRINTED) == "Investor presentation, filed 24 Oct 2026 (not found by FinLit)"
    assert KT.kept_in({"reason": "not_read", "document": {"kind": "Investor presentation", "filed": "2026-10-24"}}) == \
        "Investor presentation, filed 24 Oct 2026 (not read yet)"
    assert KT.kept_in({"reason": "no_document"}) is None and KT.kept_in(_filed(1.0)) is None


def test_the_latest_quarter_table_says_it_for_hdfc_bank():
    c = KT.table_card(BLOCK, ["gnpa"], 1, ("named", None), "these companies", named=["HDFCBANK", "ICICIBANK", "KOTAKBANK"])
    row = next(l for l in c["text"].splitlines() if l.startswith("| HDFC Bank Ltd"))
    assert "not printed" not in row and "no filing kept" not in row
    assert row == ("| HDFC Bank Ltd | not found in the filing by FinLit | not worked out (one quarter not found in its filing) | "
                   "Results filing, filed 17 Oct 2026 (not found by FinLit) |")


def test_the_several_quarters_table_says_it_too():
    c = KT.table_card(BLOCK, ["gnpa"], 2, ("named", None), "these companies", named=["HDFCBANK", "ICICIBANK", "KOTAKBANK"])
    row = next(l for l in c["text"].splitlines() if l.startswith("| HDFC Bank Ltd"))
    assert "not printed" not in row and row.endswith("| Results filing, filed 17 Oct 2026 (not found by FinLit) |")
    assert "not worked out (quarters not found in their filings)" in row and "filed)" not in row


def test_the_change_says_whose_blank_it_is():
    # the coordinator's read of #2771 (27 Dec 2026): "not filed" only when no filing is kept; a quarter FinLit has not read is "not read yet";
    # a quarter the company does not print is "not printed"
    filed = _filed(1.2)
    assert KT.no_change(filed, UNREAD) == "not worked out (one quarter not found in its filing)"
    assert KT.no_change(filed, dict(NOT_PRINTED, kpi="gnpa")) == "not worked out (one quarter not found in its filing)"
    assert KT.no_change(filed, dict(UNREAD, reason="not_found")) == "not worked out (one quarter not found in its filing)"
    assert KT.no_change(filed, {"reason": "no_document"}) == "not worked out (one quarter not filed)"
    assert KT.no_change(filed, None) == "not worked out (one quarter not filed)"
    assert KT.no_change(filed, {"reason": "not_read", "document": {"kind": "Investor presentation"}}) == "not worked out (one quarter not read yet)"


def test_the_industry_reports_blank_never_says_not_printed_either():
    from finlit.kpireg import report as RP
    for code in ("not_printed", "not_found"):
        cell = RP._cell({"value": None, "reason": code})
        assert "not printed" not in cell and "not found by FinLit in the filings read" in cell
