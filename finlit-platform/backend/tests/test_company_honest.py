"""The company explainer answers what was asked, or says so first (B7; the coordinator, 26 Dec 2026, after sealed sets 3 and 4: 1 of 7, then
2 of 8 really answered while the ten-point score rose). Fix the cause, not the cases: A, the "did it answer" check as the last step; B, what is
asked matched to the registry's measures by meaning, for every industry; C, "what to check first"; D, a claim or a span in the question checked
against what is held; E, short forms; F, no empty or untrue filler. (G, the meaning first for a concept question that names a company, is
OWN-AI's #2697 in ladder.unheld.)
Every figure below is synthetic."""
import json

import re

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
    card = await X.default_card(GW_(R_), "Freshfield Power's EBITDA doubled?", "FRPOWER")
    assert card["text"].startswith("FinLit hasn't checked that claim: this answer can't check ebitda. What it holds: ")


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
    got = X.claim_of("X's sales fell")
    assert {k: got[k] for k in ("kind", "down", "prog", "judged")} == {"kind": "direction", "down": True, "prog": False, "judged": False}
    got = X.claim_of("Why did X's sales fall? They fell.")                                        # a statement after the question
    assert got["kind"] == "direction" and got["down"] is True
    assert X.claim_of("Did X's sales fall?") is None


def test_the_year_earlier_quarter_is_found_from_the_labels_when_no_period_ends_are_served():
    no_ends = {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
               "rows": {"revenue": [2400, 2300, 2500, 2700, 2500], "net_profit": [260, 230, 280, 320, 210]}}}}
    np_ = next(r for r in X.quarter_rows(no_ends, False) if r["key"] == "net_profit")
    assert np_["year_period"] == "Sep 2025" and round(np_["yoy"], 1) == -19.2


# ------------------------------------------------------------------ a verdict only when it is certain (the coordinator, 26 Dec 2026)
# subject x period x unit: a verdict word (Yes / Nearly / No / Partly / It was already) only where expected; everywhere else "FinLit hasn't
# checked that claim: <why>. What it holds: <the nearest figure>". The coordinator's probe figures: profit 500 -> 560, operating profit
# 200 -> 420, borrowings 100 / 205 / 210 / 220 for FY23 to FY26.
COORD = {"meta": {"statement": "consolidated"},
         "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
                              "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
                              "rows": {"revenue": [4000, 4100, 4300, 4500, 4400], "operating_profit": [200, 260, 300, 380, 420],
                                       "net_profit": [500, 510, 540, 600, 560], "eps": [5.0, 5.1, 5.4, 6.0, 5.6]}}},
         "yearly": {"pl": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"revenue": [12000, 14000, 15500, 17000],
                                                                                "operating_profit": [600, 900, 1200, 1785], "net_profit": [300, 410, 520, 620]}},
                    "bs": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"borrowings": [100.0, 205.0, 210.0, 220.0]}}}}


def _nim_cell(q, end, v):
    return {"quarter": q, "periodEnd": end, "value": v, "valueText": f"{v:.2f}%", "status": "filed",
            "document": {"kind": "Results filing", "filed": "2026-10-20", "page": 4}}


COORD_BLOCK = _kinded(BANKS, "Private Sector Bank")
COORD_BLOCK["kpis"] = [dict(k, unit="%") for k in COORD_BLOCK["kpis"]]
COORD_BLOCK["company"]["kpis"] = {
    "nim": [_nim_cell("Q2 FY27", "2026-09-30", 3.10), _nim_cell("Q1 FY27", "2026-06-30", 3.20), _nim_cell("Q4 FY26", "2026-03-31", 3.30),
            _nim_cell("Q3 FY26", "2025-12-31", 3.35), _nim_cell("Q2 FY26", "2025-09-30", 3.42)],
    "gnpa": [_nim_cell("Q2 FY27", "2026-09-30", 2.40), _nim_cell("Q1 FY27", "2026-06-30", 2.10)]}
NOT_TODAY = {"quote": {"changePct": 1.8, "asOf": "2026-12-24T15:30:00"}}
V = ("Yes", "Nearly", "No:", "Partly", "It was already")

TABLE = [  # (question, expected verdict word or None, a phrase the first line must hold)
    ("Vega's operating profit doubled?", "Yes", "operating profit rose 110.0%"),                   # 2.10 times: within 5%
    ("Vega's profit before tax halved?", None, "this answer can't check profit before tax"),
    ("Vega's gross margin fell?", None, "can't check gross margin"),
    ("Vega's net margin fell?", None, "can't check net margin"),
    ("Vega's working capital doubled?", None, "can't check working capital"),
    ("Vega's debt doubled in FY24?", "Yes", "from ₹100 Cr in FY23 to ₹205 Cr in FY24"),
    ("Vega's debt doubled this quarter?", None, "by year only"),
    ("Vega's debt to equity doubled?", None, "can't check debt to equity"),
    ("Vega's net debt halved?", None, "can't check net debt"),
    ("Vega's margins doubled over three years?", None, "can't check margins"),
    ("Vega's operating margin doubled over three years?", "Yes", "from 5.0% in FY23 to 10.5% in FY26"),   # 2.10 times: within 5%
    ("Vega's EV sales tripled?", None, "can't check ev sales"),
    ("Vega's revenue rose but profit fell?", None, "more than one claim"),
    ("Vega's market share dropped?", None, "can't check market share"),
    ("Vega's earnings per share doubled?", "No:", "EPS rose 12.0%"),
    ("Vega's EBITDA doubled?", None, "can't check ebitda"),
    ("Vega's dividend doubled?", None, "can't check dividend"),
    ("Vega's promoter holding fell?", None, "can't check promoter holding"),
    ("Vega's NIM fell 0.3%?", None, "could mean percentage points or per cent"),
    ("Vega's NIM fell 0.3 percentage points?", "Nearly", "fell 0.32 percentage points"),
    ("Vega's net interest margin fell?", "Yes", "from 3.42% in Q2 FY26 to 3.10% in Q2 FY27"),
    ("Vega's gross NPA doubled?", None, "no Gross NPA for the same quarter a year earlier"),
    ("Vega's gross NPA rose on the previous quarter?", "Yes", "from 2.10% in Q1 FY27 to 2.40% in Q2 FY27"),
    ("Vega's share price rose today?", None, "no session today; the last was 2026-12-24"),
    ("why did the share price jump, it rose 20%", None, "not certain what \"it\" refers to"),
    ("it doubled at Vega?", "No:", "net profit rose 12.0%"),
    ("Vega's profit doubled?", "No:", "net profit rose 12.0% from ₹500 Cr in the Sep 2025 quarter to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit rose 12%?", "Yes", "net profit rose 12.0%"),
    ("Vega's profit up 10%?", "No:", "not 10%"),
    ("Vega's profit rose 11%?", "Nearly", "near the 11% said"),
    ("Vega's revenue fell?", "Partly", "but fell 2.2% on the Jun 2026 quarter"),
    ("Vega's revenue fell on the previous quarter?", "Yes", "from ₹4,500 Cr in the Jun 2026 quarter to ₹4,400 Cr"),
    ("Vega's sales fell this quarter?", "No:", "revenue rose 10.0%"),
    ("Vega's car sales fell?", None, "can't check car sales"),
    ("Vega's turnover doubled in five years?", None, "not over 5 years"),
    ("Vega's profit doubled in three years?", "Yes", "from ₹300 Cr in FY23 to ₹620 Cr in FY26"),
    ("Vega's profit turned to a loss?", "No:", "it did not turn to a loss"),
    ("Vega's profit hit a record?", "No:", "below the Jun 2026 quarter's ₹600 Cr"),
    ("Vega's operating profit hit a record?", "Yes", "the highest of the 5 periods FinLit holds"),
    ("Vega's borrowings rose 5%?", "Yes", "from ₹210 Cr in FY25 to ₹220 Cr in FY26"),
    ("Vega's debt turned to a loss?", None, "applies to profit, not borrowings"),
    ("Vega's NIM hit a record?", None, "can't check nim") if False else ("Vega's net interest margin hit a record?", "No:", "below"),
    ("Vega's revenue tripled this year?", "No:", "from ₹15,500 Cr in FY25 to ₹17,000 Cr in FY26"),
    ("Vega's profit rose 37% in FY24?", "Yes", "from ₹300 Cr in FY23 to ₹410 Cr in FY24"),
]


@pytest.mark.parametrize("question,word,phrase", TABLE)
def test_a_verdict_word_appears_only_where_it_is_certain(question, word, phrase):
    got = X.claim_items("Vega Motors Ltd", COORD, False, question, [], "VEGA", COORD_BLOCK, NOT_TODAY)
    first = got[0]["text"]
    assert phrase in first, first
    if word is None:
        assert first.startswith("FinLit hasn't checked that claim: ") and (". What it holds: " in first or "; it holds none" in first), first
        assert ". What it holds: Vega Motors Ltd's net profit" not in first or re.search(r"\bprofit|\bearning|^it\b|\bit\b", question, re.I), first
        assert not first.startswith(V)
    else:
        assert first.startswith(word), first


def test_the_table_is_at_least_forty_and_mostly_no_verdict():
    assert len(TABLE) >= 40 and sum(1 for _, w, _ in TABLE if w is None) >= 18


def test_todays_share_price_claim_needs_todays_session():
    from datetime import datetime, timedelta, timezone
    today = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()
    got = X.claim_items("Vega Motors Ltd", COORD, False, "Vega's share price rose today?", [], "VEGA", COORD_BLOCK,
                        {"quote": {"changePct": 1.8, "asOf": today + "T15:30:00"}})
    assert got[0]["text"].startswith(f"Yes: Vega Motors Ltd's share price rose 1.80% today, {today}.")
    assert X.subject_phrase("Is it true that Vega's operating profit doubled", "Vega Motors Ltd", "VEGA") == "operating profit"
    assert X.subject_phrase("record orders at Vega", "Vega Motors Ltd", "VEGA") == "orders"


# ------------------------------------------------------------------ the words after the claim word (the coordinator, 26 Dec 2026)
# The subject is right in every row; the tail varies. A verdict word only where every word after the claim word is read: a period FinLit
# resolves, an amount within the bands, a per cent, a confirmation or "why". A comparison, "every year", a calendar year, a half year or a
# word off the lists: no verdict, saying which part.
TAIL = [  # (question, expected first words or None for no verdict, a phrase the first line must hold)
    ("Vega's profit rose to 900 crore, right?", "No:", "it ended at ₹560 Cr, not the ₹900 Cr said"),
    ("Vega's profit rose by 600 crore", "No:", "the change was ₹60 Cr, not the ₹600 Cr said"),
    ("Vega's profit rose to ₹560 crore", "Yes", "it ended at ₹560 Cr."),
    ("Vega's profit rose by ₹60 crore, right?", "Yes", "the change was ₹60 Cr."),
    ("Vega's profit rose 12% to ₹600 crore", "Nearly", "not the ₹600 Cr said"),
    ("Vega's profit rose to 900", None, "the amount \"to 900\" has no unit"),
    ("Vega's operating profit doubled in the March quarter", None, "no operating profit for the quarter ending March 2025"),
    ("Vega's operating profit doubled in the September quarter", "Yes", "from ₹200 Cr in the Sep 2025 quarter to ₹420 Cr in the Sep 2026 quarter"),
    ("Vega's revenue fell in the June quarter", None, "no revenue for the quarter ending June 2025"),
    ("Vega's profit rose in Q2 FY27", "Yes", "from ₹500 Cr in the Sep 2025 quarter to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit rose in Q1 FY27", None, "quarter ending June 2025, a year before the June 2026 quarter"),
    ("Vega's profit rose in the quarter ended September 2026", "Yes", "to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit fell last year", "No:", "FinLit took FY26, the latest financial year it holds"),
    ("Vega's profit rose in FY2025-26", "Yes", "from ₹520 Cr in FY25 to ₹620 Cr in FY26"),
    ("Vega's profit doubled since FY23", "Yes", "from ₹300 Cr in FY23 to ₹620 Cr in FY26"),
    ("Vega's profit doubled since the Sep 2025 quarter", "No:", "from ₹500 Cr in the Sep 2025 quarter to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit doubled since 2020", None, "\"since 2020\" names a calendar year"),
    ("Vega's profit doubled in 2024", None, "2024 is a calendar year"),
    ("Vega's revenue fell in the last six months", None, "not for \"six months\""),
    ("Vega's profit rose this week", None, "not by week"),
    ("Vega's profit rose 12% today", None, "not for a day"),
    ("Vega's profit rose less than its peers", None, "it compares profit with something else"),
    ("Vega's profit grew faster than revenue", None, "it compares profit with something else"),
    ("Vega's revenue rose more than its profit", None, "it compares revenue with something else"),
    ("Vega's sales rose 10% every year", None, "a change in every period"),
    ("Vega's profit rose, said my broker", None, "didn't check the part \"said my broker\""),
    ("Vega's operating margin rose", "Yes", "rose 4.55 percentage points"),
    ("Vega's operating margin fell last year", "No:", "rose 2.76 percentage points, from 7.7% in FY25 to 10.5% in FY26"),
    ("Vega's operating margin rose to 9.5%", "Yes", "it ended at 9.5%"),
    ("Vega's profit fell 5 points", None, "points apply to a measure in per cent"),
    ("Vega's profit more than doubled", "No:", "1.12 times; that is not more than double"),
    ("Vega's operating profit more than doubled", "Yes", "about 2.10 times"),
    ("Vega's operating profit almost doubled", "Yes", "about 2.10 times"),
    ("Vega's profit nearly doubled", "No:", "that is not nearly double"),
    ("Vega's profit rose by more than 10%", "Yes", "net profit rose 12.0%"),
    ("Vega's profit rose by more than 15%", "No:", "not more than 15%"),
    ("Vega's profit less than doubled", None, "\"less than\" is a claim this answer doesn't check"),
    ("Vega's profit did not fall, right?", "It did not fall", "net profit rose 12.0%"),
    ("Vega's profit did not rise", "It did rise", "net profit rose 12.0%"),
    ("Vega's operating profit didn't double, did it?", "It did double", "operating profit rose 110.0%"),
    ("Vega ka profit double ho gaya kya?", "No:", "it did not double"),
    ("Vega ka operating profit double ho gaya kya?", "Yes", "about 2.10 times"),
    ("Vega's profit rose year on year", "Yes", "in the Sep 2025 quarter to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit rose 12% sequentially", "No:", "fell 6.7% from ₹600 Cr in the Jun 2026 quarter"),
    ("Vega's revenue rose compared to last year", "Yes", "from ₹15,500 Cr in FY25 to ₹17,000 Cr in FY26"),
    ("Vega's EPS rose to ₹5.60", "Yes", "it ended at ₹5.60"),
    ("Vega's revenue halved, what happened?", "No:", "it did not halve"),
]
METRICS = [{"label": "Promoter Holding", "value": 54.8, "unit": "%", "period": "Sep 2026"}]


@pytest.mark.parametrize("question,word,phrase", TAIL)
def test_every_word_after_the_claim_word_is_read_or_the_claim_is_not_judged(question, word, phrase):
    first = X.claim_items("Vega Motors Ltd", COORD, False, question, METRICS, "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
    assert phrase in first, first
    if word is None:
        assert first.startswith("FinLit hasn't checked that claim: ") and not first.startswith(V), first
    else:
        assert first.startswith(word), first
    assert "rose 90.9%" not in first and not re.search(r"margin (?:rose|fell) [\d.]+% from", first), first     # a % measure moves in points


def test_the_tail_table_is_at_least_thirty_with_both_kinds():
    assert len(TAIL) >= 30 and sum(1 for _, w, _ in TAIL if w is None) >= 12 and sum(1 for _, w, _ in TAIL if w) >= 12


def test_a_negated_claim_never_opens_with_yes_or_no():
    for q in ("Vega's profit did not fall, right?", "Vega's profit hasn't risen", "Vega's revenue did not drop", "Vega's profit has not doubled"):
        first = X.claim_items("Vega Motors Ltd", COORD, False, q, [], "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
        assert first.startswith(("It did", "It nearly")) and not first.startswith(V), (q, first)


def test_what_it_holds_is_the_subjects_own_figure_or_left_out():
    cases = {"Vega's promoter holding fell?": "promoter holding is 54.80% (Sep 2026)", "Vega's customers doubled?": "it holds none for customers",
             "Vega's market share dropped?": "it holds none for market share", "Vega's dividend doubled?": "it holds none for dividend"}
    for q, want in cases.items():
        first = X.claim_items("Vega Motors Ltd", COORD, False, q, METRICS, "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
        assert want in first and "net profit" not in first and "share price" not in first, (q, first)


def test_the_tail_reader_stays_linear_on_long_inputs():
    import time
    t0 = time.time()
    X.claim_tail("in the " * 20000 + "quarter")
    X.claim_items("Vega Motors Ltd", COORD, False, "Vega's profit rose " + "by " * 20000, [], "VEGA", COORD_BLOCK, NOT_TODAY)
    assert time.time() - t0 < 5


# ------------------------------------------------------------------ round 5 (the coordinator, 26 Dec 2026): every period, how people write, levels
ROUND5 = [  # (question, expected first words or None for no verdict, a phrase the first line must hold)
    ("Vega's profit never fell, true?", "It did fall", "in the 5 quarters FinLit holds (Sep 2025 to Sep 2026)"),
    ("Vega's operating profit never fell", "It did not fall", "never fell from one quarter to the next"),
    ("Vega's profit always rose", "No:", "did not rise every quarter; it fell once"),
    ("Vega's operating profit rose in every quarter", "Yes, within what FinLit holds", "rose every quarter, from ₹200 Cr to ₹420 Cr"),
    ("Vega's revenue rose every year", "Yes, within what FinLit holds", "in the 4 years FinLit holds (FY23 to FY26)"),
    ("Vega's profit has been falling since FY24", "No:", "in the 3 years FinLit holds (FY24 to FY26)"),
    ("Vega's revenue is falling", "No:", "did not fall every quarter"),
    ("Vega's profit rose 10% every year", None, "a change in every period"),
    ("Vega's profit up 12% on the year", "Yes", "from ₹500 Cr in the Sep 2025 quarter to ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit grew 12% year on year", "Yes", "net profit rose 12.0%"),
    ("Vega's profit doubled from FY23 to FY26", "Yes", "from ₹300 Cr in FY23 to ₹620 Cr in FY26"),
    ("Vega's revenue rose between FY24 and FY26", "Yes", "from ₹14,000 Cr in FY24 to ₹17,000 Cr in FY26"),
    ("Vega's operating profit grew 2x", "Yes", "about 2.10 times"),
    ("Vega's profit grew 5x", "No:", "it did not grow 5 times"),
    ("Vega's operating profit grew 3 times", "No:", "it did not grow 3 times"),
    ("Vega doubled its profit", "No:", "net profit rose 12.0%"),
    ("Did Vega double its debt in FY26?", "No:", "from ₹210 Cr in FY25 to ₹220 Cr in FY26"),
    ("Vega ki kamai double ho gayi", "No:", "net profit rose 12.0%"),
    ("Vega ka karz FY24 mein double hua kya?", "Yes", "from ₹100 Cr in FY23 to ₹205 Cr in FY24"),
    ("Vega ki bikri gir gayi kya?", "Partly", "revenue rose 10.0%"),
    ("Vega's operating margin improved by 18 percentage points", "No:", "rose 4.55 percentage points"),
    ("Vega's NIM improved", None, "\"improved\" depends on which way is better for nim"),
    ("Vega's profit rose 12% but fell short of estimates", None, "didn't check the part \"but fell short of estimates\""),
    ("Vega's profit doubled in 2024, right?", None, "2024 is a calendar year"),
    ("Vega's profit in the September quarter was 900 crore, right?", "No:", "net profit was ₹560 Cr in the Sep 2026 quarter, not the ₹900 Cr said"),
    ("Vega's revenue crossed 5000 crore in FY26", "Yes", "revenue was ₹17,000 Cr in FY26, above ₹5,000 Cr"),
    ("Vega's operating margin above 30%?", "No:", "operating margin was 9.5% in the Sep 2026 quarter, below 30%"),
    ("Is Vega debt free?", "No:", "borrowings were ₹220 Cr in FY26"),
    ("Is Vega losing money?", "No:", "net profit was ₹560 Cr in the Sep 2026 quarter"),
    ("Vega's profit rose by more than 10%", "Yes", "net profit rose 12.0%"),
]


@pytest.mark.parametrize("question,word,phrase", ROUND5)
def test_round_5_every_period_how_people_write_and_levels(question, word, phrase):
    first = X.claim_items("Vega Motors Ltd", COORD, False, question, METRICS, "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
    assert phrase in first, first
    if word is None:
        assert first.startswith("FinLit hasn't checked that claim: ") and not first.startswith(V), first
    else:
        assert first.startswith(word), first


def test_never_and_always_are_never_judged_from_one_pair():
    for q in ("Vega's profit never fell, true?", "Vega's profit always rose", "Vega's revenue rose in every quarter", "Vega's revenue is rising"):
        first = X.claim_items("Vega Motors Ltd", COORD, False, q, [], "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
        assert "FinLit holds (" in first and not first.startswith(("It did not fall: Vega", "Yes: Vega")), (q, first)


def test_a_level_of_a_figure_not_held_leaves_the_usual_answer():
    assert X.claim_items("Vega Motors Ltd", COORD, False, "Vega's P/E is 22, right?", [], "VEGA", COORD_BLOCK, NOT_TODAY) == []


# the coordinator's three small points on #2699 (26 Dec 2026), each with its near misses
@pytest.mark.parametrize("question,word,phrase", [
    ("Vega's borrowings were 220 crore in FY26, right?", "Yes", "borrowings were ₹220 Cr in FY26"),                  # "were", never "borrowings was"
    ("Vega's profit was 600 crore in the September quarter", "No:", "net profit was ₹560 Cr in the Sep 2026 quarter, not the ₹600 Cr said"),
    ("Vega's profit was 580 crore in the September quarter", "Yes", "net profit was ₹560 Cr in the Sep 2026 quarter, near the ₹580 Cr said"),
    ("Vega's profit was nearly 600 crore in the September quarter", "Yes", "net profit was ₹560 Cr"),        # "nearly" said: within 15%
    ("Vega has no debt", "No:", "borrowings were ₹220 Cr in FY26"),
    ("Vega carries no borrowings, right?", "No:", "borrowings were ₹220 Cr in FY26"),
    ("Vega is profitable", "Yes", "net profit was ₹560 Cr in the Sep 2026 quarter"),
    ("Is Vega still profitable?", "Yes", "net profit was ₹560 Cr in the Sep 2026 quarter"),
    ("Vega is making a profit", "Yes", "net profit was ₹560 Cr in the Sep 2026 quarter"),
])
def test_borrowings_were_a_level_is_yes_or_no_and_no_debt_and_profitable_are_checked(question, word, phrase):
    first = X.claim_items("Vega Motors Ltd", COORD, False, question, METRICS, "VEGA", COORD_BLOCK, NOT_TODAY)[0]["text"]
    assert first.startswith(word) and phrase in first, first
    assert "borrowings was" not in first and not first.startswith("Nearly")


def test_a_level_is_never_called_nearly():
    assert X._band(520, 600, None, False, level=True) == "No" and X._band(580, 600, None, False, level=True) == "Yes"
    assert X._band(520, 600, None, False) == "Nearly"                       # a change keeps its bands
    assert X._band(520, 600, "nearly", False, level=True) == "Yes"


def test_how_profitable_asks_a_measure_not_a_claim():
    for q in ("How profitable is Vega?", "Is Vega more profitable than Tarang?", "Which is the most profitable carmaker?"):
        assert X.claim_of(q) is None or X.claim_of(q).get("kind") != "profitable", q
