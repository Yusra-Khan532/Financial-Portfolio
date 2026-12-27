"""Row 24 of the owner's 35 ("Make me a simple table of the five largest private banks with their latest net profit, ROE and gross NPA."), the
coordinator's decision of 27 Dec 2026: "the N largest companies of a kind on these measures" is an ordinary question a member asks. The KPI
table card (ask/kpitable.py) gave no card unless two of the companies had a filed gross NPA; on the live registry today only Kotak Mahindra Bank
has one among the five largest (A13: no usable cell for HDFC Bank), so the whole question fell to an off-subject Learn line. When the companies
are chosen by size and the company measures asked are held, the table now stands: each blank KPI cell gives its reason, never 0, never left out.
Made-up figures."""
from __future__ import annotations

from finlit.ask import kpitable as KT
from test_kpi_table_grid_m9 import GNPA, MEASURES, PCAPS
from test_kpi_table_m6 import ENDS, PRIVATE, _block, _v


def _card(filed, measures=MEASURES, order=("size", 5)):
    vals = [_v(s, "gnpa", e, x) for s, xs in GNPA.items() if s in filed for e, x in zip(ENDS, xs)]
    return KT.table_card(_block(PRIVATE, vals), ["gnpa"], 1, order, "private sector banks", PCAPS, measures=measures, mids=["net_profit", "roe"])


def test_one_bank_with_a_filed_gross_npa_still_gives_the_five_largest_with_the_blanks_explained():
    c = _card({"KOTAKBANK"})
    assert c is not None
    rows = [l for l in c["text"].splitlines() if l.startswith("| ") and not l.startswith("| Company")]
    assert [r.split(" | ")[0][2:] for r in rows] == ["HDFC Bank Ltd", "ICICI Bank Ltd", "Kotak Mahindra Bank Ltd", "Axis Bank Ltd", "Yes Bank Ltd"]
    hdfc = rows[0].split(" | ")
    assert hdfc[1] not in ("", "0", "0%", "0.00%") and not hdfc[1][0].isdigit()          # a reason, never a figure FinLit does not hold
    assert hdfc[3] == "₹18,641 Cr" and hdfc[5] == "14.6%"                                  # the company report's measures stand
    assert rows[2].split(" | ")[1] == "1.48%"                                               # Kotak's filed cell


def test_no_filed_gross_npa_at_all_keeps_the_measures_and_says_why_each_cell_is_blank():
    c = _card(set())
    rows = [l for l in c["text"].splitlines() if l.startswith("| ") and not l.startswith("| Company")]
    assert len(rows) == 5 and all(not r.split(" | ")[1][0].isdigit() for r in rows)


def test_without_the_company_measures_the_old_rule_holds():
    assert _card({"KOTAKBANK"}, measures={}) is None                     # nothing held for the table to stand on: the written answer


def test_companies_chosen_by_their_kpi_still_need_two_filed():
    assert _card({"KOTAKBANK"}, order=("high", None)) is None             # "highest gross NPA" with one filed figure is no ranking


# The live registry's blank for HDFC Bank's gross NPA (read 27 Dec 2026): the line IS in the results filing, FinLit could not read it by rules.
# The table said "not printed in the filing" and "no filing kept": both wrong. The cell says the figure is in the filing, and names it.
UNREAD = {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "kpi": "gnpa", "label": "Gross NPA", "value": None, "status": "not_filed",
          "reason": "not_printed", "why": "Not read from the results filing of 17 Oct 2026: its format requires Gross NPA, so FinLit could not read the "
                                          "line by rules; the figure is in the filing.",
          "document": {"kind": "Results filing", "filed": "2026-10-17", "link": "https://nsearchives.nseindia.com/x.pdf", "title": "t"}}
NOT_PRINTED = {"quarter": "Q2 FY27", "kpi": "casa", "value": None, "status": "not_filed", "reason": "not_printed",
               "why": "The investor presentation of 24 Oct 2026 does not print a CASA ratio.",
               "document": {"kind": "Investor presentation", "filed": "2026-10-24", "link": "https://nsearchives.nseindia.com/y.pdf"}}


def test_a_line_in_the_filing_that_finlit_could_not_read_is_never_called_not_printed():
    assert KT._blank(UNREAD) == "in the results filing of 17 Oct 2026, not read by FinLit yet"
    assert KT._blank(NOT_PRINTED) == "not printed in the filing"                        # a figure the company really leaves out keeps its words
    assert KT._blank({"reason": "no_document"}) == "no filing kept yet"


def test_the_filed_in_column_names_the_filing_a_blank_cell_was_looked_for_in():
    assert KT.kept_in(UNREAD) == "Results filing, filed 17 Oct 2026 (not read yet)"
    assert KT.kept_in(NOT_PRINTED) == "Investor presentation, filed 24 Oct 2026"           # looked in, and the company does not print it
    assert KT.kept_in({"reason": "no_document"}) is None
