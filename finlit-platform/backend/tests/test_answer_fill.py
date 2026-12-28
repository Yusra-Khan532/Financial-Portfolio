"""The results document filled from real quarterly figures (seven companies' public quarterly tables as served on 26 Dec 2026), the plan for a
question, and the seam for words."""
import pathlib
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
    assert kinds == ["verdict", "scope", "keyfigures", "table", "bridge", "twosides", "chart", "howtoread", "watch", "sources", "followups"]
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
    made = X.files()
    assert {f.stem for f in X.OUT.glob("*.json")} == set(made), "every committed example is built by the one script, and none is left over"
    for name, body in made.items():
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
    assert ch["series"][0]["values"][5] is None and ch["title"].endswith("a year earlier")          # the coordinator's ruling of 27 Dec 2026: the two marked bars, no count of quarters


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
    assert verdict(doc).endswith("Higher net interest income added \u20b94,211 crore, but higher other costs took away \u20b94,868 crore. Those are mostly running costs and money set aside for bad loans.")
    assert points(doc, "left")[0].startswith("The bank's core income grew, faster than its profit.")
    from finlit.ask import companywords
    told = D.to_text(F.results("HDFCBANK", "HDFC Bank", FIVE["HDFCBANK"], None, "", "bank", words=companywords.company_words("HDFCBANK", ("free", "paid"))))
    assert "bad loans and insurance payouts" in told and "the payouts of its insurance business, not split" in told          # its report names the insurance arm
    assert [t["name"].split(",")[0] for t in block(doc, "keyfigures")["items"]] == ["Net profit", "Net interest income", "Profit before tax"]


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
        jump = [p for p in points(doc, "right") if p.startswith("Sales rose but operating profit fell")]
        assert len(jump) == 1 and "don't show why" in jump[0] and not any("kept" in p or "outran" in p for p in points(doc, "right"))
        # ITC's margin fell mostly on paper, as its sales count a duty from 1 Feb 2026: its watch line is on net revenue (the coordinator, 27 Dec 2026)
        look = "Net revenue, after the duty" if sym == "ITC" else "Whether the operating margin recovers"
        assert any(look in i["measure"] for i in block(doc, "watch")["items"])


def test_a_fall_in_other_income_is_never_told_as_good():
    assert any("Less came from other income. It was \u20b9414 crore, 56.3% less than a year earlier." in p for p in points(results("MARUTI"), "right"))
    assert not any("other income" in p for p in points(results("MARUTI"), "left"))


def test_a_one_off_is_taken_out_before_tax_and_the_result_said_both_ways():
    doc = results("TMPV")
    c = doc["cells"]["pbx.now"]
    assert c["value"] == round(doc["cells"]["pbt.now"]["value"] - doc["cells"]["exc.now"]["value"], 2) and c["display"] == "\u20b9374 crore"
    assert any("a profit of \u20b9374 crore" in p and "with them it was a loss of \u20b96,364 crore" in p for p in points(doc, "left"))
    # with no report beside it, line one has room for one word less; the year-earlier profit was not like for like: the gain is named for what it was (the coordinator, 27 Dec 2026)
    assert "one-off gain of \u20b982,616 crore from separating its trucks" in verdict(doc)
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


def test_an_empty_side_says_so_in_plain_words():
    bank = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, BANK_REG, lender="bank")
    assert block(bank, "twosides")["left"]["emptyWhy"] == "Nothing stood out as better than a year earlier."
    assert "emptyWhy" not in block(results("RELIANCE"), "twosides")["right"]                      # one point stands by itself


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


# ------------------------------------------------------------------------------------------------ what moved the profit
@pytest.mark.parametrize("sym", NAMES)
def test_the_parts_add_up_to_the_change(sym):
    doc = results(sym)
    b = block(doc, "bridge")
    c = doc["cells"]
    unsplit = [i for i in b["items"] if i["cell"] == "rest.eff"]
    if sym == "HDFCBANK":                       # the filed lines miss its profit before tax by Rs 84 crore over the two quarters: shown as its own part
        assert c["rest.eff"]["display"] == "\u221284 crore".replace("\u2212", "\u2212\u20b9") and b["items"][-1] == unsplit[0]
    else:
        assert not unsplit
    assert abs(sum(c[i["cell"]]["value"] for i in b["items"]) - c[b["total"]["cell"]]["value"]) <= D.BRIDGE_GAP
    # Reliance's net profit is the shareholders' share, a tenth or more under its profit less tax: its parts go on to the net profit, through the tax
    # and that share (the coordinator, 27 Dec 2026; tests/test_answer_share.py). Every other company's stop at the profit before tax, as before.
    line = "np" if sym == "RELIANCE" else "pbt"
    assert c[b["total"]["cell"]]["value"] == pytest.approx(c[f"{line}.now"]["value"] - c[f"{line}.then"]["value"], abs=0.01)
    sizes = [abs(c[i["cell"]]["value"]) for i in b["items"]]
    assert sizes == sorted(sizes, reverse=True)


def test_the_largest_part_leads_the_verdict():
    m = verdict(results("MARUTI"))
    assert "Lower other income took away the most: \u20b9532 crore of the \u20b91,122 crore fall in profit before tax." in m          # 946 less 414, the two as the table shows them
    assert m.count(". ") == 1 and points(results("MARUTI"), "right")[0].startswith("Sales rose but operating profit fell")      # two sentences; the third opens the points
    assert points(results("MARUTI"), "right")[1].startswith("Less came from other income")
    # without its one-off charge the loss got smaller: that is told before the largest part (the coordinator's ruling, 27 Dec 2026, on this very line)
    assert verdict(results("IDEA")).endswith("with a one-off charge of \u20b9462 crore in it. Without one-off items, the loss before tax narrowed to \u20b95,499 crore, from \u20b95,565 crore.")


def test_a_bridge_that_does_not_add_up_is_refused():
    doc = results("MARUTI")
    block(doc, "bridge")["items"].pop()
    assert any("miss the total by \u20b910.5 crore" in p for p in D.validate(doc))
    doc = results("MARUTI")
    block(doc, "bridge")["items"][0]["cell"] = "oi.now"
    assert any("signed amounts" in p for p in D.validate(doc))
    fin = copy.deepcopy(FIVE["MARUTI"])
    fin["quarterly"]["pl"]["rows"]["other_income"][-1] += 50                # a figure that does not fit the rest
    assert block(results("MARUTI", fin), "bridge") is None and D.validate(results("MARUTI", fin)) == []


def test_a_one_off_is_told_once_and_never_as_what_went_well():
    for sym in ("IDEA", "ITC", "TMPV"):
        both = points(results(sym), "left") + points(results(sym), "right")
        assert sum("one-off items" in p.split(". ")[0] for p in both) == 1 and not any(p.startswith("One-off") for p in both)
    assert points(results("IDEA"), "left")[0].startswith("Before one-off items, the loss narrowed.")
    assert points(results("ITC"), "left")[0].startswith("Before one-off items, profit before tax rose on the quarter before.")


def test_an_earlier_quarter_bent_by_a_one_off_says_so():
    said = " ".join(points(results("IDEA"), "right"))
    assert "in the Jun 2026 quarter, which held a one-off gain of \u20b91,611 crore" in said


def test_a_chart_s_title_gives_the_direction_when_the_latest_is_no_extreme():
    doc = results("IDEA")
    assert D.said(block(doc, "chart")["title"], doc["cells"]) == "Operating profit was \u20b94,981 crore, against \u20b94,685 crore a year earlier"          # the coordinator's ruling of 27 Dec 2026
    doc = results("RELIANCE")
    assert D.said(block(doc, "chart")["title"], doc["cells"]) == "Net profit was \u20b925,548 crore, against \u20b918,165 crore a year earlier"          # the coordinator's ruling of 27 Dec 2026


# ------------------------------------------------------------------------------------------------ the company's own words
WORDS = "Our margins were lower this quarter due to higher steel prices and launch costs"


def reason(text=WORDS, topic="operating profit", link="https://example.com/call.pdf", filed="2026-10-30", **more):
    return {"text": text, "topic": topic, "kind": "Call transcript", "filed": filed, "page": 2, "link": link, "scope": "company", "direction": "down", "against": "year", **more}


def test_the_company_s_own_reason_is_quoted_with_its_page_and_replaces_the_line_that_none_is_shown():
    doc = results("MARUTI", reasons=[reason(topic="other income", text="Other income was lower due to a fall in the value of the investments we hold"), reason(speaker="Chief Financial Officer")])
    items = block(doc, "quote")["items"]
    src = next(s for s in block(doc, "sources")["items"] if s["id"] == items[1]["source"])
    assert D.validate(doc) == [] and items[1]["text"] == WORDS and items[1]["speaker"] == "Chief Financial Officer" and len(items) == 2
    assert items[0]["text"].startswith("Other income was lower")                          # the largest part of the change is explained first
    assert (src["date"], src["page"], src["link"]) == ("2026-10-30", 2, "https://example.com/call.pdf")
    assert "own words are below" in D.to_text(doc) and "don't show why" not in D.to_text(doc)


def test_a_reason_is_quoted_only_when_finlit_s_own_figure_agrees():
    assert block(results("MARUTI", reasons=[reason()]), "quote")                                        # operating profit fell on the year: they agree
    for w in (reason(direction="up"), reason(topic="sales"), reason(against="quarter", direction="up"), reason(against=None), reason(direction=None), reason(scope=None)):
        doc = results("MARUTI", reasons=[w])
        assert block(doc, "quote") is None and "don't show why" in D.to_text(doc), w                    # sales rose, so a reason for lower sales is dropped


def test_a_segment_s_reason_is_told_as_the_segment_s_and_never_as_the_company_s():
    doc = results("MARUTI", reasons=[reason(scope="Pipes segment")])
    assert D.validate(doc) == [] and block(doc, "quote")["items"][0]["about"] == "Pipes segment"
    text = D.to_text(doc)
    assert "On the Pipes segment: \u201c" in text and "own words are below" not in text and "don't show why" in text


def test_a_reason_about_something_else_does_not_claim_to_explain_the_margin():
    doc = results("MARUTI", reasons=[reason(topic="other income")])
    assert block(doc, "quote") and "own words are below" not in D.to_text(doc) and "don't show why" in D.to_text(doc)


@pytest.mark.parametrize("held", [None, [], [reason(text="")], [reason(link="/x")], [reason(filed="soon")], ["words"]])
def test_words_without_a_dated_linked_document_are_never_quoted(held):
    doc = results("MARUTI", reasons=held)
    assert block(doc, "quote") is None and "don't show why" in D.to_text(doc)


def test_with_no_stated_reason_the_volume_filed_for_the_quarter_is_told():
    paper = {"kind": "Investor presentation", "filed": "2026-10-30", "page": 4, "link": "https://example.com/p.pdf"}
    reg = {"symbol": "MARUTI", "kpis": [{"id": "vol_total", "name": "Vehicles sold", "unit": "units", "definition": "Total vehicles sold in the quarter."}],
           "company": {"kpis": {"vol_total": [{"quarter": q, "periodEnd": e, "value": v, "valueText": t, "status": "filed", "document": paper}
                                              for q, e, v, t in (("Q2 FY27", "2026-09-30", 600000, "6,00,000"), ("Q2 FY26", "2025-09-30", 500000, "5,00,000"))]}}}
    doc = results("MARUTI", registry=reg)
    assert D.validate(doc) == []
    assert any("vehicles sold rose 20.0%, and FinLit's figures don't show the rest" in p for p in points(doc, "right"))


def test_a_loss_is_named_as_one_and_what_to_watch_says_why_it_matters():
    doc = results("IDEA", next_results="2027-02-10")
    names = [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]]
    assert "Net loss" in names and "Net profit" not in names and doc["cells"]["np.sizenow"]["display"] == "\u20b95,975 crore"
    assert block(doc, "keyfigures")["items"][0]["name"].startswith("Net loss")
    assert [i["name"] for i in block(doc, "bridge")["items"]] == ["Higher interest cost", "One-off items: worse than a year earlier", "Higher operating profit", "Higher other income", "Lower depreciation"]          # the item's name says it is the change: the coordinator's ruling of 27 Dec 2026
    assert block(doc, "keyfigures")["items"][0]["good"] == "down" and all(r["good"] == "down" for r in block(doc, "table")["rows"] if "oss" in r["cells"]["name"]["text"].split(",")[0])
    first = block(doc, "watch")["items"][0]
    assert D.said(first["why"], doc["cells"]) == "It covered 45.9% of them this quarter." and all(i["date"] == "2027-02-10" for i in block(doc, "watch")["items"])


def test_a_narrower_loss_is_a_smaller_figure_whose_fall_is_good():
    fin = copy.deepcopy(FIVE["IDEA"])
    fin["quarterly"]["pl"]["rows"]["net_profit"][-1] = -3000.0
    tile = block(results("IDEA", fin), "keyfigures")["items"][0]
    doc = results("IDEA", fin)
    assert tile["good"] == "down" and doc["cells"][tile["change"]]["display"].startswith("loss narrower") and doc["cells"][tile["cell"]]["value"] == 3000.0


def test_a_weaker_margin_opens_its_side():
    assert points(results("RELIANCE"), "right")[0].startswith("Less of each rupee of sales was kept")


def test_a_lender_s_bad_loans_come_first_among_its_ratios_and_are_a_point():
    reg = copy.deepcopy(BANK_REG)
    paper = {"kind": "Results filing", "filed": "2026-10-24", "page": 2, "link": "https://example.com/r.pdf"}
    have = {"casa": (38.0, 39.1), "nim": (3.1, 3.4), "nnpa": (0.42, 0.39), "gnpa": (1.4, 1.3)}
    reg["kpis"] = [{"id": f"other{i}", "name": f"Other {i}", "unit": "%"} for i in range(6)] + [{"id": k, "name": k.upper(), "unit": "%"} for k in have]
    reg["company"]["kpis"] = {k: [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v}%", "status": "filed", "document": paper}
                                  for q, e, v in (("Q2 FY27", "2026-09-30", a), ("Q2 FY26", "2025-09-30", b))] for k, (a, b) in have.items()}
    doc = results("HDFCBANK", registry=reg)
    rows = [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]]
    assert D.validate(doc) == [] and rows[-4:] == ["GNPA", "NNPA", "NIM", "CASA"] and len(rows) <= 10
    assert points(doc, "right")[0].startswith("GNPA rose: a larger share of its loans has stopped being repaid. It rose by 0.10 percentage points to 1.40%") and next(r for r in block(doc, "table")["rows"] if r["cells"]["name"]["text"] == "GNPA")["good"] == "down"


def test_a_ratio_of_the_bank_alone_says_so_and_is_never_set_against_the_group_s():
    reg = copy.deepcopy(BANK_REG)
    paper = {"kind": "Results filing", "filed": "2026-10-24", "page": 2, "link": "https://example.com/r.pdf"}

    def doc_with(before):
        reg["company"]["kpis"] = {"nim": [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v}%", "status": "filed", "document": paper, "basis": b}
                                          for q, e, v, b in (("Q2 FY27", "2026-09-30", 3.1, "standalone; annualised"), ("Q2 FY26", "2025-09-30", 3.4, before))]}
        return results("HDFCBANK", registry=reg)
    same, mixed = doc_with("standalone"), doc_with("consolidated")
    assert same["cells"]["nim.now"]["basis"] == "standalone" and "nim.chg" in same["cells"] and "nim.chg" not in mixed["cells"]
    assert any(r["cells"]["name"]["text"].endswith(", standalone") for r in block(same, "table")["rows"]) and D.validate(same) == D.validate(mixed) == []


def _fresh(sym, name):
    import json
    from pathlib import Path

    from finlit.ask import companywords
    held = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "about.json").read_text())[sym]["fin"]
    return F.results(sym, name, held, words=companywords.company_words(sym, ("free", "paid")))


def test_growth_is_never_passed_over_and_the_reason_a_report_holds_stands_in_line_one():
    doc = _fresh("DIXON", "Dixon Technologies")
    assert D.validate(doc) == [] and verdict(doc) == ("Dixon Technologies' net profit fell 48.7% to \u20b9344 crore in the Sep 2026 quarter, after a smaller fair-value gain on its "
                                                      "Aditya Infotech stake than a year earlier.")
    assert points(doc, "left") == ["Sales and operating profit both grew. Operating profit was \u20b936 crore more than a year earlier."]
    assert any(p.startswith("Operating profit grew far more slowly than sales. Sales were 46.7% higher and operating profit 6.3% higher") for p in points(doc, "right"))
    assert "What lies behind the quarter" not in D.to_text(doc)          # line one has given it
    assert "other owners of group companies" in D.to_text(doc)          # 530 before tax less 121 of tax is not 344


def test_a_result_with_a_one_time_gain_in_it_does_not_stand_alone_in_line_one():
    doc = _fresh("TITAN", "Titan Company")
    assert D.validate(doc) == [] and verdict(doc) == ("Titan Company's net profit rose 113.7% to \u20b92,393 crore in the Sep 2026 quarter. Titan said profit excluding a non-operating "
                                                      "fair-value gain rose 54% to \u20b91,722 crore.")


def test_the_short_table_has_six_rows_at_most_and_the_why_stands_before_the_two_sides():
    for sym in ("TMPV", "IDEA", "HDFCBANK", "ITC", "MARUTI"):
        doc = results(sym)
        rows = block(doc, "table")["rows"]
        assert sum(not r.get("detail") for r in rows) <= F.SHORT_ROWS, sym
        assert all(r.get("detail") for r in rows if r["cells"]["name"].get("text") == "Tax"), sym
        # what the three cards show stands in the detailed table only: the coordinator's ruling of 27 Dec 2026
        cards = {i["cell"].split(".")[0] for i in block(doc, "keyfigures")["items"]}
        assert not any(r["cells"]["now"].get("cell", "").split(".")[0] in cards for r in rows if not r.get("detail")), sym
        assert sum(not r.get("detail") for r in rows) >= 2, sym
    kinds = [b.get("title") or b["kind"] for b in _fresh("TITAN", "Titan Company")["blocks"]]
    assert kinds.index("What lies behind the quarter") < kinds.index("twosides")


def test_a_point_better_on_one_base_and_worse_on_the_other_names_both():
    assert any(p.startswith("Less of each rupee of sales was kept than a year earlier.") for p in points(results("RELIANCE"), "right"))


def test_when_the_one_offs_turn_the_way_it_went_line_one_says_so():
    def line(pbt, was, exc, exc_was, np, np_was):
        fin = copy.deepcopy(FIVE["ITC"])
        q = fin["quarterly"]["pl"]
        n, then = len(q["periods"]) - 1, len(q["periods"]) - 5
        for key, a, b in (("profit_before_tax", pbt, was), ("exceptional_items", exc, exc_was), ("net_profit", np, np_was), ("net_profit_continuing", np, np_was), ("tax", pbt - np, was - np_was)):
            q["rows"].setdefault(key, [None] * len(q["periods"]))
            q["rows"][key][n], q["rows"][key][then] = float(a), float(b)
        doc = F.results("ITC", "Alpha", fin)
        assert D.validate(doc) == [], D.validate(doc)
        return D.said(doc["blocks"][0]["text"], doc["cells"])
    up = line(1200, 1000, 400, 0, 900, 750)
    assert "rose 20.0%" in up and "with a one-off gain of \u20b9400 crore in it. Without one-off items, profit before tax fell 20.0%." in up
    assert "ithout one-off" not in line(1200, 1000, 100, 0, 900, 750)                 # still a rise without it: line one keeps its largest part
    last = line(1200, 1500, 0, 600, 900, 1100)                                       # the one-off stood in the year before
    assert "in it" not in last and "Without one-off items, profit before tax rose 33.3%." in last


def test_what_line_one_gives_beside_the_result_is_kept_for_the_word_writer_only_when_asked():
    from finlit.ask import companywords as W
    words = W.company_words("ETERNAL", ("free", "paid"))
    assert "reason" not in F.results("ETERNAL", "Eternal", FIVE_MORE("ETERNAL"), words=words)
    doc = F.results("ETERNAL", "Eternal", FIVE_MORE("ETERNAL"), words=words, inside=True)
    r = doc["reason"]
    assert r["kind"] == "beside" and r["measure"] == "np" and D.said(r["text"], doc["cells"]) == "on revenue up 77.6%: Blinkit's net order value rose 79%"
    assert r["source"] in {s["id"] for s in D.with_sources(doc)["blocks"][-2]["items"]}
    assert F.results("ITC", "ITC", FIVE["ITC"], inside=True)["reason"] is None
    titan = F.results("TITAN", "Titan Company", FIVE_MORE("TITAN"), words=W.company_words("TITAN", ("free", "paid")), inside=True)
    assert titan["reason"]["kind"] == "without" and D.said(titan["reason"]["text"], titan["cells"]) == "or 54% without a one-time gain"
    assert "The change is 54% without a one-time gain." in D.to_text(titan)


def FIVE_MORE(sym):
    held = json.loads((pathlib.Path(__file__).parent / "fixtures" / "answer_doc" / "about.json").read_text(encoding="utf-8"))
    return held[sym]["fin"]


def test_a_chart_s_two_ends_within_two_percent_are_about_the_same():
    fin = copy.deepcopy(FIVE["RELIANCE"])
    for last, says in ((18_400.0, "Net profit is about the same as a year earlier, "), (18_700.0, "Net profit was \u20b918,700 crore, against \u20b918,165 crore a year earlier"), (19_000.0, "Net profit was \u20b919,000 crore, against \u20b918,165 crore a year earlier")):          # the coordinator's ruling of 27 Dec 2026
        fin["quarterly"]["pl"]["rows"]["net_profit"][-1] = last
        doc = F.results("RELIANCE", "Reliance Industries", fin)
        assert D.validate(doc) == [] and D.said(block(doc, "chart")["title"], doc["cells"]).startswith(says)
