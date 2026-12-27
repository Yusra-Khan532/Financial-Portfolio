"""A sum worked out as a document (27 Dec 2026). Where the question gives its figures the result is the text answer's own (ask/calc.py); the sums on
made-up figures are checked another way, and against the rates of the site's own calculators where one exists."""
import json
import re
from pathlib import Path

import pytest

from finlit.ask import answercalc as C, answerdoc as D, answersend, calc

BANK = {q["id"]: q["question"] for q in json.loads((Path(C.__file__).parent / "qbank.json").read_text())["questions"]}
GIVEN = ("MFD-21", "PEQ-14", "EDU-14", "EDU-15", "EDU-16", "EDU-17", "EDU-18", "EDU-19", "BND-22", "BND-23", "PFT-02")
EXAMPLES = ("COM-22", "EST-20", "TRD-16", "TRD-19", "TRD-21", "MFD-16", "CUR-14", "VCS-09", "PFT-03", "PFT-04", "PFT-10", "PFT-12", "PFT-14", "PRT-10", "PRT-11", "PRT-13")
LIB = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib"


def result(q):
    kind, s, _ = C.worked(q)
    return next(v for c, _, v, _ in s.steps if c == s.result_id)


@pytest.mark.parametrize("q", GIVEN + EXAMPLES)
def test_each_one_is_a_whole_document(q):
    doc = C.document(BANK[q])
    assert doc and D.validate(doc) == []
    kinds = [b["kind"] for b in doc["blocks"]]
    assert kinds[:3] == ["verdict", "scope", "table"] and kinds.count("table") == (2 if q == "BND-22" else 3) and {"definition", "points", "sources", "followups"} <= set(kinds)
    assert D.words_in(doc["blocks"][0]["text"], doc["cells"]) <= 45
    lead = D.said(doc["blocks"][0]["text"], doc["cells"])
    # line one holds the result, and says when the figures are made up
    kind, s, made_up = C.worked(BANK[q])
    assert f"{{{s.result_id}}}" in doc["blocks"][0]["text"] and made_up is (q in EXAMPLES)
    assert ("made-up" in lead) is made_up and doc["private"] is (not made_up)
    text = D.to_text(doc)
    assert not re.search(r"\b(?:you should|we recommend|will earn|expected return)\b", text, re.I)


@pytest.mark.parametrize("q", [q for q in GIVEN if q != "PFT-02"])
def test_the_result_is_the_text_answer_s_own(q):
    assert result(BANK[q]) == pytest.approx(calc.calc_card(BANK[q])["calc"]["result"], rel=1e-9)


@pytest.mark.parametrize("q", ["What will \u20b91 lakh be worth in 10 years at 8%?", "If yields rise 2%, how much does a bond with a duration of 5 years lose?", "What is the EMI on a \u20b910 lakh loan at 9.25% for 3 years?"])
def test_other_questions_of_the_same_kinds(q):
    assert abs(result(q)) == pytest.approx(abs(calc.calc_card(q)["calc"]["result"]), rel=1e-9) and D.validate(C.document(q)) == []


def test_a_return_nobody_knows_is_called_assumed():
    for q in ("MFD-21", "PFT-02", "PFT-03", "PFT-04", "PFT-12", "MFD-16"):
        doc = C.document(BANK[q])
        assert "assumed" in D.to_text(doc)
    assert "if it earns an assumed 12% every year" in D.said(C.document(BANK["MFD-21"])["blocks"][0]["text"], C.document(BANK["MFD-21"])["cells"])


def test_the_monthly_saving_reaches_the_goal():
    m = result(BANK["PFT-02"])
    left = 0.0
    for _ in range(240):
        left = (left + m) * (1 + 10 / 1200)
    assert left == pytest.approx(2e7, rel=1e-9)
    assert "\u20b926,120 a month" in D.to_text(C.document(BANK["PFT-02"]))


def test_a_rate_in_the_goal_question_is_used():
    q = "How much do I need to save each month to have \u20b91 crore in 15 years at 12%?"
    assert result(q) == pytest.approx(1e7 / C.sip(1, 15, 12)) and "12%" in D.to_text(C.document(q))


def test_the_calculator_opens_with_the_same_figures():
    src = next(b for b in C.document(BANK["MFD-21"])["blocks"] if b["kind"] == "sources")["items"][0]
    assert src["link"] == "/sip-calculator?p=10000&y=15&r=12&t=start"
    page = (LIB / "sip.ts").read_text()
    assert all(f'num("{k}"' in page for k in ("p", "y", "r")) and 'sp.get("t") === "start"' in page         # the names the page reads


def test_the_charges_are_the_academy_calculator_s():
    ts = (LIB / "fnoCosts.ts").read_text()
    assert float(re.search(r"stt: \{ futures: ([\d.]+)", ts).group(1)) == C.FUTURES["stt"]
    assert re.search(r"exchange: \{ futures: 183 / 1e7", ts) and C.FUTURES["exchange"] == 183 / 1e7
    assert re.search(r"sebi: \{ rate: 10 / 1e7", ts) and C.FUTURES["sebi"] == 10 / 1e7
    assert float(re.search(r"stamp: \{ futures: ([\d.]+)", ts).group(1)) == C.FUTURES["stamp"] and float(re.search(r"gst: \{ rate: ([\d.]+)", ts).group(1)) == C.FUTURES["gst"]
    # 5,00,000 bought and 5,02,500 sold: 40 + 251.25 + 18.35 + 1.00 + 10.00, and 18% on 59.35
    assert result(BANK["TRD-19"]) == pytest.approx(331.28)


def test_xirr_brings_every_amount_to_nought():
    r = result(BANK["PRT-10"]) / 100
    assert -100000 * (1 + r) ** 2 - 100000 * (1 + r) + 230000 == pytest.approx(0, abs=0.01)


def test_the_growth_in_the_price_gives_the_price_back():
    g = result(BANK["COM-22"])
    cash, total = 30.0, 0.0
    for t in range(1, 11):
        cash *= 1 + g / 100
        total += cash / 1.12 ** t
    assert total + cash * 1.05 / 0.07 / 1.12 ** 10 == pytest.approx(1000, abs=0.01)


def test_the_money_for_retiring_lasts_to_the_last_year():
    left, spend = result(BANK["PFT-03"]), 50000 * 12 * 1.06 ** 20
    for _ in range(35):
        left = (left - spend) * 1.08
        spend *= 1.06
    assert left == pytest.approx(0, abs=1)


def test_the_true_rate_of_an_instalment_plan_clears_the_loan():
    i, owed = result(BANK["PFT-14"]) / 1200, 30000 - 1500 - 236
    for _ in range(6):
        owed = owed * (1 + i) - 5000
    assert owed == pytest.approx(0, abs=0.01)


def test_prepaying_or_investing_shows_both_sides():
    said = D.to_text(C.document(BANK["PFT-12"]))
    assert "Prepaying gives a known saving" in said and "Investing gives a return nobody knows." in said and "should" not in said
    assert D.MINUS + "\u20b954,180" in said                                                 # and the case in which investing ends behind


def test_the_share_to_risk_is_never_given_for_the_member():
    said = D.to_text(C.document(BANK["TRD-21"]))
    assert "chosen by the trader" in said and "FinLit doesn't give a figure for you" in said


def test_a_question_with_the_member_s_own_figures_gets_no_made_up_example():
    assert C.document("How much do I need to retire at 50 if my expenses are \u20b980,000 a month and inflation is 6%?") is None
    assert C.document("How much term cover do I need with a \u20b950 lakh loan?") is None


@pytest.mark.parametrize("q", ["What is a SIP?", "What is an expense ratio?", "What is XIRR?", "What is the Sharpe ratio?", "What is a no-cost index fund?", "Compare TCS and Infosys", "What is Infosys' P/E?", "Which SIP is best for 10 years?"])
def test_other_questions_are_left_alone(q):
    assert C.document(q) is None


async def test_the_answer_door_sends_it(monkeypatch):
    async def none(*a, **k):
        return []

    class Gw:
        async def json(self, *a, **k):
            raise AssertionError("a sum needs no read")
    monkeypatch.setattr(answersend.companies, "named_in", none)
    assert (await answersend.build(Gw(), BANK["EDU-15"]))["subject"]["id"] == "calculation"
    assert (await answersend.build(Gw(), BANK["EST-20"]))["type"] == "howto"
    assert await answersend._worked(Gw(), BANK["COM-22"], "TCS") is None                 # its own price is asked about, not an example's


def test_figures_are_written_as_given():
    assert [D.show(*x) for x in ((12, "pctn"), (8.5, "pctn"), (8.043, "num"), (1, "ppn"), (0.25, "ppn"), (26120.4, "inr0"), (100, "pctn"))] == \
        ["12%", "8.5%", "8.04", "1 percentage point", "0.25 percentage points", "\u20b926,120", "100%"]


def picture(q):
    return next(b for b in C.document(q)["blocks"] if b["kind"] == "chart")


def test_prepaying_or_investing_leads_with_the_rate_at_which_both_are_equal():
    doc = C.document(BANK["PFT-12"])
    lead = D.said(doc["blocks"][0]["text"], doc["cells"])
    assert "come out equal if the investment earns about 8.8% a year after tax" in lead and "ahead" not in lead          # leans to neither
    assert (1 + 8.5 / 1200) ** 12 == pytest.approx(1.0884, abs=1e-4)
    text = D.to_text(doc)
    assert "\u20b926,109" in text and 259374 - 233265 == 26109          # the difference of the two amounts as shown
    bars = picture(BANK["PFT-12"])["series"][0]["values"]
    assert min(bars) < 0 < max(bars)                                        # both ways it can end


# two lines, where twenty stacked bars ran down a phone: the coordinator's ruling of 27 Dec 2026
def test_each_year_s_payments_split_into_interest_and_loan_and_clear_the_loan():
    c = picture("What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?")
    interest, loan = (s["values"] for s in c["series"])
    assert c["form"] == "line" and not c.get("stacked") and len(c["x"]) == 20 and sum(loan) == pytest.approx(5e6, abs=20) and interest[0] > loan[0] and interest[-1] < loan[-1]
    assert all(a + b == pytest.approx(interest[0] + loan[0], abs=2) for a, b in zip(interest, loan))
    assert "worked out before the EMI is rounded" in D.to_text(C.document("What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?"))


def test_the_last_point_of_a_picture_is_the_result():
    for q, last in ((BANK["MFD-21"], result(BANK["MFD-21"])), (BANK["PFT-02"], 2e7)):
        c = picture(q)
        paid, worth = (s["values"] for s in c["series"])
        assert worth[-1] * (1e7 if c["unit"] == "inr_cr" else 1) == pytest.approx(last, rel=0.005) and paid[-1] < worth[-1]
    assert picture(BANK["PFT-03"])["series"][0]["values"][-1] == pytest.approx(0, abs=0.01)          # the money lasts to the last year and no longer


def test_the_spread_s_picture_holds_its_two_limits():
    v = picture(BANK["TRD-16"])["series"][0]["values"]
    assert min(v) == -180 and max(v) == 320 and v == sorted(v)


def test_what_is_paid_and_what_is_received_are_drawn():
    bond = picture(BANK["BND-23"])["series"][0]["values"]
    assert bond == [-98.0, 7.0, 7.0, 7.0, 7.0, 107.0] and sum(bond[1:]) == 135
    cover = picture(BANK["PFT-10"])["series"][0]["values"]
    assert sum(cover[:-1]) == pytest.approx(cover[-1], abs=0.02) and cover[-2] < 0
    got, paid, cost = picture(BANK["PFT-14"])["series"][0]["values"]
    assert paid - got == cost > 0
    low, now, high = picture(BANK["EST-20"])["series"][0]["values"]
    assert now - low == high - now == 66
