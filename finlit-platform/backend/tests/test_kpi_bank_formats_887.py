"""Task #887, the first live kpi-registry run (21 Dec 2026, 184 bank and insurer filings read, 56 with values): the layouts the bank reader
missed, as the drops named them ("no column dates" 185; "car: 0 figures for 5 columns"; "cet1: 12 figures for 6 columns"; "roa: 7 figures
for 6 columns"). Each layout below is written the way a results filing's text comes out of the PDF reader; every value must still be copied
with its page and line, and nothing guessed (a line that fits no rule is dropped and counted, as before).
"""
from __future__ import annotations

from datetime import date

from finlit.kpireg import bank_results as BR
from own_cpu import own_cpu

FILED = date(2026, 11, 5)


def _by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


# a large public sector bank: the results statement's head on page 1, the analytical ratios two pages later after a segment page with no dates
SBI_P1 = """STATE BANK OF INDIA
UNAUDITED (REVIEWED) STANDALONE FINANCIAL RESULTS FOR THE QUARTER AND HALF YEAR ENDED 30TH SEPTEMBER 2026
(₹ in crore)
Sr. No. Particulars Quarter Ended Half Year Ended Year Ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
(Reviewed) (Reviewed) (Reviewed) (Reviewed) (Reviewed) (Audited)
1 Interest earned (a)+(b)+(c)+(d) 1,25,000.10 1,22,500.22 1,15,000.33 2,47,500.32 2,28,000.10 4,70,000.55
"""
SBI_P2 = """Segment-wise Results
Treasury Operations Corporate / Wholesale Banking Retail Banking
(₹ in crore)
"""
SBI_P3 = """(₹ in crore)
19 Analytical Ratios
(i) Percentage of shares held by Government of India 57.43 57.43 57.49 57.43 57.49 57.43
(ii) Capital Adequacy Ratio - Basel III (%) 14.25 14.63 13.76 14.25 13.76 14.25
(iii) CET1 Ratio (%) 10.95 11.10 10.21 10.95 10.21 10.81
(iv) NPA Ratios
(a) Gross NPAs 76,880.15 78,040.22 83,369.33 76,880.15 83,369.33 77,000.00
(b) Net NPAs 19,800.10 20,110.20 21,051.30 19,800.10 21,051.30 20,000.00
(c) % of Gross NPAs 1.83 1.90 2.13 1.83 2.13 1.86
(d) % of Net NPAs 0.47 0.49 0.53 0.47 0.53 0.48
(v) Return on Assets (annualised) (%) 1.17 1.10 1.04 1.13 1.04 1.10
"""

# a large private bank: month-name dates in the head ("Three months ended September 30, 2026")
ICICI = """ICICI BANK LIMITED
STANDALONE STATEMENT OF PROFIT AND LOSS
Particulars Three months ended Six months ended Year ended
September 30, 2026 June 30, 2026 September 30, 2025 September 30, 2026 September 30, 2025 March 31, 2026
(Unaudited) (Unaudited) (Unaudited) (Unaudited) (Unaudited) (Audited)
Analytical ratios
Capital adequacy ratio (Basel III) 16.21% 16.35% 15.88% 16.21% 15.88% 16.55%
CET1 ratio 15.60% 15.71% 15.11% 15.60% 15.11% 15.94%
Percentage of gross non-performing customer assets to gross customer assets 1.67% 1.67% 1.97% 1.67% 1.97% 1.67%
% of Gross NPAs 1.67% 1.67% 1.97% 1.67% 1.97% 1.67%
% of Net NPAs 0.39% 0.41% 0.42% 0.39% 0.42% 0.39%
Return on assets (annualised) 2.36% 2.44% 2.26% 2.40% 2.30% 2.37%
"""

# a bank whose PDF puts each row's cells on lines of their own after the label ("car: 0 figures for 5 columns")
WRAPPED = """HDFC BANK LIMITED
STANDALONE FINANCIAL RESULTS FOR THE QUARTER ENDED 30 JUNE 2026
Particulars Quarter ended Year ended
30.06.2026 31.03.2026 30.06.2025 31.03.2026
Analytical Ratios
Capital Adequacy Ratio
19.20%
19.55%
19.33%
19.55%
CET1 Ratio
17.10% 17.30% 16.90% 17.30%
% of Gross NPAs to Gross Advances
1.33%
1.24%
1.33%
1.24%
Return on assets (annualised)
1.88 1.95 1.94 1.95
"""

# standalone and consolidated side by side on one line ("cet1: 12 figures for 6 columns")
SIDE = """AXIS BANK LIMITED
FINANCIAL RESULTS FOR THE QUARTER AND HALF YEAR ENDED 30.09.2026
Particulars STANDALONE CONSOLIDATED
Quarter ended Half year ended Year ended Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026 30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Capital Adequacy Ratio (Basel III) 16.71 16.85 16.61 16.71 16.61 17.07 17.21 17.31 17.10 17.21 17.10 17.55
CET1 Ratio 14.43 14.50 14.06 14.43 14.06 14.68 14.90 14.98 14.51 14.90 14.51 15.11
% of Gross NPAs 1.46 1.57 1.44 1.46 1.44 1.28 1.47 1.58 1.45 1.47 1.45 1.29
% of Net NPAs 0.44 0.45 0.34 0.44 0.34 0.33 0.45 0.46 0.35 0.45 0.35 0.34
"""

# a footnote number before the figures ("roa: 7 figures for 6 columns") and a head in quarter labels
NOTE = """XYZ BANK LIMITED
Particulars Q2FY27 Q1FY27 Q2FY26 H1FY27 H1FY26 FY26
Return on Assets (annualised) % 3 1.91 1.88 1.95 1.90 1.93 1.92
% of Gross NPAs to Gross Advances 2.10 2.20 2.40 2.10 2.40 2.30
"""


def test_a_head_two_pages_before_the_ratios_still_gives_the_columns():
    vals, checks = BR.read([SBI_P1, SBI_P2, SBI_P3], FILED)
    got = _by(vals)
    assert got[("car", "Q2 FY27")]["value"] == 14.25 and got[("car", "Q2 FY26")]["value"] == 13.76
    assert got[("cet1", "Q1 FY27")]["value"] == 11.10 and got[("gnpa", "Q2 FY27")]["value"] == 1.83 and got[("nnpa", "Q2 FY27")]["value"] == 0.47
    assert got[("roa", "Q2 FY27")]["value"] == 1.17 and got[("gnpa", "Q2 FY27")]["page"] == 3
    assert "no column dates" not in checks and len(vals) == 15


def test_month_name_dates_in_the_head():
    vals, _ = BR.read([ICICI], FILED)
    got = _by(vals)
    assert got[("car", "Q2 FY27")]["value"] == 16.21 and got[("gnpa", "Q2 FY27")]["value"] == 1.67 and got[("roa", "Q1 FY27")]["value"] == 2.44
    assert got[("nnpa", "Q2 FY26")]["value"] == 0.42


def test_a_row_whose_cells_the_pdf_put_on_lines_of_their_own():
    vals, checks = BR.read([WRAPPED], date(2026, 7, 20))
    got = _by(vals)
    assert got[("car", "Q1 FY27")]["value"] == 19.20 and got[("car", "Q4 FY26")]["value"] == 19.55 and got[("car", "Q1 FY26")]["value"] == 19.33
    assert got[("gnpa", "Q1 FY27")]["value"] == 1.33 and got[("cet1", "Q1 FY27")]["value"] == 17.10 and got[("roa", "Q1 FY27")]["value"] == 1.88
    assert got[("car", "Q1 FY27")]["quote"].startswith("Capital Adequacy Ratio 19.20% 19.55%")          # the line as joined, with its figures
    assert not any("figures for" in k for k in checks)


def test_standalone_and_consolidated_side_by_side_takes_the_standalone_half():
    vals, checks = BR.read([SIDE], FILED)
    got = _by(vals)
    assert got[("car", "Q2 FY27")]["value"] == 16.71 and got[("cet1", "Q2 FY27")]["value"] == 14.43      # not 17.21 / 14.90 (consolidated)
    assert got[("gnpa", "Q1 FY27")]["value"] == 1.57 and got[("nnpa", "Q2 FY26")]["value"] == 0.34
    assert got[("car", "Q2 FY27")]["basis"] == "standalone" and not any("figures for" in k for k in checks)


def test_a_footnote_number_and_a_head_in_quarter_labels():
    vals, _ = BR.read([NOTE], FILED)
    got = _by(vals)
    assert got[("roa", "Q2 FY27")]["value"] == 1.91 and got[("roa", "Q2 FY26")]["value"] == 1.95 and got[("gnpa", "Q2 FY27")]["value"] == 2.10


def test_what_fits_no_rule_is_still_dropped_never_guessed():
    head = "Particulars Quarter ended Year ended\n30.06.2026 31.03.2026 30.06.2025 31.03.2026\n"
    vals, checks = BR.read([head + "CET1 Ratio 17.10% 17.30% 16.90%\n"], date(2026, 7, 20))
    assert vals == [] and checks == {"cet1: 3 figures for 4 columns": 1}
    # twice the columns but the head does not name both blocks: never split
    vals, checks = BR.read([head + "CET1 Ratio 17.1 17.3 16.9 17.3 18.1 18.3 17.9 18.3\n"], date(2026, 7, 20))
    assert vals == [] and checks == {"cet1: 8 figures for 4 columns": 1}
    # one extra figure that is not a whole number: not a footnote, dropped
    vals, checks = BR.read([head + "CET1 Ratio 9.5 17.10 17.30 16.90 17.30\n"], date(2026, 7, 20))
    assert vals == [] and checks == {"cet1: 5 figures for 4 columns": 1}


def test_the_head_readers_month_year_and_quarter_labels():
    d = [x for _, x in BR.header_dates("Sep'26 Jun'26 Sep'25 Sep'26 Sep'25 Mar'26")]
    assert BR.columns(d) == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 9, 30), date(2025, 9, 30), date(2026, 3, 31)]
    assert [x for _, x in BR.header_dates("2QFY27 1QFY27 2QFY26 FY 2025-26")] == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30),
                                                                                  date(2026, 3, 31)]
    assert [x for _, x in BR.header_dates("September 30, 2026")] == [date(2026, 9, 30)]                # never counted twice


def test_a_banks_own_words_for_npa_ratios():
    page = ICICI.split("Analytical ratios")[0] + ("Percentage of gross non-performing customer assets to gross customer assets 1.67% 1.67% 1.97% 1.67% 1.97% 1.67%\n"
                                                  "Percentage of net non-performing customer assets to net customer assets 0.39% 0.41% 0.42% 0.39% 0.42% 0.39%\n")
    got = _by(BR.read([page], FILED)[0])
    assert got[("gnpa", "Q2 FY27")]["value"] == 1.67 and got[("nnpa", "Q1 FY27")]["value"] == 0.41


# ---------------------------------------------------------------------------------------------------- the sample route, for the next fix
import json  # noqa: E402

import pytest  # noqa: E402

from test_auth import app, new_client  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401


@pytest.mark.integration
async def test_the_sample_route_shows_a_dropped_filings_page(app):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('https://x/zzs.pdf', 'ZZSMPL', 'Results filing', "
                        "'Q2', $1, $2::jsonb) ON CONFLICT (link) DO NOTHING", FILED, json.dumps(["cover", "Capital Adequacy Ratio 14.25 14.63"]))
        await c.execute("INSERT INTO kpi_rule_reads (link, symbol, reader, status, checks) VALUES ('https://x/zzs.pdf', 'ZZSMPL', $1, 'none', "
                        "'{\"no column dates\": 1}'::jsonb) ON CONFLICT (link) DO NOTHING", BR.READER)
    try:
        async with new_client(app) as out:
            s = (await out.get("/api/kpi-registry/readers/sample", params={"reason": "no column dates"})).json()["samples"]
            mine = [x for x in s if x["symbol"] == "ZZSMPL"]
            assert mine and mine[0]["page"] == 2 and mine[0]["pageText"].startswith("Capital Adequacy") and mine[0]["pageBeforeHead"] == "cover"
            assert (await out.get("/api/kpi-registry/readers/sample", params={"reader": "nope"})).status_code == 400
    finally:
        async with app.state.store.pool.acquire() as c:
            await c.execute("DELETE FROM kpi_rule_reads WHERE symbol = 'ZZSMPL'")
            await c.execute("DELETE FROM document_pages WHERE symbol = 'ZZSMPL'")


def test_the_figures_only_check_is_linear_on_hostile_lines():
    import time
    assert BR.figures_only("19.20% 19.55 (0.12) 1,234.5 - NIL N.A. %") is True
    assert BR.figures_only("CET1 Ratio 17.10") is False and BR.figures_only("") is False
    hostile = "-\t0" + "\t\t0" * 50000 + "x"                          # CodeQL's case for the old pattern (exponential backtracking)
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        assert BR.figures_only(hostile) is False
    assert took() < 0.5
    with own_cpu() as took:
        BR.read(["Particulars\n30.06.2026 31.03.2026 30.06.2025 31.03.2026\nCET1 Ratio\n" + hostile + "\n"], date(2026, 7, 20))
    assert took() < 2.0


def test_the_head_reader_is_fast_on_hostile_text():
    import time
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        BR.header_dates("Sep" + " " * 20000 + "x" + " q2 " + "  - " * 5000 + "y")
    assert took() < 0.5


def test_brackets_mean_negative_for_ratios_and_percentages():
    # Utkarsh Small Finance Bank, 3 Nov 2026: its return on assets was printed in brackets (a loss) and was stored as positive
    assert BR.tokens_pct("(0.24) (0.12) 1.28") == [(-0.24, False), (-0.12, False), (1.28, False)]
    assert BR.tokens_pct("(0.24%) (0.12)% ( 1.28 % ) 2.10%") == [(-0.24, True), (-0.12, True), (-1.28, True), (2.10, True)]
    head = "Particulars Quarter ended Half year ended Year ended\n30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"
    for row in ("Return on Assets (annualised) (0.24) (0.12) 1.28 (0.18) 1.30 0.95\n",
                "Return on Assets (annualised) % (0.24%) (0.12%) 1.28% (0.18%) 1.30% 0.95%\n"):
        got = _by(BR.read([head + row], FILED)[0])
        assert got[("roa", "Q2 FY27")]["value"] == -0.24 and got[("roa", "Q1 FY27")]["value"] == -0.12 and got[("roa", "Q2 FY26")]["value"] == 1.28
    assert BR.figures_only("(0.24%) (0.12%) 1.28%") is True


# ---------------------------------------------------------------------------------------------------- v3 (22 Dec, from the live /readers/sample pages)
SPLIT_HEAD = """XYZ Small Finance Bank Limited
Statement of Unaudited Financial Results for the quarter and half year ended 30 September 2026
Rs. In Lakhs
SI Particulars Quarter ended Half year ended Year ended
No. 30 September 30 June 2026 30 September 30 September 30 September 31 March 2026
2026 2025 2026 2025
Unaudited Unaudited Unaudited Unaudited Unaudited Audited
"""


def test_a_head_whose_dates_the_pdf_split_over_two_lines_gives_the_columns():
    assert BR.split_dates(SPLIT_HEAD) == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 9, 30), date(2025, 9, 30), date(2026, 3, 31)]
    assert BR.head_columns(SPLIT_HEAD) == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 9, 30), date(2025, 9, 30), date(2026, 3, 31)]
    page = SPLIT_HEAD + """17 Analytical Ratios and other disclosures
(ii) Capital Adequacy Ratio - Basel II (Refer Note 7) 24.14% 23.86% 22.43% 24.14% 22.43% 22.22%
(c)% of Gross NPA to Gross Advances 2.84% 5.40% 8.54% 2.84% 8.54% 5.41%
(d) % of Net NPA to Net Advances 0.34% 0.83% 3.83% 0.34% 3.83% 1.77%
"""
    vals, checks = BR.read([page], date(2026, 10, 29))
    got = {(v["kpi"], v["period"]): v["value"] for v in vals}
    assert checks == {} and got[("car", "Q2 FY27")] == 24.14 and got[("gnpa", "Q1 FY27")] == 5.40 and got[("nnpa", "Q2 FY26")] == 3.83


def test_split_dates_never_guesses_when_the_years_do_not_match_the_dates_without_one():
    assert BR.split_dates(SPLIT_HEAD.replace("2026 2025 2026 2025", "2026 2025 2026")) == []
    assert BR.split_dates("Quarter ended 30.09.2026 30.06.2026 30.09.2025") == []         # nothing split: the usual reader's head
    assert BR.split_dates("30 Februa 2026") == []


def test_cet1_printed_as_common_equity_tier_cet_1_or_scanned_as_get_1_is_read():
    head = """ABC Bank Limited Standalone (Rs in crore)
Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""
    for line in ("(a) Common Equity Tier (CET) 1 ratio 31.36 31.30 29.40 31.36 29.40 32.27", "(a) GET 1 Ratio 31.36 31.30 29.40 31.36 29.40 32.27"):
        page = head + "(ii) Capital Adequacy ratio (%) Under Basel III 32.39 32.33 30.96 32.39 30.96 33.73\n" + line + "\n"
        vals, checks = BR.read([page], date(2026, 10, 26))
        got = {(v["kpi"], v["period"]): v["value"] for v in vals}
        assert checks == {} and got[("cet1", "Q2 FY27")] == 31.36 and got[("car", "Q2 FY27")] == 32.39, line


def test_a_note_in_brackets_and_a_dash_between_words_are_not_columns():
    assert BR._wordless(" - Basel II (Refer Note 7) 24.14% 23.86%").split() == ["Basel", "II", "24.14%", "23.86%"]
    assert BR._wordless(" (0.24) - 1.10 (%)").split() == ["(0.24)", "-", "1.10", "(%)"]


def test_a_dash_between_the_label_and_its_figures_and_a_payments_banks_capital_adequacy():
    head = """ABC Bank Limited Standalone (Rs in crore)
Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""
    page = head + ("(v) Return on Assets (average) - (Annualized) 0.85% 0.45% 0.49% 0.66% 0.38% 0.53%\n"
                   "Capital Adequacy Ratio(%) 79.89% 82.58% 77.19% 79.89% 77.19% 83.95%\n")
    vals, checks = BR.read([page], date(2026, 10, 26))
    got = {(v["kpi"], v["period"]): v["value"] for v in vals}
    assert checks == {} and got[("roa", "Q2 FY27")] == 0.85 and got[("car", "Q1 FY27")] == 82.58
    seven = head + "(v) Return on Assets - 0.85% 0.45% 0.49% 0.66% 0.38% 0.53% 0.61%\n"       # a dash and seven figures: still too many, dropped
    assert BR.read([seven], date(2026, 10, 26)) == ([], {"roa: 8 figures for 6 columns": 1})
