"""Two or three companies side by side (ask/answercompare.py), on real quarterly figures."""
import copy
import itertools
import json
from pathlib import Path

import pytest
from test_answer_fill import FIVE, NAMES, block
from test_writer_company_block import BANK_REG

from finlit.ask import answercompare as C
from finlit.ask import answerdoc as D

RATIOS = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "ratios.json").read_text())       # as served on 27 Dec 2026
KIND = {"MARUTI": "Automobiles", "TMPV": "Automobiles", "HDFCBANK": "Banks", "BAJFINANCE": "Finance"}


def who(sym, **more):
    name, lender = NAMES[sym]
    return {"symbol": sym, "name": name, "lender": lender, "fin": FIVE[sym], "ratios": RATIOS[sym], "industry": KIND.get(sym, sym),
            "short": name.replace("Passenger Vehicles", "PV"), **more}


def compare(*syms, question="", **kw):
    return C.compare([who(s) for s in syms], question, **kw)


def table(doc):
    """The rows by name; a name that stands in two groups ("Operating margin") gives the year's, which comes first."""
    return {r["cells"]["name"]["text"]: {k: D.said("{" + v["cell"] + "}", doc["cells"]) if "cell" in v else D.said(v.get("text") or v.get("blank"), doc["cells"])
                                         for k, v in r["cells"].items()} for r in reversed(block(doc, "table")["rows"])}


def verdict(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def groups(doc):
    return list(dict.fromkeys(r["group"].split(", ")[0] for r in block(doc, "table")["rows"]))


@pytest.mark.parametrize("syms", [p for n in (2, 3) for p in itertools.combinations(NAMES, n)])
def test_any_two_or_three_companies_give_a_sound_document(syms):
    doc = compare(*syms)
    assert D.validate(doc) == [] and [b["kind"] for b in doc["blocks"]][:3] == ["verdict", "scope", "table"]
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))
    assert len(block(doc, "table")["columns"]) == len(syms) + 2 and doc["private"] is False and len(table(doc)) <= 10
    assert groups(doc) == [g for g in C.GROUPS if g in groups(doc)] and "The latest quarter" in groups(doc)       # each group once, in order
    assert "Size and growth" in groups(doc) or len({bool(NAMES[s][1]) for s in syms}) == 2          # a year's profit bent by one-offs is no size
    kinds, lossmaker = {bool(NAMES[s][1]) for s in syms}, {"IDEA", "TMPV"} & set(syms)
    assert (block(doc, "chart") is None) == (len(kinds) == 2 and bool(lossmaker))      # a loss has no growth line beside a lender; else there is a picture
    said = [p["claim"].split(": ")[0] for p in block(doc, "points")["items"] if p.get("about") != "pair"]
    assert {who(s)["short"] for s in syms} == set(said) and max(map(said.count, said)) <= 2          # every company is heard, none takes over
    for i, s in enumerate(syms):
        assert doc["cells"][f"{'abc'[i]}.np.now"]["value"] == FIVE[s]["quarterly"]["pl"]["rows"]["net_profit"][-1]


def test_two_car_makers_are_compared_over_the_year_and_then_the_quarter():
    doc = compare("MARUTI", "TMPV")
    t = table(doc)
    assert t["Sales"]["means"] == "Tata Motors PV's sales were 1.8 times Maruti Suzuki's."
    assert doc["cells"]["a.rev.y"]["value"] == pytest.approx(sum(FIVE["MARUTI"]["quarterly"]["pl"]["rows"]["revenue"][-4:]))
    assert "Maruti Suzuki keeps more of each rupee" in t["Operating margin"]["means"]
    assert t["P/E"] == {"name": "P/E", "a": "30.9 times", "b": "none, a loss", "means": "The share price against a year's profit; it ranks only businesses of one kind."}
    assert t["Net profit"]["b"] == "loss of \u20b95,531 crore" and t["Profit before one-offs"]["b"] == "\u20b9374 crore"
    assert "without its one-off charge" in t["Net profit"]["means"] and "\u20b982,616 crore from discontinued operations" in t["Net profit, change"]["means"]
    v = verdict(doc)
    assert "Tata Motors PV is larger by sales" in v and "net profit fell 26.4%" in v and "made a loss after a one-off charge" in v and len(v.split()) <= 45
    assert "Tata Motors PV is Tata Motors Passenger Vehicles." in block(doc, "scope")["text"]
    assert block(doc, "followups")["items"][0]["text"] == "Why did Maruti Suzuki's operating margin fall over the year?"


def test_the_best_value_is_named_only_where_a_row_can_be_ranked():
    def best(doc):
        return {r["cells"]["name"]["text"]: r.get("best") for r in block(doc, "table")["rows"]}
    b = best(compare("MARUTI", "TMPV"))
    assert b["Operating margin"] == "a" and b["Debt against equity"] == "a"          # less debt is the stronger figure
    assert b["Sales"] is b["Net profit"] is b["P/E"] is None                        # size and price are not strength
    assert not any(best(compare("RELIANCE", "ITC", "IDEA")).values()) and not any(best(compare("HDFCBANK", "ITC")).values())
    doc = compare("MARUTI", "TMPV")
    block(doc, "table")["rows"][0]["best"] = "a"
    assert any("not ranked" in p for p in D.validate(doc))


def test_what_stands_out_is_each_one_first_and_the_pair_only_in_the_detailed_answer():
    items = block(compare("MARUTI", "TMPV"), "points")["items"]
    said = [f"{p['claim']} {p.get('meaning', '')}".replace("figure. ", "figure: ") for p in items]
    assert [bool(p.get("detail")) for p in items] == [False] * (len(items) - 1) + [True] and said[-1].startswith("Where each has the higher or stronger figure: Tata Motors PV on sales; Maruti Suzuki on operating margin, lower debt and interest cover.")
    assert sum("other income" in s for s in said) == 1 and all(len(D.said(p["claim"], compare("MARUTI", "TMPV")["cells"])) <= D.CLAIM for p in items)


def test_a_company_that_owes_more_than_it_owns_says_so():
    fin = {**FIVE["IDEA"], "yearly": {"bs": {"rows": {"total_equity": [100.0, -70320.0]}}}}
    t = table(C.compare([who("RELIANCE"), who("ITC"), who("IDEA", fin=fin)]))
    assert t["Debt against equity"]["c"] == "no ratio: its equity is below zero"


def test_a_ratio_made_from_a_year_bent_by_one_offs_is_not_shown():
    assert RATIOS["IDEA"]["latest"]["pe"]["value"] == 3.18                              # a one-off gain in Mar 2026 makes a loss-maker look cheap
    t = table(compare("RELIANCE", "ITC", "IDEA"))
    assert t["P/E"]["c"] == t["Return on capital"]["c"] == "Not rated" and all("one-off items bent" in t[k]["means"] for k in ("P/E", "Return on capital"))          # the coordinator's ruling of 27 Dec 2026
    assert "3.2" not in D.to_text(compare("ITC", "IDEA"))


def test_years_of_growth_are_not_ranked_across_a_business_sold_or_separated():
    assert table(compare("RELIANCE", "ITC", "IDEA"))["Sales growth, 5 years"]["b"] == "not like for like"
    assert not any("growth a year" in k for k in table(compare("MARUTI", "TMPV")))


def test_margins_are_ranked_only_between_companies_of_one_industry():
    doc = compare("RELIANCE", "IDEA")
    assert verdict(doc).startswith("These are two different businesses, so their margins can't be compared.")          # the coordinator's ruling of 27 Dec 2026
    assert "times" not in table(doc)["Sales, 12 months"]["means"] and not any(w in verdict(doc) for w in ("keeps", "larger", "costs"))


def test_two_lenders_are_compared_by_what_they_keep_and_their_bad_loans():
    paper = {"kind": "Results filing", "filed": "2026-10-24", "page": 2, "link": "https://example.com/r.pdf"}

    def reg(value):
        r = copy.deepcopy(BANK_REG)
        r["kpis"] = [{"id": "gnpa", "name": "Gross NPA", "unit": "%"}]
        r["company"]["kpis"] = {"gnpa": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": value, "valueText": f"{value}%", "status": "filed", "document": paper}]}
        return r
    doc = C.compare([who("HDFCBANK", registry=reg(1.24)), who("BAJFINANCE", registry=reg(1.31))])
    t = table(doc)
    assert D.validate(doc) == [] and t["Gross NPA"]["a"] == "1.24%" and t["Gross NPA"]["means"] == "HDFC Bank has the lower figure."
    assert t["Return on equity"]["b"] == "17.6%" and "Operating margin" not in t
    assert "Bajaj Finance earns more on its shareholders' money (17.6%, against 13.3%)" in verdict(doc)
    c = block(doc, "chart")
    assert c["form"] == "line" and [s["values"][0] for s in c["series"]] == [100.0, 100.0]          # growth, never two sizes on one axis


def test_a_lender_beside_another_company_shares_only_the_profit():
    doc = compare("HDFCBANK", "ITC")
    t = table(doc)
    assert not any(k.startswith(("Sales", "Operating", "Net interest", "Debt")) for k in t) and "Net profit" in t
    assert "ITC's Mar 2025 holds a large one-off gain or charge." in block(doc, "chart")["note"]


def test_only_one_quarter_is_ever_compared():
    late = copy.deepcopy(FIVE["TMPV"])
    for v in late["quarterly"]["pl"]["rows"].values():
        v[-1] = None                                                        # not filed yet: both go back to June
    doc = C.compare([who("MARUTI"), who("TMPV", fin=late)])
    assert D.validate(doc) == [] and {c["period"][:8] for i, c in doc["cells"].items() if i.endswith("np.now")} == {"Jun 2026"}
    assert C.compare([who("MARUTI"), who("TMPV", fin=None)]) is None and C.compare([who("MARUTI")]) is None
    assert C.compare([who("MARUTI"), who("MARUTI")]) is None and compare("MARUTI", "TMPV", question="FY26 annual results") is None
    assert "Mar 2026" in verdict(compare("MARUTI", "TMPV", question="Compare their March 2026 quarter"))


def test_ratios_of_two_different_periods_are_not_set_side_by_side():
    old = copy.deepcopy(RATIOS["BAJFINANCE"])
    old["latest"]["roe"]["period"] = "FY25"
    t = table(C.compare([who("HDFCBANK"), who("BAJFINANCE", ratios=old)]))
    assert any(k.startswith("P/E") for k in t) and not any("equity" in k for k in t)


def test_without_the_ratios_the_held_quarters_still_answer():
    doc = C.compare([who("MARUTI", ratios=None), who("TMPV", ratios=None)])
    assert D.validate(doc) == [] and "Operating margin" in table(doc) and "Price" in C.GROUPS and not any("Debt" in k for k in table(doc))


def test_the_answer_never_says_which_one_to_own():
    import re
    for pair in itertools.combinations(NAMES, 2):
        assert not re.search(r"\b(?:better|best|buy|sell|hold|prefer|winner|should|attractive|cheap)\b", D.to_text(compare(*pair)), re.I), pair


def test_what_each_does_comes_from_the_report_and_no_debt_is_said_in_words():
    from test_answer_about import who

    from finlit.ask import companywords as W
    sides = [{**who(s), "words": W.company_words(s, ("free", "paid")), "industry": "Automobiles"} for s in ("MARUTI", "TMPV")]
    for w in sides:
        w["ratios"] = RATIOS[w["symbol"]]
    doc = C.compare(sides, "Compare the business, growth, profitability and debt of Maruti and Tata Motors")
    said = D.to_text(doc)
    assert D.validate(doc) == [] and "| What it does | Makes Maruti Suzuki cars and SUVs |" in said and "| Debt against equity | almost none |" in said and "0.0 times" not in said
    assert "commodity" in said and [b["marks"] for b in doc["blocks"] if b["kind"] == "chart"] == [[0, 4]]          # five quarters since Tata Motors PV stands alone


def test_a_one_off_quarter_is_a_gap_in_the_line_and_not_a_spike():
    from test_answer_about import who
    doc = C.compare([who("HDFCBANK"), who("ITC")], "Compare HDFC Bank and ITC")
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    itc = next(s for s in chart["series"] if s["name"] == "ITC")["values"]
    assert itc[1] is None and max(v for v in itc if v is not None) < 120 and "Mar 2025" in chart["note"] and "gap" in chart["note"]


@pytest.mark.parametrize("syms", [("MARUTI", "TMPV"), ("RELIANCE", "ITC", "IDEA"), ("HDFCBANK", "ITC")])
def test_a_short_answer_keeps_at_most_six_rows_that_decide_and_the_rest_are_marked(syms):
    rows = block(compare(*syms), "table")["rows"]
    kept = [r["cells"]["name"]["text"] for r in rows if not r.get("detail")]
    assert 2 <= len(kept) <= 6 and "Net profit" in kept and "Industry" not in kept


def test_one_company_has_one_name_and_the_chart_is_named_for_the_largest_change():
    from finlit.ask import companywords
    sides = [who(s, words=companywords.company_words(s, ("free", "paid"))) for s in ("MARUTI", "TMPV")]
    sides[0]["short"] = "Maruti Suzuki"
    doc = C.compare(sides)
    text = D.to_text(doc).split("Sources")[0]
    assert D.validate(doc) == [] and "Maruti Suzuki India" not in text and text.count("Tata Motors Passenger Vehicles") <= 1          # once, in the scope line
    # drawn from Tata Motors PV's first quarter without the trucks (the coordinator, 27 Dec 2026): since then one fell and the other rose
    assert block(doc, "chart")["title"] == "Operating margin since Sep 2025: Maruti Suzuki's fell and Tata Motors PV's rose"
    assert block(C.compare([sides[0], who("RELIANCE")]), "chart")["title"] == "Maruti Suzuki's operating margin fell the most from Dec 2024 to Sep 2026"


@pytest.mark.parametrize("level, said", [("most", "mostly one-off items"), ("unproven", "may rest on one-off items"), ("some", None), ("unknown", None)])
def test_a_p_e_that_rests_on_one_off_items_is_not_compared(level, said):
    a = who("MARUTI")
    a["ratios"] = {**a["ratios"], "oneOff": {"pe": {"kind": "gain", "level": level}}}
    doc = C.compare([a, who("ITC")])
    cell = next(r["cells"]["a"] for r in block(doc, "table")["rows"] if r["cells"]["name"]["text"].startswith("P/E"))
    assert D.validate(doc) == [] and cell.get("blank") == said


def test_a_change_with_a_one_time_gain_in_it_says_what_it_is_without_it():
    from test_answer_about import who as whole

    from finlit.ask import companywords as W
    told = W.company_words("TITAN", ("free", "paid"))
    doc = C.compare([whole("TITAN", words=told), whole("DIXON")], "")
    row = table(doc)["Net profit, change"]
    assert D.validate(doc) == [] and row["means"] == "Titan Company's change is 54% without a one-time gain."
    assert table(C.compare([whole("TITAN"), whole("DIXON")], ""))["Net profit, change"]["means"] == "Against the same quarter a year earlier."


def test_a_heading_stands_over_two_rows_or_more_and_a_single_row_carries_its_time():
    doc = compare("MARUTI", "TMPV")
    rows = block(doc, "table")["rows"]
    assert D.validate(doc) == [] and [r["when"] for r in rows if r["cells"]["name"]["text"] == "Sales"] == ["last 12 months"]
    for r in rows:
        assert bool(r.get("solo")) == (sum(o["group"] == r["group"] for o in rows) == 1)
