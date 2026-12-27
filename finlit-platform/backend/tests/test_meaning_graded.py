"""Two grades of a match (the coordinator, 27 Dec 2026, after the fourth unseen set of 30 bank questions): EXACT, the measure's own name,
short form or a listed synonym, answered as before; MEANT, matched by meaning only, whose first line says what the measure is, in the
registry's own definition, as the closest figure FinLit holds, so a near miss reads as an honest nearest figure. A MEANT match never stands
when the question holds a word of a kind the measure can't hold (an amount unit or count against a ratio, an addition in the period, two
things set against each other), and a small lead inside a pair the data lists as confused gives none. Every figure is synthetic."""
import pytest

from finlit.ask import companies
from finlit.ask import companyexplain as X
from finlit.ask import meaningmatch as M
from test_company_default import BANK_BLOCK, FELL, GW, _cell, three  # noqa: F401  (the fixture)


# the coordinator's three wrong answers of the fourth set: each now gives no match, for the kind of word it holds
@pytest.mark.parametrize("question", [
    "new bad loans this quarter at union bank",
    "how much interest is left after paying depositors at hdfc bank in rupees",
    "does kotak lend more than it takes in deposits",
])
def test_the_three_wrong_answers_of_the_fourth_set_give_no_match(question):
    got = M.match(question, "Banks", drop=["union", "bank", "hdfc", "kotak"])
    assert got["id"] is None and got["grade"] is None, got


@pytest.mark.parametrize("question, kind", [
    ("what is the margin it earns on loans in crore", "amount"),
    ("how many rupees does it earn on its loans after paying depositors", "amount"),
    ("how much does the bank earn on its loans after paying depositors in lakh", "amount"),
    ("how many loans turned bad in the quarter", "amount"),
    ("fresh slippages at the bank this quarter", "addition"),
    ("new npas added this quarter", "addition"),
    ("how much lending went bad in the period", "addition"),
    ("does the bank lend more than it raises in deposits", "two things"),
    ("are its bad loans bigger than the money set aside for them", "two things"),
    ("do its deposits exceed its loans", "two things"),
])
def test_a_word_of_a_kind_the_measure_cant_hold_refuses_a_match_by_meaning(question, kind):
    assert M.match(question, "Banks")["id"] is None
    # the kind itself, against each ratio measure of the file (two things: against every measure)
    for mid in ("nim", "gnpa", "casa", "credit_cost"):
        assert kind in (M.refused_kind(question, mid) or ""), (question, mid)
    if kind == "two things":
        assert "two things" in M.refused_kind(question, "net_profit")
    else:                                              # an amount line can be said in rupees, or as new borrowings
        assert M.refused_kind(question, "net_profit") is None


@pytest.mark.parametrize("question, mid", [
    ("how much does it earn on its loans after paying depositors", "nim"),
    ("is the margin it earns on its loans higher than last year", "nim"),          # a period after "than": one measure's own past
    ("how many of its deposits are in savings and current accounts", "casa"),      # "how many of": a share, not a count
    ("how much of its deposits sit in cheap savings and current accounts", "casa"),
    ("fresh provisions on loans this quarter", None),                              # fresh provisions are not an addition of loans
])
def test_the_ordinary_ways_of_asking_still_match_by_meaning(question, mid):
    got = M.match(question, "Banks")
    if mid:
        assert (got["id"], got["grade"]) == (mid, "meant"), got
    assert M.refused_kind(question, "credit_cost") is None


def test_a_results_line_said_by_its_own_name_is_exact_and_one_meant_is_meant():
    assert M.match("net profit q2", "Banks")["grade"] == "exact"
    assert M.match("operating profit", "Banks")["grade"] == "exact"
    assert M.match("how much does it earn on its loans after paying depositors", "Banks")["grade"] == "meant"
    assert M.match("what is the weather", "Banks")["grade"] is None


def test_a_small_lead_inside_a_confused_pair_gives_none_and_outside_a_pair_does_not():
    assert M.near_pair("Banks", [(0.6, "car"), (0.3, "cet1")])            # car and cet1: confused, lead 0.3
    assert M.near_pair("Banks", [(0.6, "pcr"), (0.2, "credit_cost")])
    assert not M.near_pair("Banks", [(0.9, "car"), (0.05, "cet1")])       # a clear lead
    assert not M.near_pair("Banks", [(0.6, "car"), (0.3, "casa")])        # not a pair the data lists
    assert not M.near_pair("Banks", [(0.9, "car")])
    assert M.PAIR_MARGIN == 0.55                                          # measured on the bank file (see the constant's note)


NIM_BLOCK = dict(BANK_BLOCK, kpis=BANK_BLOCK["kpis"] + [{"id": "nim", "name": "Net interest margin (NIM)", "definition":
                                                         "What the bank earns on its loans after paying depositors, as a share of its assets."}],
                 company=dict(BANK_BLOCK["company"], kpis=dict(BANK_BLOCK["company"]["kpis"], nim=[_cell("Q2 FY27", 2.9, "2026-10-18", 9),
                                                                                                   _cell("Q1 FY27", 3.1, "2026-07-19", 9)])))


def test_a_meant_measure_says_what_it_is_first_as_the_closest_figure_and_not_twice():
    items = X.measure_items("Sahyog Bank Ltd", NIM_BLOCK, "how much does sahyog bank earn on its loans after paying depositors", False,
                            meant=["nim"], grade="meant")
    lead = items[0]["text"]
    assert lead.startswith("The closest figure FinLit holds is net interest margin (NIM): what the bank earns on its loans after paying "
                           "depositors, as a share of its assets. [FinLit KPI registry: Net interest margin (NIM)] Sahyog Bank Ltd's Net interest "
                           "margin (NIM) fell from 3.10% in Q1 FY27 to 2.90% in Q2 FY27"), lead
    assert not [x for x in items if x["part"] == "define"]              # the definition is said once, in the first line
    exact = X.measure_items("Sahyog Bank Ltd", NIM_BLOCK, "sahyog bank nim", False, meant=["nim"], grade="exact")
    assert exact[0]["text"].startswith("Sahyog Bank Ltd's Net interest margin (NIM) fell from 3.10%")
    assert [x for x in exact if x["part"] == "define"]


def test_a_meant_measure_with_no_filed_figure_is_the_closest_measure_tracked_and_says_it_is_not_filed():
    lead = X.measure_items("Sahyog Bank Ltd", BANK_BLOCK, "how much of sahyog bank's deposits are cheap", False, meant=["casa"],
                           grade="meant")[0]["text"]
    assert lead.startswith("The closest measure FinLit tracks is CASA ratio: low-cost deposits as a share of all deposits. [FinLit KPI registry: "
                           "CASA ratio] FinLit's KPI registry holds no filed CASA ratio for Sahyog Bank Ltd"), lead


def test_the_closest_line_needs_the_registrys_own_definition():
    assert X.closest_line("Net NPA", "", True) is None
    assert X.closest_line("CET1 ratio", "CET1 capital as a share of risk-weighted assets.", True) == (
        "The closest figure FinLit holds is CET1 ratio: CET1 capital as a share of risk-weighted assets. [FinLit KPI registry: CET1 ratio]")
    block = dict(NIM_BLOCK, kpis=[dict(k, definition="") if k["id"] == "nim" else k for k in NIM_BLOCK["kpis"]])
    lead = X.measure_items("Sahyog Bank Ltd", block, "q", False, meant=["nim"], grade="meant")[0]["text"]
    assert lead.startswith("Sahyog Bank Ltd's Net interest margin (NIM) fell")   # no definition: no claim of what it is


def test_match_graded_says_exact_for_the_measures_own_name_and_meant_for_meaning_only():
    assert X.match_graded("What is Sahyog Bank's net interest margin?", NIM_BLOCK, "Sahyog Bank Ltd", "SBANK") == (["nim"], "exact")
    assert X.match_graded("how much does Sahyog Bank earn on its loans after paying depositors", NIM_BLOCK, "Sahyog Bank Ltd",
                          "SBANK") == (["nim"], "meant")
    assert X.match_graded("how much does Sahyog Bank earn on its loans after paying depositors in rupees", NIM_BLOCK, "Sahyog Bank Ltd",
                          "SBANK") == ([], None)
    assert X.match_measures("how much does Sahyog Bank earn on its loans after paying depositors", NIM_BLOCK, "Sahyog Bank Ltd",
                            "SBANK") == ["nim"]


async def test_the_explainer_leads_a_meant_question_with_the_closest_figure(three, monkeypatch):  # noqa: F811
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": NIM_BLOCK})
    card = await X.default_card(gw, "How much does Sahyog Bank earn on its loans after paying depositors?", "SBANK")
    assert card["text"].startswith("The closest figure FinLit holds is net interest margin (NIM): what the bank earns on its loans after paying "
                                   "depositors, as a share of its assets."), card["text"][:300]
    assert "2.90% in Q2 FY27" in card["text"]
    worded = await X.default_card(gw, "Sahyog Bank net interest margin going up or down, and does it matter?", "SBANK")
    assert worded["text"].startswith("Sahyog Bank Ltd's Net interest margin (NIM) fell from 3.10%")   # its own name: answered as before


# set E (the coordinator, 27 Dec 2026): two more kinds, each with its near miss
@pytest.mark.parametrize("question", ["how much capital did yes bank raise this year", "did the government infuse capital into the bank",
                                      "how much did it bring in through a qip", "it issued new shares to lift its capital"])
def test_capital_raised_is_an_event_no_ratio_holds(question):
    assert "an event" in (M.refused_kind(question, "car") or "")
    assert M.match(question, "Banks", drop=["yes"])["id"] is None


def test_capital_held_against_loans_is_no_event():
    assert M.refused_kind("how much capital does yes bank hold against its loans", "car") is None
    assert M.refused_kind("does it have enough capital to absorb losses", "car") is None
    assert M.match("does it have enough capital to absorb losses", "Banks")["id"] == "car"


@pytest.mark.parametrize("question", ["bank of baroda deposits per branch", "profit per employee at the bank", "loans for each customer"])
def test_a_figure_per_branch_employee_or_customer_has_no_measure(question):
    for mid in ("casa", "net_profit", "gnpa"):
        assert "per branch" in (M.refused_kind(question, mid) or "")


def test_a_share_of_deposits_is_no_figure_per_unit():
    assert M.refused_kind("how much of its deposits sit in savings and current accounts", "casa") is None
    assert M.refused_kind("net profit per share", "eps") is None


async def test_gross_bad_loans_percent_is_answered_on_the_whole_path_as_exact(three, monkeypatch):  # noqa: F811
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": NIM_BLOCK})
    q = "Sahyog Bank gross bad loans percent"
    assert M.match(q, "Banks", drop=["sahyog", "bank"])["id"] is None      # the meaning model gives none here
    card = await X.default_card(gw, q, "SBANK")
    assert card["text"].startswith("Sahyog Bank Ltd's Gross NPA fell from 2.30% in Q1 FY27 to 2.10% in Q2 FY27"), card["text"][:200]
