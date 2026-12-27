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
    hdfc = rows[0].strip("| ").split(" | ")                                                # Company | Net profit | Change on a year | ROE | Gross NPA
    assert hdfc[4] not in ("", "0", "0%", "0.00%") and not hdfc[4][0].isdigit()          # a reason, never a figure FinLit does not hold
    assert hdfc[1] == "₹18,641 Cr" and hdfc[3] == "14.6%"                                  # the company report's measures stand
    assert rows[2].strip("| ").split(" | ")[4] == "1.48%"                                   # Kotak's filed cell


def test_no_filed_gross_npa_at_all_keeps_the_measures_and_says_why_each_cell_is_blank():
    c = _card(set())
    rows = [l for l in c["text"].splitlines() if l.startswith("| ") and not l.startswith("| Company")]
    assert len(rows) == 5 and all(not r.strip("| ").split(" | ")[4][0].isdigit() for r in rows)


def test_without_the_company_measures_the_old_rule_holds():
    assert _card({"KOTAKBANK"}, measures={}) is None                     # nothing held for the table to stand on: the written answer


def test_companies_chosen_by_their_kpi_still_need_two_filed():
    assert _card({"KOTAKBANK"}, order=("high", None)) is None             # "highest gross NPA" with one filed figure is no ranking


# The live registry's blank for HDFC Bank's gross NPA (read 27 Dec 2026). The table said "not printed in the filing" and "no filing kept": both
# wrong. Decided by the reason code alone (#2771, the coordinator's second read): "not found in the filing by FinLit", and the filing is named.
UNREAD = {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "kpi": "gnpa", "label": "Gross NPA", "value": None, "status": "not_filed",
          "reason": "not_printed", "why": "Not read from the results filing of 17 Oct 2026: its format requires Gross NPA, so FinLit could not read the "
                                          "line by rules; the figure is in the filing.",
          "document": {"kind": "Results filing", "filed": "2026-10-17", "link": "https://nsearchives.nseindia.com/x.pdf", "title": "t"}}
NOT_PRINTED = {"quarter": "Q2 FY27", "kpi": "casa", "value": None, "status": "not_filed", "reason": "not_printed",
               "why": "The investor presentation of 24 Oct 2026 does not print a CASA ratio.",
               "document": {"kind": "Investor presentation", "filed": "2026-10-24", "link": "https://nsearchives.nseindia.com/y.pdf"}}


def test_a_line_in_the_filing_that_finlit_could_not_read_is_never_called_not_printed():
    assert KT._blank(UNREAD) == "not found in the filing by FinLit" and KT._blank(NOT_PRINTED) == "not found in the filing by FinLit"
    assert KT._blank({"reason": "no_document"}) == "no filing kept yet"


def test_the_filed_in_column_names_the_filing_a_blank_cell_was_looked_for_in():
    assert KT.kept_in(UNREAD) == "Results filing, filed 17 Oct 2026 (not found by FinLit)"
    assert KT.kept_in(NOT_PRINTED) == "Investor presentation, filed 24 Oct 2026 (not found by FinLit)"
    assert KT.kept_in({"reason": "no_document"}) is None


# The general case (the coordinator: "as a general card for any industry"): an industry the registry does not cover, or no KPI asked.
class _Conn:
    """The three reads largest_card makes: the group's members, their market values, their latest quarter and ROE."""
    def __init__(self, members, caps, scores):
        self.members, self.caps, self.scores = members, caps, scores

    async def fetch(self, sql, *a):
        if "FROM company_classification" in sql:
            return [{"symbol": s, "name": n} for s, n in self.members]
        if "FROM listing_quotes" in sql:
            return [{"symbol": s, "market_cap": c, "updated_at": __import__("datetime").datetime(2026, 12, 26, 18, 0)} for s, c in self.caps.items()
                    if s in a[0]]
        if "FROM scores" in sql:
            return [dict(r, symbol=s) for s, r in self.scores.items() if s in a[0]]
        raise AssertionError(sql)


PAINTS = [("ASIANPAINT", "Asian Paints Ltd"), ("BERGEPAINT", "Berger Paints (I) Ltd"), ("KANSAINER", "Kansai Nerolac Paints Ltd"),
          ("INDIGOPNTS", "Indigo Paints Ltd"), ("SHALPAINTS", "Shalimar Paints Ltd")]
PCAP = {"ASIANPAINT": 236730.0, "BERGEPAINT": 49502.0, "KANSAINER": 14439.0, "INDIGOPNTS": 5128.0, "SHALPAINTS": 875.0}
PSCORE = {"ASIANPAINT": {"roe": 22.26, "np": 1100.0, "yoy": -8.0, "qend": 20260930.0}, "BERGEPAINT": {"roe": 17.34, "np": 300.0, "yoy": 4.2, "qend": 20260930.0},
          "KANSAINER": {"roe": 8.88, "np": 120.0, "yoy": None, "qend": 20260930.0}}


def test_the_group_named_from_nse_industries_when_the_registry_does_not_cover_it():
    assert KT.any_group("the three largest paint companies by net profit and ROE")[:2] == ("basic_industry", "Paints")
    assert KT.any_group("Top 5 private banks with net profit")[:2] == ("basic_industry", "Private Sector Bank")     # the known groups first
    assert KT.any_group("the largest steel companies by ROE") is None            # Iron & Steel or Iron & Steel Products: never a guess
    assert KT.any_group("the largest companies by ROE") is None


def test_largest_is_read_only_with_a_size_a_group_and_a_company_measure():
    assert KT.asks_largest("Make a table of the three largest paint companies with their net profit and ROE")
    assert not KT.asks_largest("Which paint company is the best?")
    assert not KT.asks_largest("the three largest paint companies")                         # no measure asked
    assert not KT.asks_largest("Why did the three largest paint companies' net profit fall?")
    assert not KT.asks_largest("the three largest paint companies by net profit and dealer count")   # a measure FinLit does not hold


async def test_the_n_largest_paint_companies_with_their_latest_quarter_and_roe():
    c = await KT.largest_card(_Conn(PAINTS, PCAP, PSCORE), "Make a table of the three largest paint companies with their net profit and ROE")
    lines = c["text"].splitlines()
    # the answer first (the coordinator's read of #2784, point 5), the caption under the table
    assert lines[0] == ("Of the three largest paint companies by market value, Asian Paints earned the most in the Sep 2026 quarter (₹1,100 crore) "
                        "and Berger Paints (I)'s profit grew fastest (4.2%, of the two with a figure); Asian Paints earns the most on its "
                        "shareholders' money (ROE 22.3%).")
    assert lines[1] == "| Company | Market value | Net profit | Change on a year | ROE |"
    assert lines[3] == "| Asian Paints Ltd | ₹2.37 L Cr | ₹1,100 Cr | down 8.0% | 22.3% |"           # FinLit's house style for lakh crore
    assert lines[5].startswith("| Kansai Nerolac Paints Ltd | ₹14,439 Cr | ₹120 Cr | not worked out")
    assert lines[6] == ("The 3 largest paint companies (NSE basic industry: Paints) by market value (FinLit's nightly listing quotes, 26 Dec 2026); "
                        "net profit: the Sep 2026 quarter, and its change on the same quarter a year earlier; ROE: return on equity. "
                        "[FinLit company report, results and ratios]")
    assert c["kind"] == "largest" and [p["to"] for p in c["pages"]] == ["/stocks/ASIANPAINT", "/stocks/BERGEPAINT", "/stocks/KANSAINER"]


async def test_fewer_than_two_with_the_measure_gives_no_card():
    one = {"ASIANPAINT": PSCORE["ASIANPAINT"]}
    assert await KT.largest_card(_Conn(PAINTS, PCAP, one), "the three largest paint companies by net profit") is None


async def test_the_card_chain_gives_it_for_an_industry_the_registry_does_not_cover():
    from finlit.ask import cards, companies
    from test_ask import FakeGateway
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    gw = FakeGateway({"/api/stocks/search-index": {"rows": [[s, n] for s, n in PAINTS]}})
    c = await cards.kpi_card(gw, _Conn(PAINTS, PCAP, PSCORE), "Make a table of the three largest paint companies with their net profit and ROE")
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    assert c and c["kind"] == "largest" and c["text"].startswith("Of the three largest paint companies by market value")


def test_unread_cells_say_not_read_yet_and_one_line_names_whose_filings_hold_the_figure():
    def filed(v):
        return {"quarter": "Q2 FY27", "kpi": "gnpa", "value": v, "valueText": f"{v:.2f}%", "unit": "%", "status": "filed",
                "document": {"kind": "Results filing", "filed": "2026-10-24", "page": 15}}
    block = {"kpis": [{"id": "gnpa", "name": "Gross NPA", "definition": "Gross non-performing assets as a % of gross advances.", "requiredByFormat": True}],
             "quarters": [{"quarter": "Q2 FY27"}, {"quarter": "Q1 FY27"}],
             "companies": [{"symbol": s, "name": n, "kpis": {"gnpa": [UNREAD]}} for s, n in
                           (("HDFCBANK", "HDFC Bank Ltd"), ("ICICIBANK", "ICICI Bank Ltd"), ("AXISBANK", "Axis Bank Ltd"))]
                          + [{"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "kpis": {"gnpa": [filed(1.04)]}}]}
    caps = {"HDFCBANK": 4.0, "ICICIBANK": 3.0, "KOTAKBANK": 2.0, "AXISBANK": 1.0}
    c = KT.table_card(block, ["gnpa"], 1, ("size", 5), "private sector banks", caps, measures=MEASURES, mids=["net_profit", "roe"])
    lines = c["text"].splitlines()
    assert lines[3].endswith("| not found yet |") and lines[5].endswith("| 1.04% |")       # by the reason code alone (#2784 point 6)
    assert ("HDFC Bank, ICICI Bank and Axis Bank's results filings of 17 Oct 2026 hold the Gross NPA, which the filing's format requires; FinLit "
            "hasn't read them there yet. [FinLit KPI registry]") in lines
    # a KPI no rule requires there: never "holds", only that FinLit hasn't found it
    block["kpis"][0]["requiredByFormat"] = False
    c2 = KT.table_card(block, ["gnpa"], 1, ("size", 5), "private sector banks", caps, measures=MEASURES, mids=["net_profit", "roe"])
    assert ("FinLit hasn't found the Gross NPA in HDFC Bank, ICICI Bank and Axis Bank's results filings of 17 Oct 2026. [FinLit KPI registry]"
            in c2["text"].splitlines()) and " hold" not in c2["text"]
    assert sum("17 Oct 2026" in l for l in lines) == 1 and "Gross NPA, Q2 FY27: copied from each company's results filing: Kotak Mahindra Bank " \
        "(filed 24 Oct 2026, p.15). [FinLit KPI registry]" in lines
