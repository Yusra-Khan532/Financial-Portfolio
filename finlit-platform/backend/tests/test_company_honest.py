"""The company explainer answers what was asked, or says so first (B7; the coordinator, 26 Dec 2026, after sealed sets 3 and 4: 1 of 7, then
2 of 8 really answered while the ten-point score rose). Fix the cause, not the cases: A, the "did it answer" check as the last step; B, what is
asked matched to the registry's measures by meaning, for every industry; C, "what to check first"; D, a claim or a span in the question checked
against what is held; E, short forms; F, no empty or untrue filler. (G, the meaning first for a concept question that names a company, is
OWN-AI's #2697 in ladder.unheld.)
Every figure below is synthetic."""
import json

import pytest

from finlit.ask import ladder  # noqa: F401
from finlit.ask import companyexplain as X
from finlit.kpireg import registry as R
from test_company_default import FELL, FULL, GW, ROUTES, SUMMARY, _q, three  # noqa: F401  (three: the fixture)

INDUSTRIES = [v for v in vars(R).values() if type(v).__name__ == "Industry"]


def _block(ind, filed=None, name="Testco Ltd", sym="TESTCO"):
    kpis = {}
    for k, vals in (filed or {}).items():
        kpis[k] = [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v:.2f}%", "status": "filed",
                    "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 7}}
                   for v, q, e in zip(vals, ["Q2 FY27", "Q1 FY27", "Q4 FY26"], ["2026-09-30", "2026-06-30", "2026-03-31"])]
    return {"symbol": sym, "industry": ind.name, "kpis": [{"id": k.id, "name": k.name, "definition": k.definition} for k in ind.kpis],
            "company": {"name": name, "symbol": sym, "kpis": kpis}}


# ------------------------------------------------------------------ B: by meaning, for every industry
def test_every_registry_measure_of_every_industry_is_found_from_a_question_naming_it():
    total = 0
    for ind in INDUSTRIES:
        blk = _block(ind)
        for k in ind.kpis:
            total += 1
            assert k.id in X.match_measures(f"How is Testco's {k.name} moving?", blk, "Testco Ltd", "TESTCO"), (ind.name, k.id)
    assert len(INDUSTRIES) >= 30 and total >= 140


BANKS = next(i for i in INDUSTRIES if i.name == "Banks")
RETAIL = next(i for i in INDUSTRIES if i.name == "Retailing")


def test_a_question_that_means_a_measure_without_its_words_finds_it():
    blk = _block(BANKS, {"car": [16.9, 16.6], "gnpa": [2.1, 2.3]})
    assert X.match_measures("Does Testco have enough capital to absorb losses?", blk, "Testco Ltd", "TESTCO")[0] == "car"
    assert X.match_measures("How many stores does Testco have?", _block(RETAIL), "Testco Ltd", "TESTCO")[0] == "stores"
    assert X.match_measures("How is Testco doing?", blk, "Testco Ltd", "TESTCO") == []          # nothing meant: no measure guessed


# ------------------------------------------------------------------ A: the last step
def test_a_lead_that_does_not_cover_what_was_asked_says_so_first():
    first = "In the Sep 2026 quarter, Testco Ltd's net profit was ₹210 Cr, down 19.2% on the Sep 2025 quarter."
    assert X.honesty_line("Are people leaving Testco?", "Testco Ltd", "TESTCO", first, "quarter") == (
        "FinLit didn't find a figure that answers \"people leaving\" for Testco Ltd; here is what it holds:")
    assert X.honesty_line("How did Testco's profit do?", "Testco Ltd", "TESTCO", first, "quarter") is None            # covered by the lead
    assert X.honesty_line("Testco ke results kaise rahe", "Testco Ltd", "TESTCO", first, "quarter") is None           # the quarter answers it
    assert X.honesty_line("Is Testco a good company?", "Testco Ltd", "TESTCO", first, "business").startswith("FinLit gives no view")
    assert X.honesty_line("What went well at Testco?", "Testco Ltd", "TESTCO", first, "quarter", ["What went well"]) is None
    assert X.honesty_line("x", "Testco Ltd", "TESTCO", "FinLit's KPI registry holds no filed CASA ratio …", "measure") is None


def test_what_was_asked_leaves_out_the_company_politeness_short_forms_and_what_every_answer_covers():
    assert X.asked_words("Please tell me, in two lines, are people leaving Testco Ltd?", "Testco Ltd", "TESTCO") == ["people", "leaving"]
    assert X.asked_words("How is Testco doing these days?", "Testco Ltd", "TESTCO") == []


# ------------------------------------------------------------------ C: what to check first
def test_what_to_check_first_gives_the_industrys_measures_in_the_registrys_order_with_what_is_filed():
    items = X.check_items("Testco Ltd", "TESTCO", _block(BANKS, {"nim": [3.9, 4.0], "car": [16.9]}), ["/learn/sectors/financial-services/banks"])
    assert items[0]["text"] == ("The measures FinLit's KPI registry reads first for Testco Ltd's industry, with what is filed: Net interest margin "
                                "3.90% (Q2 FY27); Capital adequacy ratio (CRAR) 16.90% (Q2 FY27). [FinLit KPI registry]")
    assert items[1]["text"].startswith("CASA ratio: not filed yet for Testco Ltd") and items[-1]["text"].startswith("How to read them: FinLit Learn's guide")
    assert X.lead_of("What would an analyst check first at Testco?") == "check" and X.lead_of("Key things to track at Testco?") == "check"
    assert X.lead_of("What should I check in Testco's order book?") == "measure"


# ------------------------------------------------------------------ D: a claim, a span
Q = "[FinLit company report, quarterly results · consolidated, quarter ended 30 Sep 2026]"


@pytest.mark.parametrize("question,first", [
    ("Freshfield Power's profit doubled, is that real?",
     f"No: Freshfield Power Ltd's net profit fell 19.2% from ₹260 Cr in the Sep 2025 quarter to ₹210 Cr in the Sep 2026 quarter; it did not double. {Q}"),
    ("Freshfield Power revenue halved?",
     f"No: Freshfield Power Ltd's revenue rose 4.2% from ₹2,400 Cr in the Sep 2025 quarter to ₹2,500 Cr in the Sep 2026 quarter; it did not halve. {Q}"),
    ("Freshfield Power profit jumped 50%?",
     f"No: Freshfield Power Ltd's net profit fell 19.2% from ₹260 Cr in the Sep 2025 quarter to ₹210 Cr in the Sep 2026 quarter, not 50%. {Q}"),
    ("Freshfield Power turned to a loss?",
     f"No: Freshfield Power Ltd's net profit went from ₹260 Cr in the Sep 2025 quarter to ₹210 Cr in the Sep 2026 quarter; it did not turn to a loss. {Q}"),
    ("Freshfield Power profit hit a record?",
     f"No: Freshfield Power Ltd's net profit of ₹210 Cr in the Sep 2026 quarter is below the Jun 2026 quarter's ₹320 Cr, the highest of the 5 quarters FinLit holds. {Q}"),
])
def test_a_claim_in_the_question_is_checked_against_the_held_change_first(question, first):
    assert X.claim_items("Freshfield Power Ltd", FELL, False, question)[0]["text"] == first


def test_point_4_a_direction_with_no_period_gives_both_changes_when_they_disagree():
    # revenue rose 4.2% on a year earlier but fell 7.4% on the quarter before: "No" would be false, and so would "Yes"
    assert X.claim_items("Freshfield Power Ltd", FELL, False, "Freshfield Power's revenue fell?")[0]["text"].startswith(
        "Partly: Freshfield Power Ltd's revenue rose 4.2% from ₹2,400 Cr in the Sep 2025 quarter to ₹2,500 Cr in the Sep 2026 quarter, but fell 7.4% on "
        "the Jun 2026 quarter.")
    assert X.claim_items("Freshfield Power Ltd", FELL, False, "Freshfield Power's profit fell, why?")[0]["text"].startswith(
        "Yes: Freshfield Power Ltd's net profit fell 19.2% from ₹260 Cr in the Sep 2025 quarter to ₹210 Cr in the Sep 2026 quarter.")   # both down
    assert X.claim_items("Freshfield Power Ltd", FELL, False, "Freshfield Power's revenue fell sequentially?")[0]["text"].startswith(
        "Yes: Freshfield Power Ltd's revenue fell 7.4% from ₹2,700 Cr in the Jun 2026 quarter to ₹2,500 Cr")                           # the period named


def test_point_1_a_claim_over_years_is_judged_over_those_years_never_on_one_quarter():
    yearly = dict(FELL, yearly={"pl": {"periods": ["FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"net_profit": [500, 620, 760, 880, 1030],
                                                                                                    "revenue": [6000, 6600, 7300, 8100, 8600]}}})
    assert X.claim_items("Freshfield Power Ltd", yearly, False, "Freshfield Power's profit doubled in four years?")[0]["text"].startswith(
        "Yes: Freshfield Power Ltd's net profit rose 106.0% from ₹500 Cr in FY22 to ₹1,030 Cr in FY26, about 2.06 times.")          # 2.06 is within 5%
    assert X.claim_items("Freshfield Power Ltd", yearly, False, "Freshfield Power's sales are up 6% this year?")[0]["text"].startswith(
        "Yes: Freshfield Power Ltd's revenue rose 6.2% from ₹8,100 Cr in FY25 to ₹8,600 Cr in FY26.")
    held3 = dict(FELL, yearly={"pl": {"periods": ["FY24", "FY25", "FY26"], "rows": {"net_profit": [760, 880, 1030]}}})
    assert X.claim_items("Freshfield Power Ltd", held3, False, "Freshfield Power's profit doubled in five years?")[0]["text"] == (
        "FinLit holds three years of yearly results (FY24 to FY26) for Freshfield Power Ltd; it cannot check a claim over five years.")  # never "No"
    cagr = [{"label": "Profit CAGR", "value": 15.0, "unit": "%", "period": "5Y"}]
    assert X.claim_items("Freshfield Power Ltd", held3, False, "Freshfield Power's profit doubled in five years?", cagr)[0]["text"].startswith(
        "Yes: Freshfield Power Ltd's net profit grew 15.0% a year, compounded, over the last 5 years, about 2.0 times in all.")
    assert X.claim_period("profit doubled in five years") == ("years", 5) and X.claim_period("up 40% in FY26") == ("fy", "FY26")
    assert X.claim_period("sales fell this quarter") == ("quarter", None) and X.claim_period("sales fell") == ("none", None)


def test_point_2_yes_only_within_five_per_cent_nearly_up_to_fifteen_else_no():
    def q(np_now):
        return _q([2400, 2300, 2500, 2700, 2500], [700, 640, 720, 800, 610], [100, 230, 280, 320, np_now])
    assert X.claim_items("X Ltd", q(204), False, "X profit doubled?")[0]["text"].startswith("Yes: X Ltd's net profit rose 104.0%")
    assert X.claim_items("X Ltd", q(172), False, "X profit doubled?")[0]["text"].startswith("Nearly: X Ltd's net profit rose 72.0%")
    assert ": near, but not, double." in X.claim_items("X Ltd", q(172), False, "X profit doubled?")[0]["text"]
    assert X.claim_items("X Ltd", q(160), False, "X profit doubled?")[0]["text"].startswith("No: X Ltd's net profit rose 60.0%")
    assert X.claim_items("X Ltd", q(140), False, "X profit up 40%?")[0]["text"].startswith("Yes: X Ltd's net profit rose 40.0%")
    assert X.claim_items("X Ltd", q(135), False, "X profit up 40%?")[0]["text"].startswith("Nearly: X Ltd's net profit rose 35.0%")
    assert X.claim_items("X Ltd", q(130), False, "X profit up 40%?")[0]["text"].startswith("No: X Ltd's net profit rose 30.0%")


def test_point_3_a_turn_claimed_that_was_not_one_says_it_was_already_there():
    loss = _q([400, 380, 350, 330, 320], [10, -5, -20, -25, -30], [-500, -350, -260, -300, -220])
    assert X.claim_items("Garuda Air Ltd", loss, False, "Garuda Air turned to a loss?")[0]["text"].startswith(
        "It was already at a loss: Garuda Air Ltd's net profit went from a loss of ₹500 Cr in the Sep 2025 quarter to a loss of ₹220 Cr")
    assert X.claim_items("Freshfield Power Ltd", FELL, False, "Freshfield Power swung to a profit?")[0]["text"].startswith(
        "It was already in profit: Freshfield Power Ltd's net profit went from ₹260 Cr in the Sep 2025 quarter to ₹210 Cr")
    swung = _q([400, 380, 350, 330, 320], [10, 5, 2, 1, -30], [40, 20, 10, 5, -60])
    assert X.claim_items("X Ltd", swung, False, "X turned to a loss?")[0]["text"].startswith("Yes: X Ltd's net profit went from ₹40 Cr")


def test_a_loss_claim_is_checked_on_the_size_of_the_loss():
    loss = _q([400, 380, 350, 330, 320], [10, -5, -20, -25, -30], [-500, -350, -260, -300, -220])
    assert X.claim_items("Garuda Air Ltd", loss, False, "Garuda Air losses doubled?")[0]["text"].startswith(
        "No: Garuda Air Ltd's net loss narrowed from ₹500 Cr in the Sep 2025 quarter to ₹220 Cr in the Sep 2026 quarter; it did not double.")
    assert X.claim_items("Garuda Air Ltd", loss, False, "Garuda Air losses fell 50%?")[0]["text"].startswith("FinLit gives no percentage on a loss:")
    assert X.claim_of("Why did Garuda Air's profit fall?") is None                   # a question, not a claim: the why lines answer it


INSURANCE = next(i for i in INDUSTRIES if i.name == "Insurance")
FINANCE = next(i for i in INDUSTRIES if i.name.startswith("Finance"))


def _kinded(ind, basic, filed=None):
    b = _block(ind, filed)
    b["basicIndustry"] = basic
    b["kpis"] = [dict(k, appliesTo=list(next(x for x in ind.kpis if x.id == k["id"]).applies or [])) for k in b["kpis"]]
    return b


def test_point_5_a_filed_measure_leads_a_blank_one_and_a_measure_of_another_kind_never_leads():
    general = _kinded(INSURANCE, "General Insurance", {"combined_ratio": [102.4, 103.1]})
    got = X.match_measures("Is Testco's underwriting profitable?", general, "Testco Ltd", "TESTCO")
    assert not {"vnb", "vnb_margin", "ape", "persistency_13m", "persistency_61m", "conservation"} & set(got)     # a life insurer's: never for a general one
    assert X.applies({"appliesTo": ["Life Insurance"]}, general) is False and X.applies({"appliesTo": []}, general) is True
    nbfc = _kinded(FINANCE, "Non Banking Financial Company (NBFC)", {"gnpa": [2.8, 2.6]})
    assert X.match_measures("How safe is Testco's loan book?", nbfc, "Testco Ltd", "TESTCO")[0] == "gnpa"    # the filed Stage 3 before blank Stage 1
    retail = _kinded(RETAIL, "Diversified Retail", {"stores": [412.0, 398.0]})
    assert X.match_measures("Are Testco's old stores selling more?", retail, "Testco Ltd", "TESTCO")[0] == "ssg"   # covers more of the question
    items = X.check_items("Testco Ltd", "TESTCO", general, [])
    assert "Value of new business" not in " ".join(x["text"] for x in items) and "Combined ratio" in items[0]["text"]


async def test_the_claim_rules_hold_on_the_ladder_path(three):
    from test_company_default import GW as GW_, ROUTES as R_
    card = await X.default_card(GW_(R_), "Freshfield Power's revenue fell?", "FRPOWER")
    assert card["text"].startswith("Partly: Freshfield Power Ltd's revenue rose 4.2%")


def test_a_span_beyond_what_is_held_says_what_is_held_never_stretched():
    two = _q([820, 880], [60, 66], [30, 34], ) if False else {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {
        "periods": ["Jun 2026", "Sep 2026"], "periodEnds": ["2026-06-30", "2026-09-30"], "rows": {"revenue": [820, 880], "net_profit": [30, 34]}}}}
    assert X.span_items("Haat Retail Ltd", "HAAT", two, [], None, "How has Haat Retail grown over five years?")[0]["text"] == (
        "FinLit holds two quarters (Jun 2026 to Sep 2026) for Haat Retail Ltd, not five years.")
    three_y = X.span_items("Freshfield Power Ltd", "FRPOWER", dict(FULL, yearly=dict(FULL["yearly"], pl={"periods": ["FY24", "FY25", "FY26"],
                           "rows": {"revenue": [8000, 9000, 9600], "net_profit": [1900, 2100, 2200]}})), [], None, "Freshfield Power profit over three years")
    assert three_y[0]["text"].startswith("Freshfield Power Ltd's net profit by year: FY24 ₹1,900 Cr, FY25 ₹2,100 Cr, FY26 ₹2,200 Cr")
    ten = X.span_items("Freshfield Power Ltd", "FRPOWER", FULL, [{"label": "Profit CAGR", "value": 4.0, "unit": "%", "period": "5Y"}], None,
                       "Freshfield Power growth over ten years?")
    assert ten[0]["text"] == "FinLit holds 3 years of yearly results (FY24 to FY26) and 5-year growth rates for Freshfield Power Ltd, not ten years."
    assert X.span_of("growth over a decade") == 10 and X.span_of("over the last 3 years") == 3 and X.span_of("Tell me about it") is None


# ------------------------------------------------------------------ E: short forms
@pytest.mark.parametrize("question,short", [("two lines on X please", True), ("X in three points", True), ("quick summary of X", True),
                                            ("X, short please", True), ("X ka chhota sa summary", True), ("X in 50 words", True),
                                            ("X's short-term debt?", False), ("X's quick ratio?", False), ("Tell me about X", False)])
def test_short_forms_ask_the_short_level(question, short):
    assert X.asks_short(question) is short


# ------------------------------------------------------------------ F: no empty or untrue filler
async def test_no_empty_section_and_no_reason_filler_reaches_the_member(three):
    card = await X.default_card(GW(ROUTES), "Tell me about Freshfield Power.", "FRPOWER")
    assert "No earlier period, peer or driver is held" not in card["text"] and "No plain-words reading" not in card["text"]


def test_the_claim_and_name_matches_stay_linear_on_long_inputs():
    # CodeQL care on #2699's patterns: a long run of helper verbs, spaces or tabs finishes at once
    import time
    t0 = time.monotonic()
    X.claim_of("did " * 5000 + "it fell")
    X.claim_of("has" + " " * 20000 + "x rose")
    X.concept_term("What is " + "\t" * 20000 + "x")
    X._name_in({"text": "A" + "a " * 10000}, "SYM")
    X.asked_words("x " * 5000, "Testco Ltd", "TESTCO")
    assert time.monotonic() - t0 < 1.0
    assert X.claim_of("X's sales fell") == {"kind": "direction", "down": True}
    assert X.claim_of("Why did X's sales fall? They fell.") == {"kind": "direction", "down": True}   # a statement after the question
    assert X.claim_of("Did X's sales fall?") is None


# ------------------------------------------------------------------ a claim is only checked against the measure it is about (26 Dec 2026)
AUTOS = next(i for i in INDUSTRIES if i.name == "Automobiles")
VEGA = dict(_q([9000, 9300, 9800, 9500, 10100], [1100, 1150, 1260, 1200, 1300], [700, 730, 800, 760, 740]),
            yearly={"bs": {"periods": ["FY25", "FY26"], "rows": {"borrowings": [1000.0, 1300.0], "inventories": [800.0, 900.0]}}})
VEGA_BLOCK = _kinded(AUTOS, "Passenger Cars & Utility Vehicles", {"vol_total": [182000.0, 175000.0, 190000.0]})
VEGA_SUMMARY = {"quote": {"changePct": 2.5, "asOf": "2026-12-26T15:30:00"}}


def _vega(question):
    got = X.claim_items("Vega Motors Ltd", VEGA, False, question, [], "VEGA", VEGA_BLOCK, VEGA_SUMMARY)
    return got[0]["text"] if got else None


@pytest.mark.parametrize("question,first", [
    ("Vega's debt doubled, is that right?", "No: Vega Motors Ltd's borrowings went from ₹1,000 Cr in FY25 to ₹1,300 Cr in FY26"),
    ("Vega's debt rose 30%?", "Yes: Vega Motors Ltd's borrowings went from ₹1,000 Cr in FY25 to ₹1,300 Cr in FY26"),
    ("Vega's NPAs doubled", "FinLit holds no figure for NPAs for Vega Motors Ltd, so it can't check that"),
    ("Vega's margins fell, why?", "No: Vega Motors Ltd's operating margin went from 12.2% in the Sep 2025 quarter to 12.9% in the Sep 2026 quarter"),
    ("Vega's attrition dropped", "FinLit holds no figure for attrition for Vega Motors Ltd, so it can't check that"),
    ("Vega's exports tripled this year", "FinLit's KPI registry holds Vehicles exported by quarter for Vega Motors Ltd, so it can't check a claim over the year."),
    ("Vega's order book grew", "FinLit's company report holds no order book figures for Vega Motors Ltd, so it can't check that"),
    ("record orders at Vega", "FinLit holds no figure for orders for Vega Motors Ltd, so it can't check that"),
    ("why did the share price jump, it rose 20%", "FinLit doesn't check that share-price claim: it holds Vega Motors Ltd's price move for the day only"),
    ("Vega's share price rose today?", "Yes: Vega Motors Ltd's share price rose 2.50% today, as of 2026-12-26."),
    ("Vega's car sales fell?", "FinLit's KPI registry holds no filed Passenger vehicles sold for Vega Motors Ltd, so it can't check that."),   # cars: PV, blank
    ("Vega's vehicle sales fell?", "No: Vega Motors Ltd's Vehicles sold rose from 175000.00% in Q1 FY27 to 182000.00% in Q2 FY27"),
    ("Vega's vehicle sales hit a record?", "No: Vega Motors Ltd's Vehicles sold of 182000.00% in Q2 FY27 is below Q4 FY26's 190000.00%"),
    ("it doubled at Vega?", "No: Vega Motors Ltd's net profit rose 5.7% from ₹700 Cr in the Sep 2025 quarter to ₹740 Cr in the Sep 2026 quarter; it did not double."),
    ("Vega's profit turned to a loss?", "No: Vega Motors Ltd's net profit went from ₹700 Cr in the Sep 2025 quarter to ₹740 Cr in the Sep 2026 quarter; it did not turn to a loss."),
])
def test_a_claim_is_only_checked_against_the_measure_it_is_about(question, first):
    got = _vega(question)
    assert got is not None and got.startswith(first), got
    if not question.startswith(("it doubled", "Vega's profit")):
        assert "net profit" not in got                                              # never another measure's change


def test_a_claim_subject_is_read_from_the_question():
    assert X.claim_subject("Vega's debt doubled", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("part", "debt")
    assert X.claim_subject("Vega's car sales fell", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("registry", "vol_pv")      # units, not revenue
    assert X.claim_subject("Vega's vehicle sales fell", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("registry", "vol_total")
    assert X.claim_subject("Vega's sales fell", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("revenue", None)
    assert X.claim_subject("Vega's earnings doubled", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("profit", None)
    assert X.claim_subject("it doubled", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("none", None)
    assert X.claim_subject("Vega's share price jumped", VEGA_BLOCK, "Vega Motors Ltd", "VEGA") == ("price", None)


def test_the_year_earlier_quarter_is_found_from_the_labels_when_no_period_ends_are_served():
    no_ends = {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
               "rows": {"revenue": [2400, 2300, 2500, 2700, 2500], "net_profit": [260, 230, 280, 320, 210]}}}}
    np_ = next(r for r in X.quarter_rows(no_ends, False) if r["key"] == "net_profit")
    assert np_["year_period"] == "Sep 2025" and round(np_["yoy"], 1) == -19.2
