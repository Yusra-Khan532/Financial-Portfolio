"""Task #923 (RESULTS-READER): the profit and loss of a results filing read by rules, every figure tied to the filing's own totals."""
import json
from pathlib import Path

import pytest
from datetime import date

from finlit.normalize import statements
from finlit.resultsread import pl, proof

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
CR, LAKH = 1e7, 1e5


def _text(name):
    return (FIX / name).read_text(encoding="utf-8")


def _lt():
    return json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


def _by_basis(tables):
    return {t["basis"]: t for t in tables}


# ------------------------------------------------------------------------------------------------ pieces
@pytest.mark.parametrize("head,unit", [
    ("(₹ in crore, except per share data)", "crore"), ("Crore\nYear ended", "crore"), ("(Rs. in lakhs)", "lakh"), ("Rs. in Lacs", "lakh"),
    ("(₹ in million)", "million"), ("Amount in ₹ '000", "thousand"), ("₹ Cr.", "crore"), ("(Amount in ₹)\n", "rupee"),
])
def test_the_unit_is_read_from_the_head(head, unit):
    assert pl.unit_of(head)[1] == unit


def test_a_count_in_lakhs_is_not_the_amounts_unit():
    # Hero MotoCorp, Jun 2026: the head names no amount unit, only the vehicles sold "(In Lakhs)"
    assert pl.unit_of("Un-audited Audited\n1 No. of Two wheelers sold (In Lakhs) 16.77 17.14") is None
    assert pl.unit_of("(₹ in crore)\nSales volume (lakh units) 12.10") == (1e7, "crore")


def test_no_unit_is_no_unit():
    assert pl.unit_of("STATEMENT OF RESULTS FOR THE QUARTER") is None


def test_a_row_splits_into_label_and_figures():
    assert pl.split_row("(c) Changes in inventories (45.20) 30.15 -") == ("(c) Changes in inventories", ["(45.20)", "30.15", "-"])
    # "(refer note 4)" is part of the label: its "4)" is not a figure
    assert pl.split_row("4 Exceptional items (refer note 4) (25.00) - 40.00") == ("4 Exceptional items (refer note 4)", ["(25.00)", "-", "40.00"])
    assert pl.split_row("Revenue from operations 5,10,230.00 4,75,120.00")[1] == ["5,10,230.00", "4,75,120.00"]


def test_printed_figures_become_values():
    assert pl.value_of("(45.20)") == (-45.2, 2)
    assert pl.value_of("5,10,230.00") == (510230.0, 2)
    assert pl.value_of("-") == (None, 0)
    assert pl.value_of("NIL") == (None, 0)
    assert pl.value_of("1,234") == (1234.0, 0)


@pytest.mark.parametrize("label,key", [
    ("(a) Revenue from operations", "revenue"), ("b) Other income (net)", "other_income"), ("Total income (1+2)", "total_income"),
    ("Total comprehensive income (7+8)", None), ("e) Finance costs", "finance"),
    ("b) Finance cost of financial services business and finance lease activity", None),
    ("Depreciation, amortisation, impairment and obsolescence", "depreciation"), ("Total expenses", "total_expenses"),
    ("3 Profit before exceptional items and tax (1-2)", "pre_exc"), ("4 Exceptional items (loss)", "exceptional"),
    ("5 Profit/(loss) before tax (3+4)", "pbt"), ("Total tax expense", "tax_total"), ("(a) Current tax", "tax_current"),
    ("7 Net profit/(loss) after tax (5-6)", "pat"), ("Net profit for the period (5-6)", "pat"),
    ("Profit for the period from continuing operations", "pat_cont"), ("Profit from discontinued operations after tax", "discontinued"),
    ("Attributable to: Owners of the Company", "owners"), ("Non-controlling interests", "nci"),
    ("8 Share in profit/(loss) after tax of joint ventures/associates (net)", "associates"),
    ("Share of profit of associates and joint ventures", "associates"),
    ("10 Paid-up equity share capital (face value of share: 2 each)", "capital"), ("(a) Basic EPS ( )", "eps_basic"),
    ("(b) Diluted (₹)", "eps_diluted"), ("Basic and diluted (Rs.)", "eps_basic"),
    ("Items that will not be reclassified to profit or loss", None), ("Other comprehensive income", None), ("Other equity", None),
    # from the real filings read on 22 Dec 2026
    ("b) Non - controlling interest", "nci"), ("Total exceptional items [ 6(a) to 6(e)]", "exceptional"),
    ("b) Current tax in relation to earlier years", "tax_earlier"), ("9 Net Profit/ {Loss) for the period [7-8]", "pat"),
    ("9. Net profit after tax before share of profit/(loss) from associates (7-8)", "pat_pre"),
    ("Group Consolidated Net Profit (A)", "pat"), ("- - 12. Paid-up equity share capital (face value of ₹ 2/- each)", "capital"),
    ("- 3. Total income (1+2)", "total_income"),
])
def test_labels_are_classified(label, key):
    assert pl.classify(label) == key


def test_the_face_value_is_read_without_the_rupee_sign():
    assert pl.face_value("Paid-up equity share capital (face value of share:  2 each)") == 2.0
    assert pl.face_value("(Face value of ₹ 10 each)") == 10.0
    assert pl.face_value("equity shares of Rs. 5 each") == 5.0


def test_column_dates_split_across_lines_are_paired():
    head = "Year ended\nSeptember 30, June 30, September 30, September 30, September 30, March 31,\n2026\n[Reviewed]\n2026\n[Reviewed]\n2025\n" \
           "[Reviewed]\n2026\n[Reviewed]\n2025\n[Reviewed]\n2026\n[Audited]\n"
    got = [d.isoformat() for _, d in pl.split_dates(head)]
    assert got == ["2026-09-30", "2026-06-30", "2025-09-30", "2026-09-30", "2025-09-30", "2026-03-31"]
    assert pl.split_dates("September 30, June 30, March 31,\n2026 2025\n") == []      # counts differ: never guessed


# ------------------------------------------------------------------------------------------------ synthetic tables
def test_a_standalone_table_ties_in_every_column():
    (tab,) = pl.read([_text("xyz_q2fy27_standalone_SYNTHETIC.txt")])
    assert tab["basis"] == "standalone" and tab["unit"] == "crore" and tab["faceValue"] == 10.0
    assert [c["kind"] for c in tab["columns"]] == ["Q", "Q", "Q", "H1", "H1", "FY"]
    assert tab["counts"]["dropped"] == 0 and not tab["dropped"]
    for col in tab["columns"]:
        assert all(col["ties"].values()), col["ties"]
    q = tab["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(4512.30 * CR)
    assert q["expenses"] == pytest.approx(3776.80 * CR)
    assert q["exceptionalItemsBeforeTax"] == pytest.approx(-25.0 * CR)
    assert q["changesInInventories"] == pytest.approx(-45.20 * CR)
    assert q["profitLossForPeriod"] == q["profitOrLossAttributableToOwners"] == pytest.approx(595.35 * CR)
    assert q["eps"] == 23.81 and q["dilutedEps"] == 23.79 and q["shares"] == 250_000_000
    # a column printed "-" for the exceptional items holds 0, as FinEdge stores it
    assert tab["columns"][1]["row"]["exceptionalItemsBeforeTax"] == 0.0


def test_a_consolidated_table_in_lakhs_ties_owners_and_associates():
    (tab,) = pl.read([_text("xyz_q2fy27_consolidated_SYNTHETIC.txt")])
    assert tab["basis"] == "consolidated" and tab["unit"] == "lakh"
    q = tab["columns"][0]
    assert q["ties"] == {"income": True, "expenses": True, "pbt": True, "pat": True, "owners": True, "eps": True}
    assert q["row"]["revenueFromOperations"] == pytest.approx(510230.00 * LAKH)
    assert q["row"]["profitOrLossOfAssociates"] == pytest.approx(1200.00 * LAKH)
    assert q["row"]["profitOrLossAttributableToOwners"] == pytest.approx(65100.00 * LAKH)
    assert q["row"]["taxExpense"] == pytest.approx(22400.00 * LAKH)          # current + deferred: no total line printed
    assert q["row"]["eps"] == 26.04


def test_a_figure_that_does_not_tie_is_dropped_with_its_reason():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("(a) Revenue from operations      4,512.30", "(a) Revenue from operations      4,521.30")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["income"] is False
    assert "revenueFromOperations" not in col["row"] and "otherIncome" not in col["row"]
    assert col["row"]["income"] == pytest.approx(4597.50 * CR)       # the total still holds against the expenses and the profit
    dropped = {d["field"]: d["reason"] for d in tab["dropped"] if d["column"] == "2026-09-30"}
    assert dropped == {"revenueFromOperations": "does not tie (income)", "otherIncome": "does not tie (income)"}
    assert tab["counts"]["dropped"] == 2
    assert all(all(c["ties"].values()) for c in tab["columns"][1:])   # the other columns are untouched


def test_a_profit_that_does_not_tie_is_dropped_and_the_eps_never_vouches_for_it():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("Net profit for the period (5-6)    595.35", "Net profit for the period (5-6)    605.35")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["pat"] is False and col["ties"]["eps"] is True     # 605.35 / 25 crore shares is within 3% of 23.81
    assert "profitLossForPeriod" not in col["row"] and "profitOrLossAttributableToOwners" not in col["row"]
    assert col["row"]["profitBeforeTax"] == pytest.approx(795.70 * CR)   # held by its own tie
    assert {d["field"]: d["reason"] for d in tab["dropped"]} == {"profitLossForPeriod": "does not tie (pat)"}


def test_a_column_whose_totals_contradict_each_other_is_dropped_whole():
    # tax raised by 1,000 lakh in its lines and in a printed total: the tax tie holds, profit before tax holds, profit for the period holds
    # against the owners' and minorities' shares, yet profit before tax - tax is not profit for the period: the column is inconsistent
    text = _text("xyz_q2fy27_consolidated_SYNTHETIC.txt").replace(
        "Current tax  21,500.00", "Current tax  22,500.00").replace(
        "Deferred tax  900.00  700.00  400.00  1,600.00  900.00  2,300.00",
        "Deferred tax  900.00  700.00  400.00  1,600.00  900.00  2,300.00\nTotal tax expense  23,400.00  19,700.00  17,200.00  42,100.00  33,300.00  72,400.00")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["tax"] is True and col["ties"]["pat"] is False and col["ties"]["owners"] is True
    assert col["row"] == {}
    assert all("inconsistent" in d["reason"] for d in tab["dropped"] if d["column"] == "2026-09-30")
    assert all(all(c["ties"].values()) for c in tab["columns"][1:])


def test_a_row_that_cannot_be_read_does_not_fail_the_ties_it_is_in():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace(
        "4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -        40.00",
        "4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -")
    (tab,) = pl.read([text])
    assert tab["notRead"] == ["exceptional: 5 figures for 6 columns"]
    col = tab["columns"][0]
    assert "pbt" not in col["ties"]                                  # not run: the exceptional items could not be read
    assert col["row"]["revenueFromOperations"] == pytest.approx(4512.30 * CR)
    assert col["row"]["profitLossForPeriod"] == pytest.approx(595.35 * CR)


def test_a_table_without_a_unit_keeps_nothing():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("(₹ in crore, except per share data)", "")
    (tab,) = pl.read([text])
    assert tab["unit"] is None and tab["columns"] == [] and tab["dropped"][0]["reason"] == "the table states no unit"


def test_a_page_without_a_results_table_is_not_read():
    assert pl.read(["Outcome of board meeting\nThe board approved the results.\n"]) == []


# ------------------------------------------------------------------------------------------------ a real filing (L&T, Sep 2026 quarter)
def test_lt_sep_2026_both_statements_tie_everywhere():
    tabs = _by_basis(pl.read(_lt()))
    assert set(tabs) == {"consolidated", "standalone"}
    assert tabs["consolidated"]["page"] == 1 and tabs["standalone"]["page"] == 6
    for tab in tabs.values():
        assert tab["unit"] == "crore" and tab["faceValue"] == 2.0
        assert tab["counts"]["dropped"] == 0
        assert [c["periodEnd"] for c in tab["columns"]] == ["2026-09-30", "2026-06-30", "2025-09-30", "2026-09-30", "2025-09-30", "2026-03-31"]
        for col in tab["columns"]:
            assert all(col["ties"].values()), (tab["basis"], col["periodEnd"], col["ties"])


def test_lt_consolidated_figures_are_the_filings():
    con = _by_basis(pl.read(_lt()))["consolidated"]
    q = con["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(78749.94 * CR)
    assert q["income"] == pytest.approx(81056.20 * CR)
    assert q["expenses"] == pytest.approx(73415.14 * CR)
    assert q["financeCosts"] == pytest.approx(472.94 * CR)            # not the financial services business's finance cost
    assert q["profitBeforeTax"] == pytest.approx(7641.06 * CR)
    assert q["profitOrLossOfAssociates"] == pytest.approx(34.00 * CR)
    assert q["profitLossForPeriod"] == pytest.approx(5949.15 * CR)    # after the share of JVs (the row whose label the PDF lost)
    assert q["profitOrLossAttributableToOwners"] == pytest.approx(5202.10 * CR)
    assert q["nonControllingInterests"] == pytest.approx(747.05 * CR)
    assert q["eps"] == 37.81
    fy = con["columns"][5]
    assert fy["kind"] == "FY" and fy["row"]["exceptionalItemsBeforeTax"] == pytest.approx(-1722.44 * CR)


def test_lt_standalone_year_ago_loss_reads_with_its_sign():
    sa = _by_basis(pl.read(_lt()))["standalone"]
    ya = sa["columns"][2]["row"]
    assert ya["exceptionalItemsBeforeTax"] == pytest.approx(-5413.00 * CR)
    assert ya["profitBeforeTax"] == pytest.approx(-2981.77 * CR)
    assert ya["profitLossForPeriod"] == pytest.approx(-3591.17 * CR)
    assert ya["eps"] == -26.11


def test_quarter_rows_feed_the_sites_own_normalisation():
    rows = pl.quarter_rows(pl.read(_lt()))
    assert [r["period_end"] for r in rows["consolidated"]] == [20260930, 20260630, 20250930]
    table = statements.profit_and_loss(rows["consolidated"], period="quarterly")
    assert table["unit"] == "Cr"
    i = table["periodEnds"].index("2026-09-30") if "periodEnds" in table else -1
    assert table["rows"]["revenue"][i] == pytest.approx(78749.94)
    assert table["rows"]["net_profit"][i] == pytest.approx(5202.10)
    assert table["rows"]["eps"][i] == pytest.approx(37.81)


# ------------------------------------------------------------------------------------------------ layouts met in the real filings of 22 Dec 2026
def test_a_figure_marked_not_annualised_is_read():
    rows = pl.rows_of("a) Basic (₹) *10.67 *4.76 *16.13 43.52\nb) Diluted (₹) *10.67 *4.76 *16.12 43.49", 4)
    assert rows == [("a) Basic (₹)", ["10.67", "4.76", "16.13", "43.52"]), ("b) Diluted (₹)", ["10.67", "4.76", "16.12", "43.49"])]


def test_a_label_wrapped_onto_the_line_of_its_figures_is_one_row():
    rows = pl.rows_of("3. Profit/(loss) before exceptional items, share of profit/(loss) of associates,\n"
                      "joint ventures and tax (1 - 2) 6,361.27 6,103.93 4,187.43", 3)
    assert len(rows) == 1 and pl.classify(rows[0][0]) == "pre_exc" and rows[0][1] == ["6,361.27", "6,103.93", "4,187.43"]


def _xyz_with_negative_tax():
    # the tax printed as negative figures that the profit adds ("Profit after tax (5 + 6)"), as Mahindra & Mahindra prints it
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt")
    for a, b in (("190.20       160.10       150.30        350.30       290.60       640.20", "(190.20)     (160.10)     (150.30)      (350.30)     (290.60)     (640.20)"),
                 ("10.15         8.25         5.10         18.40        12.20        30.15", "(10.15)       (8.25)       (5.10)       (18.40)      (12.20)      (30.15)"),
                 ("200.35       168.35       155.40        368.70       302.80       670.35", "(200.35)     (168.35)     (155.40)      (368.70)     (302.80)     (670.35)"),
                 ("Net profit for the period (5-6)", "Net profit for the period (5+6)")):
        assert a in text
        text = text.replace(a, b)
    return text


def test_a_tax_printed_negative_ties_and_is_stored_as_a_cost():
    (tab,) = pl.read([_xyz_with_negative_tax()])
    assert tab["counts"]["dropped"] == 0
    for col in tab["columns"]:
        assert all(col["ties"].values()), col["ties"]
    q = tab["columns"][0]["row"]
    assert q["taxExpense"] == pytest.approx(200.35 * CR)             # positive, as FinEdge stores the tax
    assert q["profitLossForPeriod"] == pytest.approx(595.35 * CR)


def test_a_profit_before_tax_that_includes_the_associates_is_stored_before_them():
    # FinEdge's profitBeforeTax is before the share of associates (the site's check: pat = pbt - tax + associates); M&M's "Profit before
    # tax (5 + 6)" includes that share, so the reader stores 6,914.10 - 552.83 = 6,361.27, the figure the store holds
    d = json.loads((FIX / "mm_mar2026_cons_page.json").read_text(encoding="utf-8"))
    (tab,) = pl.read(d["pages"])
    assert tab["basis"] == "consolidated" and tab["counts"]["dropped"] == 0
    q = tab["columns"][0]["row"]
    assert q["profitBeforeTax"] == pytest.approx(6361.27 * CR)
    assert q["profitOrLossOfAssociates"] == pytest.approx(552.83 * CR)
    assert q["taxExpense"] == pytest.approx(1654.19 * CR)             # current (1,804.11) and deferred 149.92, printed negative, as a cost
    assert q["profitLossForPeriod"] == pytest.approx(5259.91 * CR)
    assert q["profitOrLossAttributableToOwners"] == pytest.approx(4667.57 * CR)
    assert q["nonControllingInterests"] == pytest.approx(592.34 * CR)
    assert q["eps"] == 41.77 and q["dilutedEps"] == 41.48
    assert [c["periodEnd"] + c["kind"] for c in tab["columns"]] == ["2026-03-31Q", "2025-12-31Q", "2025-03-31Q", "2026-03-31FY", "2025-03-31FY"]
    for col in tab["columns"]:
        assert all(col["ties"].values()), (col["periodEnd"], col["ties"])
    # the site's own normalisation then reads the profit back: pbt - tax + associates = the profit for the period
    assert (q["profitBeforeTax"] - q["taxExpense"] + q["profitOrLossOfAssociates"]) == pytest.approx(q["profitLossForPeriod"], abs=0.02 * CR)


def test_cipla_jun_2026_reads_the_profit_before_the_associates_and_the_owners_share():
    d = json.loads((FIX / "cipla_jun2026_cons_page.json").read_text(encoding="utf-8"))
    (tab,) = pl.read(d["pages"])
    assert tab["counts"] == {"kept": 80, "dropped": 0} or tab["counts"]["dropped"] == 0
    q = tab["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(7119.28 * CR)   # "Total revenue from operations", not its sale-of-products line
    assert q["profitBeforeTax"] == pytest.approx(1081.93 * CR)
    assert q["profitOrLossOfAssociates"] == pytest.approx(-1.55 * CR)
    assert q["profitLossForPeriod"] == pytest.approx(785.55 * CR)       # after the associates (787.10 before them is not stored)
    assert q["profitOrLossAttributableToOwners"] == pytest.approx(789.05 * CR)
    assert q["nonControllingInterests"] == pytest.approx(-3.50 * CR)  # "Non - controlling interest"
    assert q["eps"] == 9.77


def test_a_profit_followed_by_the_associates_share_without_a_total_is_never_the_periods_profit():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace(
        "8   Other comprehensive income",
        "    Share of profit of associates      4.00         3.00         2.00          7.00         5.00        10.00\n8   Other comprehensive income")
    (tab,) = pl.read([text])
    q = tab["columns"][0]["row"]
    assert "profitLossForPeriod" not in q and "profitOrLossAttributableToOwners" not in q
    assert q["profitBeforeTax"] == pytest.approx(795.70 * CR)


# ------------------------------------------------------------------------------------------------ the proof against the stored history
def _stored_section_from(table, basis, edit=None):
    ends = sorted(table)
    rows = {k: [table[e].get(k) for e in ends] for k in proof.KEYS}
    for (end, key), v in (edit or {}).items():
        rows[key][ends.index(end)] = v
    return {"meta": {"statement": basis}, "quarterly": {"pl": {"periodEnds": ends, "rows": rows, "blanked": []}}}


def _lt_readings():
    return [{"link": "lt-sep-2026", "filed": "2026-10-28", "tables": pl.read(_lt())}]


def _lt_ours():
    tabs = _by_basis(pl.read(_lt()))
    return proof.our_table(pl.quarter_rows(list(tabs.values()))["consolidated"])


def test_the_proof_finds_every_line_the_same_when_the_store_holds_the_filings_figures():
    res = proof.compare("LT", _lt_readings(), _stored_section_from(_lt_ours(), "consolidated"), quarters=3)
    assert res["counts"]["differs"] == 0 and res["counts"]["compared"] >= 30
    assert proof.summary([res])["sharePct"] == 100.0


def test_the_proof_names_the_cause_of_every_difference():
    ours = _lt_ours()
    sep, jun = "2026-09-30", "2026-06-30"
    edit = {(sep, "eps"): round(ours[sep]["eps"] * 0.9, 2),                 # the same profit over more shares
            (sep, "revenue"): ours[sep]["revenue"] + 50.0,                  # a figure nothing explains (beyond 0.05%)
            (jun, "net_profit"): ours[jun]["net_profit"] + 3.0}             # a quarter read from a later filing's comparative column
    res = proof.compare("LT", _lt_readings(), _stored_section_from(ours, "consolidated", edit), quarters=3)
    causes = {(ln["periodEnd"], ln["key"]): ln["cause"].split(":")[0] for ln in res["lines"] if ln["status"] == "differs"}
    assert causes == {(sep, "eps"): "eps_more_shares", (sep, "revenue"): "unexplained", (jun, "net_profit"): "restated"}
    s = proof.summary([res])
    assert s["differsByCause"] == {"eps_more_shares": 1, "unexplained": 1, "restated": 1}


def test_a_dash_in_the_filing_and_zero_in_the_store_are_the_same():
    ours = _lt_ours()
    sep = "2026-09-30"
    assert ours[sep]["exceptional_items"] is None                            # the Sep quarter prints no exceptional item
    res = proof.compare("LT", _lt_readings(), _stored_section_from(ours, "consolidated", {(sep, "exceptional_items"): 0.0}), quarters=3)
    line = [ln for ln in res["lines"] if ln["periodEnd"] == sep and ln["key"] == "exceptional_items"]
    assert line and line[0]["status"] == "same"


# ------------------------------------------------------------------------------------------------ results-reader-check (read-only)
class _Conn:
    def __init__(self, docs):
        self.docs, self.writes = docs, []

    async def fetch(self, sql, *args):
        assert sql.lstrip().upper().startswith("SELECT"), sql
        if "GROUP BY symbol" in sql:
            return [{"symbol": "LT", "n": len(self.docs), "last": None}]
        return [{"link": d["link"], "filed": d["filed"]} for d in self.docs]

    async def fetchrow(self, sql, *args):
        assert sql.lstrip().upper().startswith("SELECT") and "company_classification" in sql, sql
        return None                                                      # no classification: read by pl.read

    async def fetchval(self, sql, *args):
        assert sql.lstrip().upper().startswith("SELECT"), sql
        return json.dumps(next(d["pages"] for d in self.docs if d["link"] == args[0]))

    async def execute(self, *a):
        self.writes.append(a)
        raise AssertionError("the check writes nothing")


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Store:
    def __init__(self, docs, section):
        self.conn, self.section = _Conn(docs), section
        self.pool = type("P", (), {"acquire": lambda _s: _Acquire(self.conn)})()

    async def get_section(self, symbol, statement, section):
        return (json.dumps(self.section).encode(), "etag") if symbol == "LT" else None


def test_the_check_reads_the_kept_filings_and_writes_nothing():
    import asyncio
    from finlit.resultsread import check
    store = _Store([{"link": "https://example.invalid/lt-sep-2026.pdf", "filed": None, "pages": _lt()}],
                   _stored_section_from(_lt_ours(), "consolidated"))
    res = asyncio.run(check.run(store, max_minutes=5))
    assert res["writes"] == 0 and store.conn.writes == []
    assert res["summary"]["sharePct"] == 100.0 and res["summary"]["compared"] >= 30
    assert res["companies"]["LT"]["basis"] == "consolidated"
    assert res["peakMb"] > 0 and res["status"] == "ok"
    # coverage apart from the match rate (coordinator, 22 Dec): filings read of those kept, and the rows named by their place
    assert res["coverage"]["filingsStored"] == 1 and res["coverage"]["filingsRead"] == 1 and res["coverage"]["filingsReadPct"] == 100.0
    assert res["coverage"]["labelInferred"] == 3 and res["coverage"]["notRead"] == []
    res2 = asyncio.run(check.run(store, symbols=["NOPE"]))
    assert res2["skipped"] == {"NOPE": "no stored financials section"}


# ------------------------------------------------------------------------------------------------ more layouts (Wipro, Titan, L&T Jun 2026)
def test_dates_as_a_line_of_months_over_a_line_of_days_and_years():
    head = ("Three months ended Six months ended Year ended\nParticulars September June September September September March\n"
            "30, 2026 30,2026 30, 2025 30, 2026 30, 2025 31 , 2026\nIncome\n")
    assert [d.isoformat() for _, d in pl.month_line_dates(head)] == ["2026-09-30", "2026-06-30", "2025-09-30", "2026-09-30", "2025-09-30",
                                                                      "2026-03-31"]
    assert pl.month_line_dates(head.replace("31 , 2026", "")) == []    # five days for six months: not paired


def test_a_doubled_dash_in_a_date_is_read():
    assert pl._norm("30--09-2026 30--06-2026") == "30-09-2026 30-06-2026"
    assert pl._norm("Revenue -- 12") == "Revenue -- 12"           # only between digits


@pytest.mark.parametrize("label,key", [("II. Other income", "other_income"), ("IV. Total expenses", "total_expenses"),
                                       ("VIII. Total tax", "tax_total"), ("IX. Profit for the period (VII-VIII)", "pat"),
                                       ("Cost of materials and components consumed", "materials"), ("Inc. tax", None)])
def test_roman_serials_with_a_full_stop_are_stripped(label, key):
    assert pl.classify(label) == key


def test_revenue_printed_as_parts_without_a_total_is_their_sum_when_it_ties():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace(
        "    (a) Revenue from operations      4,512.30     4,201.75     3,988.10      8,714.05     7,802.40    16,240.55",
        "    Revenue from operations\n"
        "    - Sale of products               4,400.00     4,100.00     3,900.00      8,500.00     7,650.00    15,900.00\n"
        "    - Other operating revenue          112.30       101.75        88.10        214.05       152.40       340.55")
    (tab,) = pl.read([text])
    q = tab["columns"][0]
    assert q["ties"]["income"] is True and q["row"]["revenueFromOperations"] == pytest.approx(4512.30 * CR)
    # parts that do not make total income are not summed into revenue
    (bad,) = pl.read([text.replace("112.30       101.75", "152.30       101.75")])
    assert "revenueFromOperations" not in bad["columns"][0]["row"]


def test_labels_printed_after_the_expenses_total_never_reopen_the_expense_block():
    # L&T, Jun 2026: the page ends with stray labels ("i) Cost of raw materials and components consumed ...") after every row
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt") + (
        "\n    (a) Cost of materials consumed iv) Stores, spares and loose tools consumed Particulars Quarter ended\n"
        "                                       11.00        12.00        13.00         23.00        25.00        48.00\n")
    (tab,) = pl.read([text])
    assert tab["counts"]["dropped"] == 0 and all(all(c["ties"].values()) for c in tab["columns"])


def test_a_row_with_its_own_serial_is_never_joined_to_the_label_above():
    rows = pl.rows_of("i) Cost of raw materials and components consumed\nii) Construction materials consumed 11729.13 18352.95 13951.77", 3)
    assert rows[-1] == ("ii) Construction materials consumed", ["11729.13", "18352.95", "13951.77"])
    rows = pl.rows_of("VII. Share of (loss)/ profit of:\n- Associate and joint venture (1) 2 1", 3)
    assert len(rows) == 1 and pl.classify(rows[0][0]) == "associates"


def test_a_profit_before_tax_with_an_associates_share_no_tie_bears_out_is_dropped():
    # Titan, Sep 2026 consolidated: the share of associates is printed above profit before tax, the exceptional row cannot be read, so the
    # pbt tie does not run; profit before tax holds only through the profit tie and would mix the two bases: dropped with the reason
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace(
        "3   Profit before exceptional items and tax (1-2)\n                                       820.70       669.40       623.20      1,490.10     1,211.40     2,655.65",
        "3   Profit before share of associates, exceptional items and tax (1-2)\n"
        "                                       820.70       669.40       623.20      1,490.10     1,211.40     2,655.65\n"
        "    Share of profit of associates       5.00         4.00         3.00          9.00         7.00        14.00").replace(
        "4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -        40.00",
        "4   Exceptional items (refer note 4)   (20.00)").replace(
        "5   Profit before tax (3+4)            795.70       669.40       623.20      1,465.10     1,211.40     2,695.65",
        "5   Profit before tax                  800.70       673.40       626.20      1,474.10     1,218.40     2,709.65").replace(
        "7   Net profit for the period (5-6)    595.35       501.05       467.80      1,096.40       908.60     2,025.30",
        "7   Net profit for the period (5-6)    600.35       505.05       470.80      1,105.40       915.60     2,039.30")
    (tab,) = pl.read([text])
    col = tab["columns"][1]
    assert col["ties"]["pat"] is True and "pbt" not in col["ties"]
    assert "profitBeforeTax" not in col["row"]
    assert any(d["field"] == "profitBeforeTax" and "share of associates" in d["reason"] for d in tab["dropped"])


def test_the_proof_never_compares_a_line_the_reader_did_not_keep():
    ours = _lt_ours()
    sep = "2026-09-30"
    readings = _lt_readings()
    for tab in readings[0]["tables"]:
        for col in tab["columns"]:
            col["row"].pop("revenueFromOperations", None)     # the site's normalisation would work revenue out from total income
    res = proof.compare("LT", readings, _stored_section_from(ours, "consolidated"), quarters=3)
    lines = {(ln["periodEnd"], ln["key"]): ln for ln in res["lines"]}
    assert lines[(sep, "revenue")]["status"] == "missing_ours"
    assert lines[(sep, "operating_profit")]["status"] == "missing_ours"
    assert res["counts"]["differs"] == 0


@pytest.mark.parametrize("label,key", [("I Revenue from operations", "revenue"), ("III Total income (I+II)", "total_income"),
                                       ("VI Profit before tax", "pbt"), ("IV EXPENSES", None), ("Income", None)])
def test_bare_upper_case_roman_serials_are_stripped(label, key):
    assert pl.classify(label) == key


def test_a_segment_table_is_not_a_statement():
    # ONGC, Sep 2026: the segment table has revenue from operations, a finance cost and profit before tax, and nothing to tie them to
    text = ("STANDALONE SEGMENT WISE REVENUE, RESULTS, ASSETS & LIABILITIES\n(₹ in Crore)\n"
            "Particulars 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
            "Segment Revenue\na) Offshore 30,935.91 33,337.24 22,898.05 64,273.15 44,983.62 92,406.31\n"
            "Revenue from operations 43,875.15 46,460.45 33,030.56 90,335.60 65,033.45 132,508.14\n"
            "i. Finance Cost 1,078.57 1,085.59 1,109.80 2,164.16 2,230.66 4,529.26\n"
            "Profit before Tax 19,771.61 22,848.02 12,544.71 42,619.63 23,289.04 42,414.89\n")
    assert pl.read([text]) == []


def test_a_note_number_closing_the_labels_bracket_is_not_a_figure():
    # Hero MotoCorp, Jun 2026 consolidated: "Share in net profit/(loss) of associates (Refer note 10) (43.89) (52.27) 629.44 384.58"
    assert pl.split_row("Share in net profit/(loss) of associates (Refer note 10) (43.89) (52.27) 629.44 384.58") == (
        "Share in net profit/(loss) of associates (Refer note 10)", ["(43.89)", "(52.27)", "629.44", "384.58"])


def test_an_exceptional_expense_with_blank_cells_is_placed_by_the_pbt_tie_as_a_cost():
    # Hero MotoCorp, Jun 2026 consolidated: "6 Exceptional item" then "Expenses towards New Labour Code - 119.00", profit before tax (5-6)
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt")
    for a, b in (("4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -        40.00",
                  "4   Exceptional items\n    Expenses towards new labour codes (refer note 4)  25.00   25.00"),
                 ("5   Profit before tax (3+4)            795.70       669.40       623.20      1,465.10     1,211.40     2,695.65",
                  "5   Profit before tax (3-4)            795.70       669.40       623.20      1,465.10     1,211.40     2,655.65"),
                 ("640.20", "610.20"), ("30.15\n", "20.15\n"), ("670.35", "630.35")):
        assert a in text, a
        text = text.replace(a, b)
    (tab,) = pl.read([text])
    exc = [c["row"].get("exceptionalItemsBeforeTax") for c in tab["columns"]]
    assert exc == [pytest.approx(-25 * CR), 0.0, 0.0, pytest.approx(-25 * CR), 0.0, 0.0]
    assert all(c["ties"]["pbt"] for c in tab["columns"]) and tab["counts"]["dropped"] == 0


# ------------------------------------------------------------------------------------------------ rows whose label the PDF lost (coordinator, 22 Dec)
def _lt_sep():
    return json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


def test_a_row_named_by_its_place_is_kept_only_when_its_identity_is_fixed_and_counted():
    tabs = {t["basis"]: t for t in pl.read(_lt_sep())}
    # L&T prints no label for profit before exceptional items and for the profit after the share of associates; each sits in two ties that
    # hold (income less expenses, and pbt; pat plus associates, and owners plus minorities) with no other unlabelled row in them
    assert tabs["consolidated"]["counts"]["labelInferred"] == 2
    assert tabs["consolidated"]["counts"]["labelInferredBy"] == {"layout": 0, "ties": 2}
    assert tabs["consolidated"]["counts"]["dropped"] == 0
    assert tabs["consolidated"]["labelled"][:2] and "pre_exc" not in tabs["consolidated"]["labelled"]


def test_a_row_not_fixed_is_dropped_with_its_reason():
    texts = [pl._norm(pl.page_text(p)) for p in _lt_sep()]
    i = next(k for k, t in enumerate(texts) if pl._head_and_columns(t))
    joined = texts[i] + ("\n" + texts[i + 1] if not pl._head_and_columns(texts[i + 1]) else "")
    tab = pl.read_table(joined, own_page=texts[i], infer=set())
    reasons = {d["reason"] for d in tab["dropped"]}
    assert "a row whose label the PDF lost, at a position no labelled row of this filing fixes" in reasons
    assert not any("profitBeforeExceptionalItemsAndTax" in c["row"] for c in tab["columns"])


def test_two_unlabelled_rows_inside_one_tie_fix_neither():
    tab = {"columns": [{"_members": [("income", ["total_income", "total_expenses", "pre_exc"], True), ("pbt", ["pre_exc", "exceptional", "pbt"], True)]}]}
    assert pl._fixed_by_ties(tab, "pre_exc", set()) is True
    assert pl._fixed_by_ties(tab, "pre_exc", {"pbt"}) is False                 # another row named by its place shares a tie: could be swapped
    one = {"columns": [{"_members": [("income", ["total_income", "total_expenses", "pre_exc"], True)]}]}
    assert pl._fixed_by_ties(one, "pre_exc", set()) is False                   # a single tie does not fix it


def test_the_companys_previous_filing_can_fix_a_position():
    known = [["total_income", "total_expenses", "pre_exc", "exceptional", "pbt"], ["associates", "pat", "owners"]]
    tabs = {t["basis"]: t for t in pl.read(_lt_sep(), known=known)}
    assert tabs["consolidated"]["counts"]["labelInferredBy"] == {"layout": 2, "ties": 0}


@pytest.mark.parametrize("label,key", [("(I) Total revenue from operations", "revenue"), ("Total revenue from operations", "revenue"),
                                       ("(III) Total income (I+II)", "total_income")])
def test_division_three_total_revenue_from_operations_is_revenue_not_total_income(label, key):
    assert pl.classify(label) == key


def test_the_check_defaults_to_20_companies_and_never_runs_past_20_minutes():
    import inspect
    from finlit.resultsread import check
    sig = inspect.signature(check.run)
    assert sig.parameters["limit"].default == 20 and sig.parameters["max_minutes"].default <= 10
    src = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    assert '"--companies", "--limit", dest="limit", type=int, default=20' in src and "min(args.max_minutes, 20.0)" in src
    doc = (Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "RESULTS-READER.md").read_text(encoding="utf-8")
    assert "deploy/aws/deploy.sh compose exec -T jobs python -m finlit.worker results-reader-check" in doc and "docker exec" not in doc


# ------------------------------------------------------------------------------------------------ Reliance: columns given apart, in blocks
def _ril():
    return json.loads((FIX / "reliance_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


def test_a_statement_whose_columns_the_text_gives_in_blocks_is_put_back_and_ties():
    tabs = {t["basis"]: t for t in pl.read(_ril())}
    cons = tabs["consolidated"]
    assert [(c["periodEnd"], c["kind"]) for c in cons["columns"]] == [("2026-09-30", "Q"), ("2026-06-30", "Q"), ("2025-09-30", "Q"),
                                                                      ("2026-09-30", "H1"), ("2025-09-30", "H1"), ("2026-03-31", "FY")]
    assert cons["counts"]["dropped"] == 0 and all(all(c["ties"].values()) for c in cons["columns"])
    q = cons["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(332861 * CR) and q["profitBeforeTax"] == pytest.approx(38613 * CR)
    assert q["profitLossForPeriod"] == pytest.approx(29550 * CR)           # "Profit After Tax and Share of ... Associates", not the 29,250 above it
    assert q["profitOrLossAttributableToOwners"] == pytest.approx(25548 * CR)
    h1 = cons["columns"][3]["row"]
    assert h1["profitBeforeTax"] == pytest.approx(69243 * CR)                # the half year, not mixed with the quarter of the same date
    # the EPS page continues the statement: its year column has a row more than the others, so it is left blank, never shifted
    assert "eps" in cons["columns"][0]["ties"] and "eps" not in cons["columns"][5]["ties"]
    stand = tabs["standalone"]
    assert [c["kind"] for c in stand["columns"]] == ["Q", "Q", "Q", "H1", "H1"]
    assert stand["columns"][0]["row"]["profitBeforeTax"] == pytest.approx(20339 * CR)


def test_a_block_whose_line_count_differs_is_left_out():
    text = ("Particulars Quarter Ended\n30th Sep'26 30th Jun'26\nRevenue from operations 100 90\nOther income 10 9\nTotal income 110 99\n"
            "Footer\nA\nB\nC\nHalf Year Ended\n30th Sep'25 30th Sep'26\n80 190\n8 19\n")      # 2 lines for 3 rows: not stitched
    assert pl.stitch_blocks(text) is None
    ok = text.replace("80 190\n8 19\n", "80 190\n8 19\n88 209\n")
    st, cols = pl.stitch_blocks(ok)
    assert "Total income 110 99 88 209" in st and len(cols) == 4


def test_ocr_dates_and_brackets_of_the_blocks():
    assert pl._block_dates("30111 Seo'26 3011 Jun'26") == [date(2026, 9, 30), date(2026, 6, 30)]
    assert pl._block_dates("30th Sep'25 3()111 Seo'26") == [date(2025, 9, 30), date(2026, 9, 30)]
    assert pl._block_dates("Revenue 30th Sep'26 100") == []


def test_block_cells_a_scan_split_are_never_read_as_two_figures_and_spaces_inside_figures_are_joined():
    base = ("Particulars 30.09.2026 30.06. 2026\nRevenue from operations 61 ,41 9.2 57, 411.3\nOther income 810.1 1,401 .7\n"
            "Total income 62,229.3 58,813. 0\nF\nG\nH\nI\n30.09.2025 30.09.2026\n")
    st, cols = pl.stitch_blocks(base + "45,112.7 116,979.0\n368.4 1,851 .5\n45,481. 1 118, 830.5\n")
    assert "Revenue from operations 61,419.2 57,411.3 45,112.7 116,979.0" in st
    assert "Total income 62,229.3 58,813.0 45,481.1 118,830.5" in st and cols[1] == date(2026, 6, 30)
    assert pl.stitch_blocks(base + "45,112.7 116,979.0\n(79 3)\n45,481. 1 118, 830.5\n") is None


# ------------------------------------------------------------------------------------------------ scan damage mended without changing a digit
@pytest.mark.parametrize("label,key", [("Cost of Materia ls Consumed", "materials"), ("Non Controll ing Interest", "nci"),
                                       ("Fi nance costs", "finance"), ("Other comprehen sive income", None)])
def test_a_space_a_scan_put_inside_a_word_is_read_through_when_every_reading_agrees(label, key):
    assert pl.classify(label) == key


def test_decimals_a_scan_split_off_are_put_back():
    assert pl._mend_decimals("Employee Benefits Expense 475.76 445.81 406. 70 921.57 792.34") == \
        "Employee Benefits Expense 475.76 445.81 406.70 921.57 792.34"
    assert pl._mend_decimals("Other Income .18 38.57 71.94 38.01 110.51 79") == "Other Income 38.57 71.94 38.01 110.51 79.18"
    assert pl._mend_decimals("Finance Costs .99 25.70 39.09 33.23 64.79 (66)") == "Finance Costs 25.70 39.09 33.23 64.79 (66.99)"
    # a line without two-decimal figures, or two loose fractions: left as it is
    assert pl._mend_decimals("Shares 12 13 .5 14") == "Shares 12 13 .5 14"
    assert pl._mend_decimals("Other .18 .20 38.57 71.94 79") == "Other .18 .20 38.57 71.94 79"


@pytest.mark.parametrize("label,key", [("Defen-ed Tax Charge", "tax_deferred"), ("9 Net Profit fo, the period (7-8)", "pat"),
                                       ("6 ExcepUonal Items :", "exceptional"), ("Oth~r Expenses", "other_expenses")])
def test_letters_a_scan_confused_are_read_through_when_every_reading_agrees(label, key):
    assert pl.classify(label) == key


def test_the_face_value_printed_cleanly_wins_over_a_scans_misreading():
    assert pl.face_value("12 Paid-up Equity Share Capital (Face Value f 101- Per Shere)\n14 Earnings per equity share (of, 10/- each)") == 10.0
    assert pl.face_value("Paid up Equity Share Capital (Equity Shares of face value of f 10/· each)") == 10.0


def test_reliance_standalone_eps_ties_with_the_face_value_of_its_capital_line():
    stand = {t["basis"]: t for t in pl.read(_ril())}["standalone"]
    assert stand["counts"]["dropped"] == 0 and stand["faceValue"] == 10.0


# ------------------------------------------------------------------------------------------------ Hero: grouped cells, figures column after column
def test_grouped_cells_are_put_back_one_row_per_label_and_tie():
    pages = json.loads((FIX / "hero_jun2026_stand_page.json").read_text(encoding="utf-8"))["pages"]
    tab = pl.read(pages)[0]
    assert tab["basis"] == "standalone" and tab["counts"]["kept"] >= 60
    q = tab["columns"][0]
    assert q["ties"]["income"] and q["ties"]["expenses"] and q["ties"]["tax"]
    assert q["row"]["revenueFromOperations"] == pytest.approx(12998.82 * CR) and q["row"]["otherIncome"] == pytest.approx(440.89 * CR)
    assert q["row"]["costOfMaterialsConsumed"] == pytest.approx(9222.18 * CR) and q["row"]["otherExpenses"] == pytest.approx(1283.43 * CR)
    assert q["row"]["taxExpense"] == pytest.approx(501.38 * CR)


def test_a_group_whose_figures_do_not_number_labels_times_columns_is_left_as_it_is():
    body = "(a) Revenue\n(b) Other income 1 2\n3\n"                              # 4 figures for 2 labels x 3 columns
    assert pl._grouped_cells(body, 3) == body.rstrip("\n")
    ok = "7 Tax expense\nCurrent tax\nDeferred tax\n10.5\n1.5\n20.5\n2.5\n30.5\n3.5\n"
    assert pl._grouped_cells(ok, 3).splitlines() == ["7 Tax expense", "Current tax 10.5 20.5 30.5", "Deferred tax 1.5 2.5 3.5"]
    plain = "Revenue 1.0 2.0 3.0\nOther income 4.0 5.0 6.0"                     # rows on their own lines: unchanged
    assert pl._grouped_cells(plain, 3) == plain


def test_separators_a_scan_misread_are_mended_without_changing_a_digit():
    assert pl._mend_decimals("Other Income 807.49 622.28 595.56 1.429.77 1,070.98") == "Other Income 807.49 622.28 595.56 1,429.77 1,070.98"
    assert pl._mend_decimals("Total Income 38,023.11 33,546.26 21 ,844,07 71,569.37 44,280,69") == \
        "Total Income 38,023.11 33,546.26 21,844.07 71,569.37 44,280.69"
    assert pl._mend_decimals("Expenses 6,532 .10 7,073.70 6,908.58") == "Expenses 6,532.10 7,073.70 6,908.58"
    # Indian grouping with its decimals, and a line without two-decimal figures: unchanged
    assert pl._mend_decimals("Revenue 1,23,456.00 12,345.67 9,876.54") == "Revenue 1,23,456.00 12,345.67 9,876.54"
    assert pl._mend_decimals("Revenue 1,23,456 12,345 9,876,54") == "Revenue 1,23,456 12,345 9,876,54"
