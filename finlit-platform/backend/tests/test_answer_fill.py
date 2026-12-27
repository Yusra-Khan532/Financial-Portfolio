"""The results document filled from real quarterly figures (five companies' public quarterly tables as served on 26 Dec 2026), the plan for a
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

FIVE = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "quarterly_five.json").read_text())
NAMES = {"HDFCBANK": ("HDFC Bank", True), "IDEA": ("Vodafone Idea", False), "ITC": ("ITC", False), "RELIANCE": ("Reliance Industries", False),
         "BAJFINANCE": ("Bajaj Finance", True)}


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
    for cid, field in (("rev", "revenue"), ("op", "operating_profit"), ("np", "net_profit"), ("eps", "eps")):
        assert doc["cells"][f"{cid}.now"]["value"] == q["rows"][field][-1] and doc["cells"][f"{cid}.then"]["value"] == q["rows"][field][-5]
        assert doc["cells"][f"{cid}.then"]["period"] == "Sep 2025"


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
    doc = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, BANK_REG, lender=True)
    assert D.validate(doc) == []
    nim = doc["cells"]["nim.now"]
    assert nim["display"] == "3.10%" and doc["cells"]["nim.chg"]["display"] == "\u22120.32 percentage points"
    src = next(s for s in block(doc, "sources")["items"] if s["id"] == nim["source"])
    assert (src["name"], src["date"], src["page"]) == ("Investor presentation", "2026-10-22", 8)
    old = copy.deepcopy(BANK_REG)
    old["company"]["kpis"]["nim"] = old["company"]["kpis"]["nim"][1:]        # nothing filed for the results quarter
    assert "nim.now" not in F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, old, lender=True)["cells"]


def test_a_rise_in_bad_loans_is_a_weaker_line():
    reg = copy.deepcopy(BANK_REG)
    doc = {"kind": "Results filing", "filed": "2026-10-24", "page": 2}
    reg["company"]["kpis"]["gnpa"] = [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v}%", "status": "filed", "document": doc}
                                      for q, e, v in (("Q2 FY27", "2026-09-30", 2.4), ("Q2 FY26", "2025-09-30", 2.1))]
    d = F.results("SAHYBANK", "Sahyadri Bank", BANK_FIN, reg, lender=True)
    assert any("{gnpa.now}" in p for p in block(d, "twosides")["right"]["points"]) and not any("{gnpa.now}" in p for p in block(d, "twosides")["left"]["points"])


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
