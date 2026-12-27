"""27 Dec 2026 (task #938, the coordinator; A13 owns these readers): the capital goods and construction deck readers found an order book or
inflow in 2 of 92 files, so L&T's, KEC's, Kalpataru's and BEL's kept presentations gave none. The table shape they print (L&T's "Key Financial
Indicators", read on its kept copy of 27 Oct 2026) puts the label IN THE MIDDLE of the row: the quarter's columns before it, the half year's after
("Q2 FY26 Q2 FY27 % Var Particulars H1 FY26 H1 FY27 % Var" / "1158 1477 28% Order Inflow 2102 2557 22%"), and a label-first row fills only the
quarter's columns ("Order Book 6670 8535 28%"). Now, for order book and order inflow only (Spec.mid_row):
  * the figures before the label are matched to the head's first columns: a figure on a quarter's column is that quarter's, a "%" on an empty
    column (the change) is left out, and the half year's figures after the label are never read;
  * a label-first row with fewer figures than the head is matched the same way to its first columns;
  * anything that does not line up exactly (a figure on an empty column, a "%" on a quarter) is dropped with its reason.
The lines below are made up in those shapes (no filing text: the 24 Dec rule); the figures are invented."""
from datetime import date

from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D

FILED = date(2026, 10, 27)
TABLE = ["Key Financial Indicators", "In ₹ bn",
         "Q2 FY26 Q2 FY27 % Var Particulars H1 FY26 H1 FY27 % Var",
         "1200 1500 25% Order Inflow 2100 2600 24%",
         "Order Book 6000 8000 33%",
         "700 800 14% Revenue 1300 1500 15%"]


def _read(lines):
    vals, checks = D.read_deck(["\n".join(lines)], FILED, M.CAPGOODS_SPECS)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}, checks, vals


def test_a_label_in_the_middle_reads_the_quarters_before_it_never_the_half_year_after_it():
    got, _, vals = _read(TABLE)
    assert got[("order_inflow", "Q2 FY27")] == 150000.0 and got[("order_inflow", "Q2 FY26")] == 120000.0   # ₹ bn to ₹ crore
    assert not any(v in (210000.0, 260000.0) for v in got.values())                                          # the half year never read
    q = next(v for v in vals if v["kpi"] == "order_inflow" and v["period"] == "Q2 FY27")
    assert q["page"] == 1 and "Order Inflow" in q["quote"] and q["unit"] == "cr"


def test_a_label_first_row_shorter_than_the_head_reads_its_first_columns():
    got, _, _ = _read(TABLE)
    assert got[("order_book", "Q2 FY27")] == 800000.0 and got[("order_book", "Q2 FY26")] == 600000.0


def test_a_row_that_does_not_line_up_is_dropped():
    bad = TABLE[:3] + ["1200 25% 1500 Order Inflow 2100 2600 24%"]          # a % where a quarter's column is
    got, checks, _ = _read(bad)
    assert not [k for k in got if k[0] == "order_inflow"] and any(k.startswith("order_inflow:") for k in checks)


def test_the_highlights_label_on_its_own_line_is_not_read():
    """"ORDER INFLOW" on one line and "₹ 1500 bn" on the next, with growth lines around: the period is not on the line, so nothing is kept."""
    got, _, _ = _read(["ORDER INFLOW", "₹ 1500 bn", "28% YoY Growth", "New quarterly record", "ORDER BOOK", "₹ 8000 bn"])
    assert got == {}


def test_guidance_an_analysts_question_and_a_half_year_figure_are_never_the_quarter():
    for line in ("Order inflow guidance of ₹ 20,000 crore for the year",
                 "You guided for Rs 20,000 crore of order inflow this year, is that still the target?",
                 "H1 FY27 order inflow was ₹ 2,600 bn",
                 "Order inflow crossed ₹ 1,500 bn in the quarter",
                 "Order book as on 31 March 2026 stood at ₹ 7,000 bn"):
        got, _, _ = _read([line])
        assert got == {}, line


def test_a_plain_sentence_with_one_figure_for_the_quarter_still_reads():
    got, _, _ = _read(["Order inflow for Q2 FY27 at ₹ 1,500 bn"])
    assert got == {("order_inflow", "Q2 FY27"): 150000.0}


def test_other_readers_keep_the_old_row_rule():
    """mid_row is set only on order book and order inflow: a revenue-style row with figures before its label is still not a row elsewhere."""
    assert all(not s.mid_row for specs in M.SPECS.values() for s in specs if s.kpi not in ("order_book", "order_inflow"))
    assert {s.kpi for s in M.CAPGOODS_SPECS if s.mid_row} == {"order_book", "order_inflow"}


def test_the_new_reader_versions_are_withheld_until_their_audit():
    from finlit.kpireg import service as S
    versions = dict((k, v) for k, v, _ in M.SETS)
    assert versions["capgoods"] == "capgoods-deck-3" and versions["construction"] == "construction-deck-2"
    assert {"capgoods-deck-3", "construction-deck-2"} <= set(S.WITHHELD_READERS)


def test_a_stacked_chart_whose_text_does_not_say_which_part_is_which_is_never_read():
    """The coordinator (27 Dec): a stacked chart's text ("Domestic International" with bare figures) does not say which figure is which part,
    so it is never read as a value."""
    chart = ["Order Inflow / Order Book", "In ₹ bn", "500", "600", "800", "900", "Q2 FY26 Q2 FY27", "1500", "1300", "Domestic International",
             "H1 FY26 H1 FY27", "Order Inflow Order Book", "22%", "30-Sep-25 30-Sep-26", "7000", "28%"]
    got, _, _ = _read(chart)
    assert got == {}


# ---------------------------------------------------------------------------------------------------- pharma: the US alone, North America apart
# The coordinator (27 Dec 2026): us_revenue is the US alone, with the label's own words kept as its basis; a North America figure is its own
# KPI, na_revenue ("North America revenue"); the reader's version goes to pharma-deck-4 and is withheld until its audit (A13's conditions).
# The lines are made up in the shapes the decks print; the figures are invented.
PHARMA_FILED = date(2026, 11, 2)


def _pharma(text):
    vals, checks = D.read_pharma([text], PHARMA_FILED)
    return {(v["kpi"], v["period"]): v for v in vals}, checks


def test_a_us_row_is_us_revenue_with_the_labels_words_in_its_basis():
    got, _ = _pharma("Revenue by market (₹ crore) (Consolidated)\nQ2 FY26 Q1 FY27 Q2 FY27 YoY\nUS generics 1,210 1,305 1,350 11.6%\n")
    assert [got[("us_revenue", q)]["value"] for q in ("Q2 FY26", "Q1 FY27", "Q2 FY27")] == [1210, 1305, 1350]
    assert got[("us_revenue", "Q2 FY27")]["basis"] == "consolidated; us generics" and ("na_revenue", "Q2 FY27") not in got


def test_a_north_america_row_is_na_revenue_never_us_revenue():
    got, _ = _pharma("Revenue by market (₹ crore) (Consolidated)\nQ2 FY26 Q2 FY27 YoY\nNorth America 3,100 2,450 -21%\n")
    assert got[("na_revenue", "Q2 FY27")]["value"] == 2450 and got[("na_revenue", "Q2 FY26")]["value"] == 3100
    assert got[("na_revenue", "Q2 FY27")]["basis"] == "consolidated; north america"
    assert not [k for k in got if k[0] == "us_revenue"]


def test_a_line_naming_the_us_with_canada_or_north_america_is_neither_alone():
    got, _ = _pharma("Revenue by market (₹ crore)\nQ2 FY27\nUS & Canada 1,350\n")
    assert got == {}


def test_a_rupee_million_row_with_the_quarter_and_half_year_columns_still_reads():
    """A13's regression shape (a big drug maker's ₹ mn table: quarter, last year's quarter, change, half year, last year's, change), with
    invented figures: the quarter is read in crore."""
    page = ("Formulation sales by market (₹ mn) (Consolidated)\nQ2 FY27 Q2 FY26 YoY H1 FY27 H1 FY26 YoY\n"
            "US 41,250 40,100 2.9% 81,350 79,800 1.9%\n")
    got, _ = _pharma(page)
    assert got[("us_revenue", "Q2 FY27")]["value"] == 4125.0 and got[("us_revenue", "Q2 FY26")]["value"] == 4010.0
    assert got[("us_revenue", "Q2 FY27")]["basis"] == "consolidated; us"


def test_na_revenue_is_in_the_registry_and_the_pharma_reader_is_withheld():
    from finlit.kpireg import registry as R
    from finlit.kpireg import service as S
    kpi = R.PHARMA.kpis[R.PHARMA.kpi_ids.index("na_revenue")]
    assert kpi.name == "North America revenue" and kpi.unit == "cr"
    assert "North America" not in R.PHARMA.kpis[R.PHARMA.kpi_ids.index("us_revenue")].definition.replace("never North America", "")
    assert D.PHARMA_READER == "pharma-deck-4" and "pharma-deck-4" in S.WITHHELD_READERS


def test_a_year_to_date_or_approximate_figure_with_no_head_is_never_the_quarter_even_shaped_like_a_row():
    """The first eye check (27 Dec 2026): a highlights bullet "YTD Order Intake of ~Rs. 1,200 Cr" looks like a row (only "of", the unit and
    one figure after the label), so the sentence checks were skipped and it was kept as the quarter's inflow. A year-to-date or approximate
    figure with no head of periods is never the quarter's own. Made-up lines."""
    for line in ("•YTD Order Intake of ~Rs. 1,500 Cr", "• Order Intake YTD Rs. 1,500 Cr", "Order inflow year to date Rs 1,500 Cr",
                 "Order book of over Rs. 8,000 Cr", "Order Intake ~Rs. 1,500 Cr"):
        for lines in ([line], ["Key Business Highlights – Q2 FY27", "•Revenues of Rs. 3,000 Cr", line]):   # a slide title as a one-column head
            got, checks, _ = _read(lines)
            assert got == {}, lines


# ---------------------------------------------------------------------------------------------------- the coordinator's four points (27 Dec 2026)
def test_gross_or_net_is_read_from_the_tables_own_head_or_total_line_never_by_company():
    page = ("Formulation sales by market (₹ mn) (Consolidated)\nQ2 FY27 Q2 FY26 CHANGE H1FY27 H1FY26 CHANGE\nFormulation\n"
            "India 52,000 46,000 13.0% 1,02,000 92,000 10.9%\nUS 41,250 40,100 2.9% 81,350 79,800 1.9%\n"
            "Sub-total 93,250 86,100 8.3% 1,83,350 1,71,800 6.7%\nGross Sales 97,000 89,500 8.4% 1,90,000 1,78,000 6.7%\n")
    got, _ = _pharma(page)
    assert got[("us_revenue", "Q2 FY27")]["basis"] == "consolidated; gross sales; us"
    assert got[("india_revenue", "Q2 FY27")]["basis"].startswith("consolidated; gross sales")
    net = page.replace("Gross Sales", "Net Sales")
    assert _pharma(net)[0][("us_revenue", "Q2 FY27")]["basis"] == "consolidated; net sales; us"
    plain = page.replace("Gross Sales 97,000 89,500 8.4% 1,90,000 1,78,000 6.7%\n", "")
    assert _pharma(plain)[0][("us_revenue", "Q2 FY27")]["basis"] == "consolidated; us"            # the table says neither: nothing added
    # a later table's total is not this table's: the next head of periods ends the block
    two = plain + "Q2 FY27 Q2 FY26\nGross Sales 97,000 89,500\n"
    assert _pharma(two)[0][("us_revenue", "Q2 FY27")]["basis"] == "consolidated; us"


def test_a_page_that_names_no_basis_says_so_beside_the_figure():
    """Said where the figure is shown (service.cell), for every reader's values, stored or new; the stored basis stays as read."""
    from finlit.kpireg import service as S
    _, _, vals = _read(TABLE)
    assert {v["basis"] for v in vals} == {""}
    assert S.basis_text("") == S.NOT_STATED == "basis not stated on the page"
    assert S.basis_text("qoq") == "basis not stated on the page; qoq" and S.basis_text("consolidated; usa") == "consolidated; usa"
    # A13's review: a scope stated anywhere counts (the formula KPIs' "worked out ... consolidated column"), and a count has no scope
    derived = "worked out by FinLit from the results filing's consolidated column: 100 x (revenue - materials) / revenue"
    assert S.basis_text(derived, "%") == derived
    assert S.basis_text("", "count") == "" and S.basis_text("as on 30 Sep", "units") == "as on 30 Sep"
    assert S.basis_text("", "cr") == S.NOT_STATED and S.basis_text("qoq", "%") == "basis not stated on the page; qoq"
    v = {"id": 1, "kpi": "order_book", "value": 853500.0, "unit": "cr", "period": "Q2 FY27", "basis": "", "source": "rules", "made_at": None,
         "kind": "Investor presentation", "filed": FILED, "page": 6, "link": "https://example.com/x.pdf", "quote": "Order Book 6670 8535 28%"}
    assert S.cell(v, {})["basis"] == "basis not stated on the page"


def test_a_count_at_a_point_in_time_with_no_date_of_its_own_is_never_a_quarters():
    filed = date(2026, 11, 26)
    vals, _ = D.read_pharma(["US highlights\n120 ANDAs & 12 NDAs pending approval with USFDA\n"], filed)
    assert [(v["kpi"], v["period"], v["period_end"], v["value"]) for v in vals] == \
        [("anda_pending", "as given in the document of 26 Nov 2026", filed, 120.0)]
    vals, _ = D.read_pharma(["Q2 FY27\nCumulative ANDAs filed: 512\n"], filed)
    assert [v["period"] for v in vals] == ["as given in the document of 26 Nov 2026"]
    vals, _ = D.read_pharma(["ANDAs pending approval as of Q2 FY27: 118\n"], filed)      # a period printed on the line: that quarter
    assert [v["period"] for v in vals] == ["Q2 FY27"]
    vals, _ = D.read_pharma(["ANDAs pending approval: 118\n"], None)                       # no date at all: not kept
    assert vals == []


def test_two_documents_more_than_one_percent_apart_on_one_basis_show_neither_until_read():
    from finlit.kpireg import service as S
    end = date(2026, 9, 30)

    def v(value, link, basis="consolidated; us", source="rules", kind="Investor presentation"):
        return {"id": link, "symbol": "KAPPA", "kpi": "us_revenue", "period": "Q2 FY27", "period_end": end, "value": value, "unit": "cr",
                "basis": basis, "link": link, "source": source, "kind": kind, "filed": date(2026, 11, 2), "page": 3, "quote": "US 1,350",
                "made_at": None}
    assert set(S.disagree([v(1350, "a"), v(1340, "b")])) == set()                                      # 0.7% apart: the usual pick
    assert set(S.disagree([v(1350, "a"), v(1500, "b")])) == {("KAPPA", "us_revenue", end)}            # 10% apart: neither
    assert set(S.disagree([v(1350, "a"), v(1500, "a")])) == set()                                      # one document: its reader's own rule
    assert set(S.disagree([v(1350, "a", "consolidated; gross sales; us"), v(1250, "b", "consolidated; us")])) == set()   # gross and net: not one basis
    assert set(S.disagree([v(1350, "a", "standalone; us"), v(1500, "b", "consolidated; us")])) == set()
    assert set(S.disagree([v(1350, "a"), v(1500, "b", source="derived")])) == set()                   # a figure FinLit works out is not a document's
    assert set(S.disagree([v(1.24, "a"), v(1.2, "b")])) == set()                                      # one rounds coarser: the same figure
    assert set(S.disagree([v(4347.1, "a"), v(4347.0, "b")])) == set() and set(S.disagree([v(1.24, "a"), v(1.3, "b")])) == {("KAPPA", "us_revenue", end)}
    from finlit.kpireg import registry as R
    t = S.table(R.PHARMA, [{"symbol": "KAPPA", "name": "Kappa Pharma"}], [v(1350, "a"), v(1500, "b")], [], {}, date(2026, 12, 27))
    c = next(x for x in t["companies"][0]["kpis"]["us_revenue"] if x["quarter"] == "Q2 FY27")
    assert c["value"] is None and c["reason"] == "documents_disagree"
    assert sorted((d["link"], d["value"], d["page"]) for d in c["documents"]) == [("a", 1350, 3), ("b", 1500, 3)]   # both, for the eye check
    assert c["why"] == "Two documents give different figures (₹1,350 Cr and ₹1,500 Cr), so FinLit shows neither until one is confirmed."


def test_a_label_that_itself_holds_over_or_to_date_is_not_a_doubt_its_own_words_are_taken_out_first():
    """A13's check (27 Dec 2026): the doubt words are looked for only after the label's own words are taken out, so a measure named "Over 90
    days past due" still reads; the same row with "~" before its figure does not. A cumulative measure ignores only its own "to date"."""
    spec = D.Spec("dpd90", D._p(r"over\s+90\s+days\s+past\s+due"), "%", 0.0, 50.0, rows_only=True)
    vals, _ = D.read_deck(["Q2 FY27\nOver 90 days past due 1.2%\n"], FILED, (spec,))
    assert [(v["period"], v["value"]) for v in vals] == [("Q2 FY27", 1.2)]
    vals, _ = D.read_deck(["Q2 FY27\nOver 90 days past due ~1.2%\n"], FILED, (spec,))
    assert vals == []
    filed = D.Spec("filed_td", D._p(r"andas\s+filed\s+to\s+date"), "count", 1.0, 3000.0, cumulative=True)
    assert [v["value"] for v in D.read_deck(["Q2 FY27\nANDAs filed to date 512\n"], FILED, (filed,))[0]] == [512.0]
    assert D.read_deck(["Q2 FY27\nANDAs filed to date ~512\n"], FILED, (filed,))[0] == []


def test_a_year_earlier_column_restated_in_a_newer_filing_is_not_a_disagreement_the_newest_filing_stands():
    """The coordinator (27 Dec 2026): a later filing printing the same quarter again (the year-earlier column of Q2 FY28's results giving Q2
    FY27) with another figure is a restatement, not a disagreement: the newest filing's figure stands, marked restated only where the filing
    says so. Made-up rows."""
    from finlit.kpireg import service as S
    from finlit.kpireg import registry as R
    end = date(2026, 9, 30)

    def v(value, link, filed, quote="US 1,350"):
        return {"id": link, "symbol": "KAPPA", "kpi": "us_revenue", "period": "Q2 FY27", "period_end": end, "value": value, "unit": "cr",
                "basis": "consolidated; us", "link": link, "source": "rules", "kind": "Investor presentation", "filed": filed, "page": 3,
                "quote": quote, "made_at": None}
    own, later = v(1350, "q2fy27", date(2026, 11, 2)), v(1420, "q2fy28", date(2027, 11, 3), "US (restated) 1,420 1,350")
    assert S.disagree([own, later]) == {}
    assert S.restated([own, later]) == {("KAPPA", "us_revenue", end): later}
    t = S.table(R.PHARMA, [{"symbol": "KAPPA", "name": "Kappa Pharma"}], [own, later], [], {}, date(2027, 12, 27))
    c = next(x for x in t["companies"][0]["kpis"]["us_revenue"] if x["quarter"] == "Q2 FY27")
    assert c["value"] == 1420 and c["document"]["link"] == "q2fy28" and c["restated"] is True
    unsaid = v(1420, "q2fy28", date(2027, 11, 3), "US 1,420 1,350")                      # the filing does not say "restated": stands, not marked
    t = S.table(R.PHARMA, [{"symbol": "KAPPA", "name": "Kappa Pharma"}], [own, unsaid], [], {}, date(2027, 12, 27))
    c = next(x for x in t["companies"][0]["kpis"]["us_revenue"] if x["quarter"] == "Q2 FY27")
    assert c["value"] == 1420 and not c.get("restated")
    assert S.restated([own, v(1352, "q2fy28", date(2027, 11, 3))]) == {}                 # within 1%: the usual pick


def test_a_figure_finlit_worked_out_never_gets_basis_not_stated_and_constant_currency_growth_does():
    from finlit.kpireg import service as S
    base = {"id": 1, "kpi": "ebitda_margin", "value": 20.5, "unit": "%", "period": "Q2 FY27", "made_at": None, "kind": "Results filing",
            "filed": date(2026, 11, 2), "page": 2, "link": "https://example.com/r.pdf", "quote": "x"}
    assert S.cell({**base, "source": "derived", "basis": "worked out by FinLit: 100 x EBITDA / revenue"}, {})["basis"] == \
        "worked out by FinLit: 100 x EBITDA / revenue"
    assert S.cell({**base, "kpi": "cc_growth", "value": 7.2, "source": "rules", "basis": ""}, {})["basis"] == "basis not stated on the page"


# ---------------------------------------------------------------------------------------------------- one basis at a time (the coordinator's runs)
def _bank_cell(values):
    from finlit.kpireg import service as S
    from finlit.kpireg import registry as R
    t = S.table(R.find("banks")[0], [{"symbol": "ZZBANK", "name": "ZZ Bank"}], values, [], {}, date(2027, 12, 27))
    return next(x for x in t["companies"][0]["kpis"]["gnpa"] if x["quarter"] == "Q2 FY27")


def _g(value, basis, kind, link, filed=date(2026, 11, 2), quote=None):
    quote = quote or f"GNPA {value}%"                                             # the figure as printed ("2.0" has one decimal)
    return {"id": link, "symbol": "ZZBANK", "kpi": "gnpa", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": value, "unit": "%",
            "basis": basis, "link": link, "source": "rules", "kind": kind, "filed": filed, "page": 4, "quote": quote, "made_at": None}


BASE = [_g(2.0, "consolidated", "Results filing", "res"), _g(1.0, "standalone", "Investor presentation", "deck")]


def test_the_shown_basis_alone_is_restated_or_disputed_never_the_other():
    """The coordinator's runs on 854c409db (gnpa, Q2 FY27 here): consolidated 2.0 in the results filing, standalone 1.0 in the deck."""
    assert _bank_cell(BASE)["value"] == 2.0 and _bank_cell(BASE)["basis"] == "consolidated"
    later_standalone = BASE + [_g(1.5, "standalone", "Results filing", "res28", filed=date(2027, 11, 3))]
    c = _bank_cell(later_standalone)
    assert c["value"] == 2.0 and c["basis"] == "consolidated"                 # a standalone restatement never enters a consolidated cell
    second_deck = BASE + [_g(1.5, "standalone", "Investor presentation", "deck2")]
    c = _bank_cell(second_deck)
    assert c["value"] == 2.0 and c.get("reason") != "documents_disagree"     # a standalone dispute never blanks the consolidated figure
    restated_shown = BASE + [_g(2.4, "consolidated", "Results filing", "res28", filed=date(2027, 11, 3), quote="GNPA (restated) 2.4%")]
    c = _bank_cell(restated_shown)
    assert c["value"] == 2.4 and c["document"]["link"] == "res28" and c["restated"] is True


def test_a_later_filing_settles_a_disagreement_on_the_shown_basis():
    """Two of the quarter's own documents disagree on the shown basis, and a later filing prints the quarter again: the newest filing's figure
    is the confirmation and is shown, on that basis; never a blank."""
    disputed = BASE + [_g(2.3, "consolidated", "Investor presentation", "deck-c")]
    assert _bank_cell(disputed)["reason"] == "documents_disagree"
    settled = disputed + [_g(2.3, "consolidated", "Results filing", "res28", filed=date(2027, 11, 3))]
    c = _bank_cell(settled)
    assert c["value"] == 2.3 and c["document"]["link"] == "res28" and c["basis"] == "consolidated"


def test_settle_is_one_function_over_the_chosen_rows_for_whoever_lands_second():
    from finlit.kpireg import service as S
    chosen = S.pick(BASE + [_g(2.3, "consolidated", "Investor presentation", "deck-c")])
    out, split, newer = S.settle(BASE + [_g(2.3, "consolidated", "Investor presentation", "deck-c")], chosen)
    k = ("ZZBANK", "gnpa", date(2026, 9, 30))
    assert set(split) == {k} and {d["link"] for d in split[k]} == {"res", "deck-c"} and newer == {}
