"""Task #887 (27 Dec 2026, the results-filing audit of the live values): a results filing's sentence was read as a row of figures, and the
industry readers took a note or list number, a duration, a company's name, a bound or another date's figure. Each case below gives nothing,
and the tables and sentences that are the measure are still read. The lines are made up; no company's figures."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.kpireg import bank_results as BR
from finlit.kpireg import deck_more as DM
from finlit.kpireg import insurance_results as IR
from finlit.kpireg import nbfc_results as NR

F = date(2026, 10, 30)
H = "Particulars Quarter ended\n30.09.2026 30.06.2026 30.09.2025\n"


def _got(fn, text):
    vals, checks = fn([text], F)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}, checks


# ---------------------------------------------------------------------------------------------------- the lender and insurer results readers
@pytest.mark.parametrize("fn,line", [
    (NR.read, "The Capital Adequacy Ratio (CAR) of the company as at 30th September 2026 stood at 19.4%"),
    (NR.read, "Liquidity Coverage Ratio was 210.5% as on September 30, 2026"),
    (NR.read, "cash equivalents as at September 30, 2026, considered for the Liquidity Coverage Ratio as per the RBI notification"),
    (IR.read, "Persistency on the premium basis for the 13th month and 61st month was 70.1% and 50.2% respectively."),
])
def test_a_sentence_or_a_date_is_never_read_as_a_row_of_figures(fn, line):
    got, checks = _got(fn, H + line + "\n")
    assert got == {}, (line, got)


def test_the_rows_are_still_read_and_a_label_that_runs_on_in_words_too():
    got, _ = _got(NR.read, H + "Liquidity Coverage Ratio (as per RBI guidelines) (refer note 7) 250% 240% 300%\n")
    assert got == {("lcr", "Q2 FY27"): 250.0, ("lcr", "Q1 FY27"): 240.0, ("lcr", "Q2 FY26"): 300.0}
    got, _ = _got(IR.read, H + "13th month 81.1% 80.5% 79.9%\n")
    assert got[("persistency_13m", "Q2 FY27")] == 81.1
    assert BR._sentence("to required solvency margin ratio 196% 201% 205%") is False
    assert BR._sentence("210.5% at the end of the quarter") is True


# ---------------------------------------------------------------------------------------------------- the industry readers on results filings
@pytest.mark.parametrize("key,line,kpi", [
    ("coal", "4. The Production and Offtake of Raw Coal (in quantitative terms) are given below:", "coal_mt"),
    ("transport_infra", "12 Coastal Cargo Handling Private Limited (a subsidiary)", "cargo_mt"),
    ("retail", "v) 250 Stores, Inc. (USA)", "stores"),
    ("restaurants", "6. The Group is in the business of operating restaurants and has one reportable segment", "stores"),
    ("restaurants", "3 Northwind Restaurants Private Limited Wholly Owned Subsidiary", "stores"),
    ("restaurants", "The subsidiary operates 90 outlets in Malaysia as on March", "stores"),
    ("restaurants", "are refurbishing approximately 300 dine-in stores this year", "stores"),
    ("minerals", "Under the lease, construction was to begin within 12 months and production", "ore_production_mt"),
    ("shipping", "3) The market values of the security (vessels) as at September 30, 2026 are based on a valuer's report", "vessels"),
    ("shipping", "(ii) Impairment on certain ships - - - - 41.50", "vessels"),
    ("telecom", "• Our tower network crossed 2,500+ towers as on date.", "towers"),
    ("autos", "a strong quarter lifted by commercial vehicles at >80k units", "vol_cv"),
])
def test_a_note_number_duration_name_bound_or_other_date_is_never_the_figure(key, line, kpi):
    got, checks = _got(DM.reader_for(key), line)
    assert not any(k == kpi for k, _ in got), (line, got, checks)


@pytest.mark.parametrize("key,line,kpi,value", [
    ("airlines", "It had a fleet of 300 aircraft at the end of the quarter", "fleet", 300.0),
    ("airlines", "We carried 1,80,00,000 passengers in the quarter.", "passengers", 18_000_000.0),
])
def test_a_sentence_that_is_the_measure_is_still_read(key, line, kpi, value):
    got, _ = _got(DM.reader_for(key), line)
    assert got.get((kpi, "Q2 FY27")) == value, got


def test_every_reader_that_held_a_withdrawn_results_figure_reads_again():
    assert NR.READER == "nbfc-results-4" and IR.READER == "insurance-results-4" and BR.READER == "bank-results-4"   # nbfc 4: the 52(4) table (#923)
    for key in ("autos", "coal", "minerals", "shipping", "telecom", "retail", "restaurants", "hotels"):
        assert DM.READER[key] == f"{key}-deck-2", key
    assert DM.READER["transport_infra"] == "transport-infra-deck-2"


# ---------------------------------------------------------------------------------------------------- ANSWER-FORMAT's cells
from finlit.kpireg import service as S      # noqa: E402

CELL_KEYS = {"value", "unit", "period", "basis", "source", "display"}


def _cell(**kw):
    c = {"quarter": "Q2 FY27", "kpi": "gnpa", "value": 1.5, "valueText": "1.50%", "unit": "%", "period": "Q2 FY27", "basis": "standalone",
         "source": "rules", "status": "filed", "quoteHasLabel": True, "document": {"kind": "Results filing", "page": 9, "link": "https://x/r.pdf"}}
    c.update(kw)
    return c


def test_a_lenders_cells_have_exactly_the_answer_docs_fields_and_only_filled_labelled_figures():
    block = {"industry": "Banks", "company": {"kpis": {
        "gnpa": [_cell(), _cell(quarter="Q1 FY27", period="Q1 FY27", value=1.6, valueText="1.60%", basis="consolidated; annualised")],
        "car": [_cell(kpi="car", value=None, status="not_filed", reason="not_printed")],
        "casa": [_cell(kpi="casa", value=38.3, valueText="38.30%", quoteHasLabel=False)],
        "debt_equity": [_cell(kpi="debt_equity")]}}}                   # not a bank measure: never taken
    out = S.lender_answer_cells(block)
    assert list(out) == ["gnpa"] and set(out["gnpa"]) == {"Q2 FY27", "Q1 FY27"}
    q2 = out["gnpa"]["Q2 FY27"]
    assert set(q2) == CELL_KEYS and q2 == {"value": 1.5, "unit": "pct2", "period": "Q2 FY27", "basis": "standalone",
                                           "source": "https://x/r.pdf#page=9", "display": "1.50%"}
    assert out["gnpa"]["Q1 FY27"]["basis"] == "consolidated"


def test_an_nbfcs_cells_and_a_company_that_is_no_lender():
    block = {"industry": "Finance (NBFC and housing finance)", "company": {"kpis": {
        "debt_equity": [_cell(kpi="debt_equity", value=4.9, valueText="4.9x", unit="x")], "nim": [_cell(kpi="nim")]}}}
    out = S.lender_answer_cells(block)
    assert out == {"debt_equity": {"Q2 FY27": {"value": 4.9, "unit": "x", "period": "Q2 FY27", "basis": "standalone",
                                               "source": "https://x/r.pdf#page=9", "display": "4.9x"}}}
    assert S.lender_answer_cells({"industry": "IT - Software", "company": {"kpis": {"gnpa": [_cell()]}}}) == {}



# ---------------------------------------------------------------------------------------------------- the 28 live figures as regression cases
# (the coordinator, 27 Dec 2026): each stored line of the 28 wrong results-filing figures (PR #2739), read again by its own reader with the
# filing's date, gives no figure for that measure; 22 distinct lines hold the 28
from datetime import date as _d          # noqa: E402

LIVE = [
    ('BAJAJ-AUTO', 'vol_cv', 'autos', '2026-11-16', 'its strong momentum to register its best-€ver sales yet again; a buoyant quarter that was boosted by commercial vehicles at >100k units'),
    ('LICI', 'persistency_13m', 'insurance', '2026-11-05', 'policies basis for the 13th month and 61st month were 67.58% and 48.33%, respectively. The'),
    ('CHOLAFIN', 'car', 'nbfc', '2026-10-28', 'The Capital Adequacy Ratio (CAR) of the company as o f 30th September 2026, was at 20.62%'),
    ('SAMMAANCAP', 'lcr', 'nbfc', '2026-11-14', '30, 2026, considered for calculation of Liquidity Coverage Ratio as per applicable RBI notification from cash and cash equivalents as at September 30, 2026. Loan assets as at September 30, 2026 include certain loan disbursals in respect of which the cheques issued were presented by the borrowers aft'),
    ('SHRIRAMFIN', 'lcr', 'nbfc', '2026-10-23', 'Liquidity Coverage Ratio was 303.84% as on September 30, 2026'),
    ('SARTELE', 'towers', 'telecom', '2026-11-14', '• Telecom tower network crossed 1,800+ towers as on date.'),
    ('ISFT', 'stores', 'retail', '2026-12-07', 'iv) 123 Stores, Inc. (USA) [Subsidiary of IVPL]'),
    ('BHARATCOAL', 'coal_mt', 'coal', '2026-10-25', '3 . The Production and Of:Rake of Raw Coal (in quantitative terms) are as under:'),
    ('BHARATCOAL', 'coal_mt', 'coal', '2026-07-22', '3. The Production and Offtake of Raw Coal (in quantitative terms) are as under:'),
    ('COALINDIA', 'coal_offtake_mt', 'coal', '2026-02-12', 'Mode wise OFFTAKE (546 Mill Te)'),
    ('ADANIPORTS', 'cargo_mt', 'transport_infra', '2026-10-28', '47 Pearl Cargo Trade Services Private Limited (Adani Vizag Coal Terminal Private Limited)'),
    ('JUBLFOOD', 'stores', 'restaurants', '2026-08-13', 'leadership for the channel, are upgrading approximately 400 dine-in heavy stores and have introduced'),
    ('RBA', 'stores', 'restaurants', '2026-10-29', 'Size: PT SBI operates 137 outlets in Indonesia as on March'),
    ('SAPPHIRE', 'stores', 'restaurants', '2026-10-22', '5. The Group is in the business of operating restaurants and has only one reportable operating segment'),
    ('SPECIALITY', 'stores', 'restaurants', '2026-11-03', '2 The principal business of the Group is operating casual dining re§taLirant§ ctiitlets and confectionary outlets All other activities of the Group'),
    ('TRAVELFOOD', 'ssg', 'restaurants', '2026-11-12', '4. LFL (Like-for-Like) sales growth refers to growth in revenues generated in the equivalent period of the fiscal year for Travel QSR and'),
    ('WESTLIFE', 'stores', 'restaurants', '2026-10-23', '2 Hardcastle Restaurants Private Limited Wholly Owned Subsidiary'),
    ('NMDC', 'ore_production_mt', 'minerals', '2026-11-12', 'As per allotment conditions, construction was to commence within 9 months and production'),
    ('GESHIP', 'vessels', 'shipping', '2026-11-06', '2) The market values of the security (vessels) as at September 30, 2026 have been considered based on the valuation provided by the independent valuers. The Statutory Auditors have not performed any independent procedures in this regard.'),
    ('GESHIP', 'vessels', 'shipping', '2026-08-03', '2) The market values of the security (vessels) as at June 30, 2026 have been considered based on the reports of research agencies appointed by the Company. The Statutory Auditors have not performed any independent procedures in this regard.'),
    ('GESHIP', 'vessels', 'shipping', '2026-01-29', '(i) Impairment on certain ships - - - - - 69.20'),
    ('SHREEJISPG', 'vessels', 'shipping', '2026-08-14', '5. Disclosure of relationships between'),
]


def _reader(ind):
    return {"nbfc": lambda pages, filed: NR.read([H + pages[0]], filed), "insurance": lambda pages, filed: IR.read([H + pages[0]], filed)}.get(
        ind) or DM.reader_for(ind)


@pytest.mark.parametrize("sym,kpi,ind,filed,line", LIVE, ids=[f"{c[0]}-{c[1]}-{c[3]}" for c in LIVE])
def test_each_live_wrong_line_now_gives_no_figure(sym, kpi, ind, filed, line):
    vals, checks = _reader(ind)([line], _d.fromisoformat(filed))
    assert not any(v["kpi"] == kpi for v in vals), (sym, [(v["kpi"], v["period"], v["value"]) for v in vals], checks)


# ---------------------------------------------------------------------------------------------------- near misses that must still read
def test_a_true_30_percent_ratio_in_a_row_is_read():
    got, _ = _got(NR.read, H + "Capital Adequacy Ratio (CRAR) 30.0% 29.5% 28.1%\n")
    assert got == {("car", "Q2 FY27"): 30.0, ("car", "Q1 FY27"): 29.5, ("car", "Q2 FY26"): 28.1}


def test_a_real_3_mt_and_a_real_400_stores_are_read():
    got, _ = _got(DM.reader_for("coal"), "Particulars Q2 FY27 Q1 FY27 Q2 FY26\nCoal production (MT) 3.0 2.8 2.5\n")
    assert got.get(("coal_mt", "Q2 FY27")) == 3.0, got
    got, _ = _got(DM.reader_for("restaurants"), "We operated 400 stores at the end of the quarter.")
    assert got.get(("stores", "Q2 FY27")) == 400.0, got


# ---------------------------------------------------------------------------------------------------- the table-row audit (27 Dec 2026)
# every bank, NBFC and insurer table row of the live read (380 values) read by eye; 11 wrong. Their stored rows under a six-column head:
H6 = "Particulars Quarter ended Half year ended Year ended\n30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026\n"


def test_a_row_whose_columns_of_one_date_disagree_keeps_only_the_proven_column():
    # the half-year column repeats Q2 FY27's 3.1 (proven); the year-earlier columns disagree (NA against 5.0) and Q1 FY27 has no partner
    got, checks = _got(BR.read, H6 + "Gross NPA Ratio 3.1% 5.0% NA 3.1% 5.0% NA\n")
    assert got == {("gnpa", "Q2 FY27"): 3.1} and checks.get("gnpa: columns of one date disagree") == 1
    got, _ = _got(BR.read, H6 + "Net NPA Ratio 0.9% 1.4% NA 0.9% 1.4% NA\n")
    assert got == {("nnpa", "Q2 FY27"): 0.9}
    # LCR is an average over the period: its half-year figure may differ, and the row reads whole
    got, _ = _got(NR.read, H6 + "Liquidity Coverage Ratio (as per RBI guidelines) (refer note x) 287% 281% 346% 267% 346% 224%\n")
    assert got == {("lcr", "Q2 FY27"): 287.0, ("lcr", "Q1 FY27"): 281.0, ("lcr", "Q2 FY26"): 346.0}
    # a figure in the label ("Stage 3") is not the row's first figure
    got, _ = _got(NR.read, H6 + "F Net NPA to Advances net of Stage 3 Provision Ratio (B/D) 2.85% 2.36% 3.07% 2.85% 3.07% 4.12%\n")
    assert got == {("nnpa", "Q2 FY27"): 2.85, ("nnpa", "Q1 FY27"): 2.36, ("nnpa", "Q2 FY26"): 3.07}


def test_the_coordinators_rows_with_words_after_the_figures_still_read():
    for line, kpi, want in [("Provision Coverage Ratio 65.1 66.2 60.5 65.1 60.5 64.0 excluding technical write-offs", "pcr", 65.1),
                            ("CRAR 12.1% 12.4% 11.9% 12.1% 11.9% 12.2% as per RBI norms", "car", 12.1),
                            ("Capital Adequacy Ratio 20.62 21.1 19.5 20.62 19.5 20.0 including interim profit", "car", 20.62)]:
        got, checks = _got(NR.read, H6 + line + "\n")
        assert got.get((kpi, "Q2 FY27")) == want, (line, got, checks)


def test_a_count_the_label_follows_is_not_a_list_number_and_a_part_of_the_bank_is_never_the_bank():
    from finlit.kpireg import deck_results as DR
    vals, _ = DR.read_pharma(["120 ANDAs & 12 NDAs pending approval with USFDA"], F)
    assert any(v["kpi"] == "anda_pending" and v["value"] == 120 for v in vals), vals
    from finlit.kpireg import bank_deck as BD
    vals, _ = BD.read(["3yr CAGR FY23-26: Domestic Deposits – 8.2%; CASA Domestic – 8.9%; Overseas Deposits – 38.6%."], F)
    assert not any(v["kpi"] == "casa" for v in vals), vals


@pytest.mark.parametrize("fn,line,kpi", [
    (BR.read, "Capital Adequacy Ratio (Refer Note 9) 17.0SU/u 17.4411/ 17.21% 17.05% 17.21% 17.30%", "car"),
    (IR.read, "Conservation Ratio Participating Life- Individual & group 81.4% 85.5% 85.9% 83.0% 85.5% 84.6%", "conservation"),
    (IR.read, "Conservation Ratio Non Participating Life 88.0% 87.1% 86.0% 87.5% 86.2% 86.9%", "conservation"),
])
def test_the_table_rows_found_wrong_now_give_nothing(fn, line, kpi):
    got, checks = _got(fn, H6 + line + "\n")
    assert not any(k == kpi for k, _ in got), (line, got, checks)


def test_the_table_rows_that_agree_still_read_and_a_negative_ratio_keeps_its_sign():
    got, _ = _got(BR.read, H6 + "% of Gross NPA 0.61 0.69 1.01 0.61 1.01 0.73\n")
    assert got == {("gnpa", "Q2 FY27"): 0.61, ("gnpa", "Q1 FY27"): 0.69, ("gnpa", "Q2 FY26"): 1.01}
    got, _ = _got(BR.read, H6 + "CET 1 Ratio (%) 16.54o/o 15.61o/a 15.48% 16.54% 15.48% 15,61%\n")     # a scan's "o/o" for "%" stays readable
    assert got[("cet1", "Q2 FY27")] == 16.54
    got, _ = _got(IR.read, H6 + "Conservation Ratio 81.71% 87.90% 84.17% 84.32% 86.68% 85.40%\n")
    assert got[("conservation", "Q2 FY27")] == 81.71
    got, _ = _got(IR.read, H6 + "28 Return on net worth ratio (3.05%) (1.19%) 0.46% (7.46%) 0.26% 6.98%\n")
    assert got[("ronw", "Q2 FY27")] == -3.05 and got[("ronw", "Q1 FY27")] == -1.19
    assert BR._columns_disagree([date(2026, 9, 30), date(2025, 9, 30), date(2026, 9, 30)], [(1.0, True), (2.0, True), (1.0, True)]) is False
    assert BR._columns_disagree([date(2026, 9, 30), date(2026, 9, 30)], [(1.0, True), (None, False)]) is True


def test_the_sources_entries_name_each_cells_document():
    block = {"industry": "Banks", "symbol": "ZZBANK", "company": {"name": "ZZ Bank", "kpis": {
        "gnpa": [_cell(document={"kind": "Results filing", "filed": "2026-10-24", "page": 15, "link": "https://x/r.pdf"})],
        "nnpa": [_cell(kpi="nnpa", value=0.4, valueText="0.40%", document={"kind": "Results filing", "filed": "2026-10-24", "page": 15,
                                                                         "link": "https://x/r.pdf"})]}}}
    src = S.lender_sources(block)
    assert src == {"https://x/r.pdf#page=15": {"id": "s1", "name": "ZZ Bank, results filing", "date": "2026-10-24", "page": 15,
                                               "link": "https://x/r.pdf", "kind": "Results filing"}}


# ---------------------------------------------------------------------------------------------------- the BRSR audit (27 Dec 2026)
def test_brsr_kilo_litre_is_kilolitres_and_a_safety_row_quotes_its_label():
    from finlit.kpireg import brsr as B
    page = ("BUSINESS RESPONSIBILITY AND SUSTAINABILITY REPORT\nParameter FY 2025-26 FY 2024-25\n"
            "Total volume of water withdrawal (in Kilo-Litre) (i + ii + iii + iv + v) 4,20,500 3,10,000\n"
            "Lost Time Injury Frequency Rate (LTIFR) (per one million-person hours worked)\nEmployees 0.12 0\n"
            "No. of fatalities\nEmployees 1 0\n")
    vals, _ = B.read([page], date(2026, 8, 5))
    got = {(v["kpi"], v["period"]): v for v in vals}
    assert got[("water_withdrawal_kl", "FY26")]["value"] == 420500.0                     # was 420.5: "Kilo-Litre" read as litres
    assert got[("fatalities_employees", "FY26")]["quote"].startswith("No. of fatalities / Employees")
    assert got[("ltifr_employees", "FY26")]["quote"].startswith("Lost Time Injury Frequency Rate")
    assert B.READER == "brsr-2"


def test_a_safety_row_under_one_label_is_never_taken_by_another():
    from finlit.kpireg import brsr as B
    # a fatalities label with no row of its own under it must not take the LTIFR table's row
    page = ("BUSINESS RESPONSIBILITY AND SUSTAINABILITY REPORT\nSafety incident Category FY 2025-26 FY 2024-25\n"
            "Lost Time Injury Frequency Rate (LTIFR) (per one million-person hours worked)\nEmployees 0 0\nNo. of fatalities\n")
    vals, _ = B.read([page], date(2026, 8, 5))
    assert not any(v["kpi"].startswith("fatalities") for v in vals), vals
