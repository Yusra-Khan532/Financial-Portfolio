"""Two or three companies side by side (ask/answercompare.py), on real quarterly figures."""
import copy
import itertools

import pytest
from test_answer_fill import FIVE, NAMES, block

from finlit.ask import answercompare as C
from finlit.ask import answerdoc as D

KIND = {"MARUTI": "Automobiles", "TMPV": "Automobiles", "HDFCBANK": "Banks", "BAJFINANCE": "Finance"}


def who(sym, **more):
    name, lender = NAMES[sym]
    return {"symbol": sym, "name": name, "lender": lender, "fin": FIVE[sym], "industry": KIND.get(sym, sym), **more}


def compare(*syms, question="", **kw):
    return C.compare([who(s) for s in syms], question, **kw)


def table(doc):
    return {r["cells"]["name"]["text"]: {k: D.said("{" + v["cell"] + "}", doc["cells"]) if "cell" in v else D.said(v.get("text") or v.get("blank"), doc["cells"])
                                         for k, v in r["cells"].items()} for r in block(doc, "table")["rows"]}


def verdict(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("syms", [p for n in (2, 3) for p in itertools.combinations(NAMES, n)])
def test_any_two_or_three_companies_give_a_sound_document(syms):
    doc = compare(*syms)
    assert D.validate(doc) == [] and [b["kind"] for b in doc["blocks"]][:3] == ["verdict", "scope", "table"]
    assert len(block(doc, "table")["columns"]) == len(syms) + 2 and doc["private"] is False
    said = [p["claim"].split(": ")[0] for p in block(doc, "points")["items"]]
    assert set(said) == {NAMES[s][0] for s in syms} and max(map(said.count, said)) <= 2          # every company is heard, none takes over
    for i, s in enumerate(syms):
        assert doc["cells"][f"{'abc'[i]}.np.now"]["value"] == FIVE[s]["quarterly"]["pl"]["rows"]["net_profit"][-1]


def test_a_loss_and_its_one_off_are_said_plainly():
    doc = compare("MARUTI", "TMPV")
    t = table(doc)
    assert t["Net profit"]["b"] == "loss of \u20b95,531 crore" and t["Profit before tax, without one-offs"]["b"] == "\u20b9374 crore"
    assert t["One-off (exceptional) items"]["a"] == "none" and "without its one-off charge" in t["Net profit"]["means"]
    assert t["Net profit, change on the year"]["b"] == "loss, from a profit" and "\u20b982,616 crore from discontinued operations" in t["Net profit, change on the year"]["means"]
    assert t["Sales"]["means"] == "Tata Motors Passenger Vehicles' sales were 1.8 times Maruti Suzuki's."
    assert "net profit fell 26.4%" in verdict(doc) and "made a loss of \u20b95,531 crore, which held a one-off charge of \u20b96,738 crore" in verdict(doc) and len(verdict(doc).split()) <= 45


def test_a_margin_is_ranked_only_between_companies_of_one_industry():
    assert "kept more of each rupee" in table(compare("MARUTI", "TMPV"))["Operating margin"]["means"]
    doc = compare("RELIANCE", "IDEA")
    assert "only between businesses of the same kind" in table(doc)["Operating margin"]["means"] and "kept" not in verdict(doc)


def test_a_lender_beside_another_company_shares_only_the_profit():
    t = table(compare("HDFCBANK", "ITC"))
    assert not {"Sales", "Operating margin", "Net interest income", "Debt to equity"} & set(t) and "Net profit" in t


def test_only_one_quarter_is_ever_compared():
    late = copy.deepcopy(FIVE["TMPV"])
    for v in late["quarterly"]["pl"]["rows"].values():
        v[-1] = None                                                        # not filed yet: both go back to June
    doc = C.compare([who("MARUTI"), who("TMPV", fin=late)])
    assert D.validate(doc) == [] and {c["period"][:8] for i, c in doc["cells"].items() if i.endswith("np.now")} == {"Jun 2026"}
    assert C.compare([who("MARUTI"), who("TMPV", fin=None)]) is None and C.compare([who("MARUTI")]) is None
    assert C.compare([who("MARUTI"), who("MARUTI")]) is None and compare("MARUTI", "TMPV", question="FY26 annual results") is None
    assert "Mar 2026" in verdict(compare("MARUTI", "TMPV", question="Compare their March 2026 quarter"))


def test_ratios_carry_their_period_and_a_loss_has_no_price_to_earnings():
    def r(pe, de):
        return {"latest": {"pe": {"value": pe, "period": "TTM"}, "roce": {"value": 12.3, "period": "FY26"}, "debt_to_equity": {"value": de, "period": "FY26"}}}
    doc = C.compare([who("MARUTI", ratios=r(31.2, 0.0)), who("TMPV", ratios=r(-4.0, 0.6))])
    t = table(doc)
    assert D.validate(doc) == [] and len(t) <= 10 and t["Debt to equity (FY26)"]["b"] == "0.6 times"
    assert not any(k.startswith("P/E") for k in t)                          # one of two: nothing to set it beside
    old = r(31.2, 0.1)
    old["latest"]["roce"]["period"] = "FY25"
    t = table(C.compare([who("MARUTI", ratios=old), who("TMPV", ratios=r(9.0, 0.6))]))
    assert "P/E (TTM)" in t and "ROCE" not in t                             # two different years are not set side by side


def test_the_answer_never_says_which_one_to_own():
    import re
    for pair in itertools.combinations(NAMES, 2):
        assert not re.search(r"\b(?:better|best|buy|sell|hold|prefer|winner|should|attractive|cheap)\b", D.to_text(compare(*pair)), re.I), pair
