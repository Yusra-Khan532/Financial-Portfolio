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
    assert X.match_measures("How many stores does Testco have?", _block(RETAIL), "Testco Ltd", "TESTCO") == ["stores"]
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
@pytest.mark.parametrize("question,starts", [
    ("Freshfield Power's profit doubled, is that real?", "No: Freshfield Power Ltd's net profit fell 19.2% on the Sep 2025 quarter, to ₹210 Cr; it did not double."),
    ("Freshfield Power revenue halved?", "No: Freshfield Power Ltd's revenue rose 4.2% on the Sep 2025 quarter, to ₹2,500 Cr; it did not halve."),
    ("Freshfield Power's profit fell, why?", "Yes: Freshfield Power Ltd's net profit fell 19.2% on the Sep 2025 quarter, to ₹210 Cr."),
    ("Freshfield Power's revenue fell?", "No: Freshfield Power Ltd's revenue rose 4.2% on the Sep 2025 quarter, to ₹2,500 Cr; it did not fall."),
    ("Freshfield Power profit jumped 50%?", "No: Freshfield Power Ltd's net profit fell 19.2% on the Sep 2025 quarter, to ₹210 Cr, not 50%."),
    ("Freshfield Power turned to a loss?", "No: Freshfield Power Ltd's net profit was ₹210 Cr in the Sep 2026 quarter; it did not turn to a loss."),
    ("Freshfield Power profit hit a record?", "No: Freshfield Power Ltd's net profit of ₹210 Cr in the Sep 2026 quarter is below the Jun 2026 quarter's ₹320 Cr, the highest of the 5 quarters FinLit holds."),
])
def test_a_claim_in_the_question_is_checked_against_the_held_change_first(question, starts):
    items = X.claim_items("Freshfield Power Ltd", FELL, False, question)
    assert items[0]["text"].startswith(starts), items[0]["text"]


def test_a_loss_claim_is_checked_on_the_size_of_the_loss():
    loss = _q([400, 380, 350, 330, 320], [10, -5, -20, -25, -30], [-500, -350, -260, -300, -220])
    assert X.claim_items("Garuda Air Ltd", loss, False, "Garuda Air losses doubled?")[0]["text"].startswith(
        "No: in the Sep 2026 quarter, Garuda Air Ltd's net loss narrowed from ₹500 Cr in the Sep 2025 quarter to ₹220 Cr; it did not double.")
    assert X.claim_of("Why did Garuda Air's profit fall?") is None                   # a question, not a claim: the why lines answer it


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
