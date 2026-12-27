"""The results document filled from real quarterly figures (seven companies' public quarterly tables as served on 26 Dec 2026), the plan for a
question, and the seam for words."""
import copy
import json
from pathlib import Path

import pytest
from test_writer_company_block import BANK_REG
from test_writer_company_block import FIN as BANK_FIN

from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import answerplan as P
from finlit.ask import answerwords as W

FIVE = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "quarterly.json").read_text())
NAMES = {"HDFCBANK": ("HDFC Bank", "bank"), "IDEA": ("Vodafone Idea", False), "ITC": ("ITC", False), "RELIANCE": ("Reliance Industries", False),
         "BAJFINANCE": ("Bajaj Finance", "nbfc"), "MARUTI": ("Maruti Suzuki", False), "TMPV": ("Tata Motors Passenger Vehicles", False)}


def results(sym, fin=None, **kw):
    name, lender = NAMES[sym]
    return F.results(sym, name, fin or FIVE[sym], lender=lender, **kw)


def block(doc, kind):
    return next((b for b in doc["blocks"] if b["kind"] == kind), None)


def cut(sym, keep):
    """The company's table with only the quarters `keep` picks (by index)."""
    fin = copy.deepcopy(FIVE[sym])
    q = fin["quarterly"]["pl"]
    for k in ("periods", "periodEnds"):
        q[k] = [q[k][i] for i in keep]
    q["rows"] = {k: [v[i] for i in keep] for k, v in q["rows"].items()}
    return fin


@pytest.mark.parametrize("sym", NAMES)
def test_every_real_company_fills_a_sound_document_in_the_type_s_order(sym):
    doc = results(sym)
    assert D.validate(doc) == []
    kinds = [b["kind"] for b in doc["blocks"]]
    assert kinds == ["verdict", "scope", "keyfigures", "table", "twosides", "chart", "howtoread", "watch", "sources", "followups"]
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))


@pytest.mark.parametrize("sym", NAMES)
def test_every_figure_shown_is_the_stored_one(sym):
    doc, q = results(sym), FIVE[sym]["quarterly"]["pl"]
    at, seen = {"now": -1, "prev": -2, "then": -5}, 0
    for cid, c in doc["cells"].items():
        key, _, when = cid.partition(".")
        if key in dict(F.FIELDS) and when in at:
            stored = q["rows"][dict(F.FIELDS)[key]][at[when]]
            assert c["value"] == (stored or 0) and c["period"] == q["periods"][at[when]], cid
            seen += 1
    assert seen >= 10 and {"np.now", "np.then"} <= set(doc["cells"]) and {"np.prev", "npc.prev"} & set(doc["cells"])


def test_a_loss_is_said_as_a_loss_and_never_given_a_percent():
    doc = results("IDEA")
    text = D.to_text(doc)
    assert block(doc, "verdict")["text"].startswith("Vodafone Idea made a {np.now}") and "loss of \u20b95,975 crore" in text
    assert doc["cells"]["np.chg"]["display"] == "loss wider by \u20b9451 crore"
    assert "\u2212\u20b95,975" not in text


def test_one_offs_are_named_in_the_table_and_on_the_chart():
    names = lambda s: [r["cells"]["name"]["text"] for r in block(results(s), "table")["rows"]]      # noqa: E731
    assert "Exceptional items, before tax" in names("IDEA") and "Exceptional items, before tax" not in names("HDFCBANK")
    assert "Mar 2026" in block(results("IDEA"), "chart")["note"]
    itc = results("ITC", cut("ITC", range(0, 6)))                          # the Mar 2025 quarter: the hotels business left
    rows = {r["cells"]["name"]["text"]: r["cells"] for r in block(itc, "table")["rows"]}
    assert D.validate(itc) == [] and "Discontinued operations, after tax" in rows
    assert itc["cells"]["npc.now"]["value"] == 5074.76 and "gain from a business being sold" in rows["Discontinued operations, after tax"]["means"]["text"]
    assert not any("{np.now}" in p for s in ("left", "right") for p in block(itc, "twosides")[s]["points"])      # the gain is never "went well"


def test_no_year_earlier_quarter_is_said_so():
    doc = results("RELIANCE", cut("RELIANCE", [-3, -2, -1]))
    assert D.validate(doc) == [] and "does not hold the same quarter a year earlier" in block(doc, "scope")["text"]
    assert "the quarter before" in block(doc, "verdict")["text"] and "a year earlier" not in block(doc, "verdict")["text"]
    alone = results("RELIANCE", cut("RELIANCE", [-1]))
    assert D.validate(alone) == [] and "no earlier quarter" in block(alone, "verdict")["text"]
    assert [c["key"] for c in block(alone, "table")["columns"]] == ["name", "now", "means"] and block(alone, "chart") is None
    assert F.results("X", "X Ltd", {"quarterly": {"pl": {"periods": [], "rows": {}}}}) is None and F.results("X", "X Ltd", None) is None


def test_a_blank_newest_quarter_is_passed_over():
    fin = copy.deepcopy(FIVE["RELIANCE"])
    for v in fin["quarterly"]["pl"]["rows"].values():
        v[-1] = None
    doc = results("RELIANCE", fin)
    assert D.validate(doc) == [] and doc["cells"]["np.now"]["period"] == "Jun 2026" and doc["cells"]["np.then"]["period"] == "Jun 2025"


def test_a_bank_s_ratios_carry_their_filing_and_only_this_quarter_s():
    doc = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, BANK_REG, lender="bank")
    assert D.validate(doc) == []
    nim = doc["cells"]["nim.now"]
    assert nim["display"] == "3.10%" and doc["cells"]["nim.chg"]["display"] == "\u22120.32 percentage points"
    src = next(s for s in block(doc, "sources")["items"] if s["id"] == nim["source"])
    assert (src["name"], src["date"], src["page"]) == ("Investor presentation", "2026-10-22", 8)
    old = copy.deepcopy(BANK_REG)
    old["company"]["kpis"]["nim"] = old["company"]["kpis"]["nim"][1:]        # nothing filed for the results quarter
    assert "nim.now" not in F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, old, lender="bank")["cells"]


def test_a_rise_in_bad_loans_is_a_weaker_line():
    reg = copy.deepcopy(BANK_REG)
    doc = {"kind": "Results filing", "filed": "2026-10-24", "page": 2}
    reg["company"]["kpis"]["gnpa"] = [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v}%", "status": "filed", "document": doc}
                                      for q, e, v in (("Q2 FY27", "2026-09-30", 2.4), ("Q2 FY26", "2025-09-30", 2.1))]
    d = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, reg, lender="bank")
    assert D.validate(d) == []
    assert any("{gnpa.by}" in p for p in block(d, "twosides")["right"]["points"]) and not any("{gnpa.by}" in p for p in block(d, "twosides")["left"]["points"])


# ------------------------------------------------------------------------------------------------ the plan
@pytest.mark.parametrize("q,kinds,typ", [
    ("How were HDFC Bank's latest quarterly results?", ["company"], "results"), ("Tell me about ITC", ["company"], "overview"),
    ("What went well and what did not in Reliance's September quarter?", ["company"], "results"), ("Compare TCS and Infosys", ["company"], "comparison"),
    ("Is ITC expensive against its own history?", ["company"], "valuation"), ("What is a P/E ratio?", ["concept"], "concept"),
    ("Explain the cement sector", ["sectors"], "sector"), ("Why did Vodafone Idea fall today?", ["company"], "move"),
    ("How has ITC changed over the last five years?", ["company"], "change"), ("Should I buy ITC?", ["company"], "advice"),
    ("What is the share price of ITC?", ["company"], "figure"), ("How do I add a stock to my watchlist?", [], "howto"),
    ("What did ITC's management say about cigarettes?", ["company"], "management")])
def test_each_question_gets_its_type(q, kinds, typ):
    got = P.plan(q, kinds)
    assert got["type"] == typ and got["blocks"][0] == "verdict" and set(got["blocks"]) <= set(D.BLOCKS)


def test_the_plan_s_edges():
    assert P.plan("hello") is None and P.plan("How are my holdings doing?", ["company"]) is None
    assert set(P.BLOCKS) == set(D.TYPES) and P.plan("What is the share price of ITC?", ["company"])["blocks"] == ("verdict", "sources")
    assert P.plan("What went well and what did not in ITC's results?", ["company"])["sides"] == ("What went well", "What did not")
    assert P.plan("What are ITC's strengths and risks?", ["company"])["sides"] == ("Strengths", "Risks")


# ------------------------------------------------------------------------------------------------ the words
def test_every_place_for_words_has_its_cells_its_limit_and_a_line_that_stands():
    doc = results("ITC")
    asks = W.requests(doc)
    assert asks[0]["slot"] == "blocks.0.text" and all(a["now"] and a["limit"] and a["ask"] for a in asks)
    assert all(D.words_in(a["now"], doc["cells"]) <= a["limit"] for a in asks), [a for a in asks if D.words_in(a["now"], doc["cells"]) > a["limit"]]
    means = next(a for a in asks if a["block"] == "table")
    assert {c["id"].split(".")[0] for c in means["cells"]} == {"rev"}
    same, refused = W.fill(doc, [{"slot": a["slot"], "text": a["now"]} for a in asks])
    assert same == doc and refused == []


def test_a_sound_line_goes_in_and_a_bad_one_leaves_the_code_s_line():
    doc = results("ITC")
    before = copy.deepcopy(doc)
    row = next(a["slot"] for a in W.requests(doc) if a["block"] == "table")
    out, refused = W.fill(doc, [{"slot": "blocks.0.text", "text": "ITC sold more, yet earned less: net profit was {np.now}."},
                                {"slot": row, "text": "Sales rose 43.9% on a year earlier."}, {"slot": "blocks.99.text", "text": "x"},
                                {"slot": row, "text": "Profit was {np.now}."}, {"slot": row, "text": ""}, "junk"])
    assert out["blocks"][0]["text"].startswith("ITC sold more") and doc == before and D.validate(out) == []
    assert out["blocks"][3] == doc["blocks"][3] and len(refused) == 5
    assert "typed" in refused[0]["why"] and "no such place" in refused[1]["why"] and "not this place's" in refused[2]["why"]


def test_the_example_files_the_page_is_drawn_against_are_current():
    import sys
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import answer_doc_examples as X
    for name, body in X.files().items():
        assert json.loads((X.OUT / f"{name}.json").read_text(encoding="utf-8")) == json.loads(json.dumps(body)), f"{name}: run scripts/answer_doc_examples.py"


@pytest.mark.parametrize("q,now", [
    ("ITC's latest results", "Sep 2026"), ("ITC Q1 FY27 results", "Jun 2026"), ("ITC results for the March 2026 quarter", "Mar 2026"),
    ("How was ITC's June quarter?", "Jun 2026"), ("ITC Q3 results", "Dec 2025"), ("ITC Q4 FY 2025 results", "Mar 2025")])
def test_the_quarter_the_question_names_is_the_one_answered(q, now):
    doc = results("ITC", question=q)
    assert D.validate(doc) == [] and doc["cells"]["np.now"]["period"] == now and now in block(doc, "verdict")["text"]


@pytest.mark.parametrize("q", ["ITC Q1 FY20 results", "ITC FY26 annual results", "ITC results for September 2019", "ITC H1 results"])
def test_a_period_not_held_gets_no_other_quarter_s_document(q):
    assert results("ITC", question=q) is None


def test_a_quarter_missing_from_the_middle_is_a_gap_on_the_chart():
    keep = [i for i in range(12) if i != 9]                                # Mar 2026 is not held
    ch = block(results("RELIANCE", cut("RELIANCE", keep)), "chart")
    assert ch["x"] == ["Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
    assert ch["series"][0]["values"][5] is None and "seven quarters" in ch["title"]


# ------------------------------------------------------------------------------------------------ findings, not rows said again
def points(doc, side):
    return [D.said(p, doc["cells"]) for p in block(doc, "twosides")[side]["points"]]


def verdict(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def test_a_bank_s_result_names_its_core_income_first_and_what_went_against_it():
    doc = results("HDFCBANK")
    assert [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]][:2] == ["Net interest income", "Interest earned"]
    assert doc["cells"]["nii.now"]["display"] == "\u20b944,464 crore" and doc["cells"]["nii.chg"]["display"] == "+10.5%"
    assert doc["cells"]["nii.now"]["derived"]["inputs"] == ["rev.now", "fin.now"]
    weak = " ".join(points(doc, "right"))
    assert "Total expenses rose 9.6%, while total income rose 9.1%" in weak and "25.6% of profit before tax, against 24.3% a year earlier" in weak
    assert "5.6% higher than a year earlier and 7.6% higher than in the Jun 2026 quarter" in " ".join(points(doc, "left"))
    assert verdict(doc).endswith("The core lending income grew, but costs grew faster than income.")


def test_a_finance_company_s_revenue_is_not_called_interest_earned():
    names = [r["cells"]["name"]["text"] for r in block(results("BAJFINANCE"), "table")["rows"]]
    assert "Revenue" in names and "Interest earned" not in names and "Net interest income" not in names
    assert "Interest paid rose 22.7%, while revenue rose 21.6%" in points(results("BAJFINANCE"), "right")[0]


@pytest.mark.parametrize("sym", NAMES)
def test_the_verdict_never_says_two_opposite_things_and_no_comparison_is_told_twice(sym):
    doc = results(sym)
    said = verdict(doc)
    assert "every main line" not in said and "+" not in said and len(said.split()) <= 45
    assert not ("more of each rupee" in said.lower() and "less of each rupee" in said.lower())
    assert not ("income grew faster than costs" in said.lower() and "costs grew faster than income" in said.lower())
    heads = [p.split(". ")[0] for s in ("left", "right") for p in points(doc, s)]
    assert len(heads) == len(set(heads))


def test_sales_and_profit_far_apart_is_one_point_and_no_guess_at_the_reason():
    for sym in ("ITC", "MARUTI"):
        doc = results(sym)
        assert points(doc, "right")[0].startswith("Sales moved far ahead of profit") and "don't show why" in points(doc, "right")[0]
        assert sum("evenue rose" in p for p in points(doc, "right")) == 1
        assert "results filing" in block(doc, "watch")["items"][0]["measure"]


def test_a_fall_in_other_income_is_never_told_as_good():
    assert any("Other income fell 56.3%" in p for p in points(results("MARUTI"), "right"))
    assert not any("other income" in p for p in points(results("MARUTI"), "left"))


def test_a_one_off_is_taken_out_before_tax_and_the_result_said_both_ways():
    doc = results("TMPV")
    c = doc["cells"]["pbx.now"]
    assert c["value"] == round(doc["cells"]["pbt.now"]["value"] - doc["cells"]["exc.now"]["value"], 2) and c["display"] == "\u20b9374 crore"
    assert any("loss of \u20b96,364 crore; without them it is a profit of \u20b9374 crore" in p for p in points(doc, "left"))
    assert "\u20b982,616 crore from discontinued operations" in verdict(doc)                    # the year-earlier profit was not like for like
    both = next(p for p in points(doc, "right") if "Jun 2026 quarter" in p)
    assert "Without discontinued operations" in both and "loss of \u20b96,446 crore a year earlier" in both


def test_a_tax_credit_is_not_called_a_loss():
    rows = {r["cells"]["name"]["text"]: r["cells"] for r in block(results("TMPV"), "table")["rows"]}
    assert rows["Tax"]["chg"] == {"blank": "not comparable"} and rows["Operating margin"]["then"] == {"blank": "none, a loss"}
    assert "tax credit" in rows["Tax"]["means"]["text"]


def test_one_quarter_that_would_flatten_the_chart_gives_way_to_operating_profit():
    for sym, when in (("IDEA", "Mar 2026"), ("TMPV", "Sep 2025")):
        ch = block(results(sym), "chart")
        assert ch["series"][0]["name"] == "Operating profit" and when in ch["note"] and "more than five times" in ch["note"]
    assert block(results("HDFCBANK"), "chart")["series"][0]["name"] == "Net profit"


def test_a_phone_keeps_the_figure_its_change_and_its_meaning():
    cols = {c["key"]: c["priority"] for c in block(results("ITC"), "table")["columns"]}
    assert cols == {"name": 1, "now": 1, "chg": 2, "means": 3, "then": 4}


def test_what_to_watch_comes_from_the_findings_with_the_next_results_date():
    items = block(results("HDFCBANK", next_results="2027-01-16"), "watch")["items"]
    assert 2 <= len(items) <= 3 and items[0]["date"] == "2027-01-16" and "expenses" in items[0]["measure"]
    assert not any("date" in i for i in block(results("HDFCBANK"), "watch")["items"])


def test_an_owner_s_name_ending_in_s_is_written_right():
    assert "Industries' net profit" in verdict(results("RELIANCE"))


def test_an_empty_side_names_only_the_lines_that_were_held():
    bank = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, BANK_REG, lender="bank")
    assert block(bank, "twosides")["left"]["emptyWhy"].startswith("FinLit set income and profit against")
    assert "sales, costs, tax and profit" in block(results("RELIANCE"), "twosides")["right"]["emptyWhy"]


@pytest.mark.parametrize("said", [True, None, "no", 0, "missing"])
def test_a_document_with_a_member_s_own_data_never_reaches_a_writer(said):
    doc = results("ITC")
    assert doc["private"] is False and W.requests(doc)
    slot = W.requests(doc)[0]["slot"]
    if said == "missing":                                                  # not said is private too
        del doc["private"]
    else:
        doc["private"] = said
    out, refused = W.fill(doc, [{"slot": slot, "text": "ITC sold more, yet earned less."}])
    assert W.requests(doc) == [] and out == doc and "private" in refused[0]["why"]


def test_the_verdict_s_request_carries_the_question():
    asks = W.requests(results("ITC"), "What about ITC's margin?")
    assert asks[0]["question"] == "What about ITC's margin?" and not any("question" in a for a in asks[1:])
    assert not any("question" in a for a in W.requests(results("ITC")))
