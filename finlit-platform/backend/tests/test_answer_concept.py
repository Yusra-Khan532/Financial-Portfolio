"""Questions about an idea (ask/answerconcept.py): the Glossary's own words, a made-up example told as one, and never a wrong kind of answer."""
import copy
import json
from pathlib import Path

import pytest
from test_answer_about import HELD
from test_answer_fill import block

from finlit.ask import answerconcept as C
from finlit.ask import answerdoc as D
from finlit.ask import answersend as S
from finlit.ask import cards
from finlit.ask.pages import glossary_terms

PE = "I am new to investing. What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?"


def test_a_ratio_is_defined_worked_through_and_read_for_the_companies_asked_about():
    doc = C.about(PE)
    assert D.validate(doc) == [] and doc["type"] == "concept" and doc["cells"] == {} and doc["private"] is False
    kinds = [b["kind"] for b in doc["blocks"]]
    assert kinds == ["verdict", "definition", "table", "table", "howtoread", "sources", "followups"]
    d = block(doc, "definition")
    assert d["formula"] == "P/E = Share price \u00f7 EPS" and d["example"].endswith("= 15.") and "Example (made-up figures)" in D.to_text(doc)
    assert [r["cells"]["kind"]["text"] for r in block(doc, "table")["rows"]] == ["IT company", "Bank or finance company"]
    assert "cheap" not in D.to_text(doc) and "expensive" not in D.to_text(doc)


@pytest.mark.parametrize("tid", list(C.READING))
def test_every_measure_with_its_own_reading_makes_a_sound_document(tid):
    t = next(x for x in glossary_terms() if x["id"] == tid)
    doc = C.term(t)
    assert D.validate(doc) == [] and len(block(doc, "table")["rows"]) == 3
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))


def test_no_entry_of_the_glossary_breaks_the_filler_and_most_make_a_document():
    docs = [C.term(t) for t in glossary_terms()]
    sound = [d for d in docs if d and D.validate(d) == []]
    assert len(sound) > 0.85 * len(docs)
    assert not any(C._JUDGES.search(b["text"]) for d in sound for b in d["blocks"] if b["kind"] in ("howtoread", "definition") and d["subject"]["id"] not in C.READING)


def test_two_terms_stand_side_by_side_and_nothing_is_told_twice():
    doc = C.about("What is the difference between ROE and ROCE?")
    assert D.validate(doc) == []
    t = block(doc, "table")
    assert [c["label"] for c in t["columns"]] == ["Question", "ROE", "ROCE"] and all("text" in v for r in t["rows"] for v in r["cells"].values())
    # the wording and the table asked for on 27 Dec 2026, before this file was merged
    assert block(doc, "verdict")["text"].startswith("ROE asks how much profit the owners' own money makes") and [r["cells"]["name"]["text"] for r in t["rows"]][-2:] == ["For a bank", "For a factory"]
    turned = C.about("What is the difference between ROCE and ROE?")
    assert [c["label"] for c in block(turned, "table")["columns"]] == ["Question", "ROCE", "ROE"] and block(turned, "table")["rows"][-2]["cells"]["a"] == {"text": "Not used."}


def test_two_terms_without_words_of_their_own_are_told_from_the_glossary():
    doc = C.about("What is the difference between P/E and P/B?")
    ex = [b for b in doc["blocks"] if b["kind"] == "definition"]
    assert D.validate(doc) == [] and ex and all(b["text"].endswith("worked through once.") and b["example"] for b in ex)


def test_the_p_e_is_shown_on_companies_everyone_knows():
    def pe(v, period="TTM"):
        return {"latest": {"pe": {"value": v, "period": period}}}
    q = "What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?"
    doc = C.about(q, {"TITAN": pe(60.4), "INFY": pe(22.0), "HDFCBANK": pe(16.6)})
    case = block(doc, "chart")                              # drawn, so that the answer has one thing to look at (the coordinator, 27 Dec 2026; it was a table)
    assert D.validate(doc) == [] and case["form"] == "bar" and case["x"] == ["Titan Company (consumer)", "Infosys (IT)", "HDFC Bank (bank)"] and doc["cells"]["real.titan"]["display"] == "60.4 times"
    assert case["series"][0]["values"] == [60.4, 22.0, 16.6] and D.said(case["title"], doc["cells"]) == "P/E at the latest price: from 16.6 times at HDFC Bank to 60.4 times at Titan Company"
    assert len(case["sources"]) == 3
    assert C.about(q, {"TITAN": pe(60.4)}) == C.about(q) == C.about(q, {"TITAN": pe(60.4), "INFY": pe(22.0, "FY26")})        # one is no comparison, nor are two spans


def test_with_no_filings_held_a_real_cement_figure_comes_from_the_report():
    from finlit.ask import companywords as W
    doc = C.earns("cement", {}, W.company_words("ULTRACEMCO", ("free", "paid")))
    case = block(doc, "howtoread")                          # our own report is told, never quoted
    assert D.validate(doc) == [] and "\u20b9974" in D.said(case["text"], doc["cells"]) and "Jul\u2013Sep 2026" in case["title"] and "doesn't hold" not in D.to_text(doc)


@pytest.mark.parametrize("q", ["What do promoter pledging and promoter selling tell an investor? Give recent Indian examples with dates.",
                               "What is a REIT in India, and which one has paid the most?", "What is a zzyzx ratio?", ""])
def test_a_question_that_asks_for_more_than_the_glossary_holds_keeps_its_plain_answer(q):
    assert C.about(q) is None


def both(lower=0.6, profit=None):
    whole = copy.deepcopy(HELD["TITAN"]["fin"])
    whole["meta"] = {**(whole.get("meta") or {}), "statement": "consolidated"}
    alone = copy.deepcopy(whole)
    alone["meta"]["statement"] = "standalone"
    rows = alone["quarterly"]["pl"]["rows"]
    for k in rows:
        by = (profit or lower) if k == "net_profit" else lower
        rows[k] = [None if v is None else round(v * by, 2) for v in rows[k]] if isinstance(rows[k], list) else rows[k]
    return alone, whole


ENTRY = cards.term_of("Consolidated and standalone results")


def test_a_company_s_results_on_both_bases_with_the_gap_worked_out():
    doc = C.bases("Titan Company", "TITAN", *both(), ENTRY)
    assert D.validate(doc) == []
    c = doc["cells"]
    assert c["rest.rev"]["value"] == pytest.approx(c["all.rev.now"]["value"] - c["one.rev.now"]["value"], abs=0.02)
    assert (c["one.rev.now"]["basis"], c["all.rev.now"]["basis"]) == ("standalone", "consolidated") and c["one.rev.now"]["source"] != c["all.rev.now"]["source"]
    text = D.to_text(doc)
    assert "The group's profit is higher than the parent's own." in text and "can't say which part of the group" in text
    assert "lower than the parent's own" in D.to_text(C.bases("Titan Company", "TITAN", *both(profit=1.4), ENTRY))


def test_both_bases_are_needed_and_for_the_same_quarter():
    alone, whole = both()
    assert C.bases("T", "TITAN", whole, whole, ENTRY) is None and C.bases("T", "TITAN", None, whole, ENTRY) is None          # the group's figures sent twice are never told as both
    late = copy.deepcopy(alone)
    pl = late["quarterly"]["pl"]
    pl["periodEnds"], pl["periods"] = pl["periodEnds"][:-1], pl["periods"][:-1]
    assert C.bases("T", "TITAN", late, whole, ENTRY) is None


async def test_the_send_path_reads_both_bases_only_for_the_question_that_asks(monkeypatch):
    alone, whole = both()

    class GW:
        async def json(self, path, params=None, **k):
            return (alone if (params or {}).get("statement") == "standalone" else whole) if path.endswith("/financials") else {"profile": {"name": "Titan Company Limited"}} if path == "/api/stocks/TITAN" else None

    async def named(gw, q, limit=2):
        return ["TITAN"] if "Titan" in q else []
    monkeypatch.setattr(S.companies, "named_in", named)
    doc = await S.build(GW(), "Explain the difference between standalone and consolidated results, using Titan as the example.")
    assert doc["type"] == "concept" and "rest.np" in doc["cells"]
    assert (await S.build(GW(), PE))["type"] == "concept"
    assert await S.build(GW(), "What is a REIT in India, and how have Titan's payouts compared with a bank fixed deposit?") is None


CEMENT = "How does a cement company make money, and what decides its profit per tonne?"


def filed(profit, price=None, end="2026-09-30", **more):
    paper = {"kind": "Investor presentation", "filed": "2026-10-19", "page": 5, "link": f"https://example.com/{profit}.pdf"}

    def one(v):
        return [{"quarter": "Q2 FY27", "periodEnd": end, "value": v, "valueText": f"{v:,}", "status": "filed", "document": paper, **more}]
    return {"company": {"kpis": {"ebitda_per_tonne": one(profit), **({"realisation": one(price), "cost_per_tonne": one(price - profit)} if price else {})}}}


def test_how_a_cement_company_earns_with_what_companies_filed():
    doc = C.earns("cement", {"ULTRACEMCO": filed(974), "SHREECEM": filed(1100, 4900), "JKCEMENT": None})
    assert D.validate(doc) == []
    tables = [b for b in doc["blocks"] if b["kind"] == "table"]
    assert len(tables) == 2 and [r["cells"]["name"]["text"] for r in tables[1]["rows"]] == ["UltraTech Cement", "Shree Cement"]
    assert tables[1]["rows"][0]["cells"]["realisation"] == {"blank": "not filed"} and doc["cells"]["a.ebitda_per_tonne"]["display"] == "\u20b9974"
    assert "don't rank them" in D.to_text(doc) and "best" not in json.dumps(tables[1])
    assert {s["link"] for s in block(doc, "sources")["items"][1:]} == {"https://example.com/974.pdf", "https://example.com/1100.pdf"}


@pytest.mark.parametrize("held", [{}, {"ULTRACEMCO": filed(974)}, {"ULTRACEMCO": filed(974), "SHREECEM": filed(1100, quoteHasLabel=False)}])
def test_with_fewer_than_two_sound_figures_no_company_is_shown(held):
    doc = C.earns("cement", held)
    assert D.validate(doc) == [] and doc["cells"] == {} and "doesn't hold" not in D.to_text(doc) and "a tonne" not in str(block(doc, "table")) and len(block(doc, "sources")["items"]) == 1


async def test_a_business_this_file_does_not_explain_keeps_its_plain_answer(monkeypatch):
    class GW:
        async def json(self, path, params=None, **k):
            return filed(974) if "ULTRACEMCO" in path else filed(1100) if "SHREECEM" in path else None

    async def named(gw, q, limit=2):
        return []
    monkeypatch.setattr(S.companies, "named_in", named)
    assert (await S.build(GW(), CEMENT))["subject"]["id"] == "earns-cement"
    assert await S.build(GW(), "How does an airline company make money?") is None


def test_roe_against_roce_is_worked_with_and_without_borrowing_and_shown_on_real_companies():
    held = {s: {"latest": {"roe": {"value": a, "period": "TTM"}, "roce": {"value": b, "period": "TTM"}}} for s, a, b in (("TITAN", 38.51, 47.05), ("INFY", 31.03, 38.72), ("HDFCBANK", 13.0, 7.0))}
    doc = C.about("What is the difference between ROE and ROCE?", held)
    said = D.to_text(doc)
    assert D.validate(doc) == [] and C.wants_real(doc)
    assert "| ROE: net profit for the owners' money | 15% | 24% |" in said and "| ROCE: profit before interest and tax for all the money | 20% | 20% |" in said and "made up" in said
    assert "| Infosys | 31.0% | 38.7% |" in said and "HDFC" not in said          # ROCE is not read for a bank
    assert D.validate(C.about("What is the difference between ROE and ROCE?")) == []


@pytest.mark.parametrize("q, says", [("MFD-05", "the NAV falls by what it pays"), ("MFD-13", "covers one period, ending today"), ("CMD-22", "in backwardation, it costs less"),
                                     ("PEQ-01", "a young, fast-growing one"), ("PFT-21", "an NRO account holds income earned in India")])
def test_two_terms_too_long_for_line_one_are_still_told_apart_in_it(q, says):
    bank = {x["id"]: x["question"] for x in json.loads((Path(C.__file__).parent / "qbank.json").read_text())["questions"]}
    doc = C.about(bank[q])
    lead = doc["blocks"][0]["text"]
    assert D.validate(D.with_sources(doc)) == [] and says in lead and "different things" not in lead


def test_every_idea_in_the_question_bank_that_is_answered_is_a_sound_document():
    bank = json.loads((Path(C.__file__).parent / "qbank.json").read_text())["questions"]
    made = {x["id"]: doc for x in bank if (doc := C.about(x["question"]))}
    assert {"MFD-05", "MFD-13", "CMD-22", "PEQ-01", "PFT-21", "EDU-06"} <= set(made) and {i: f for i, doc in made.items() if (f := D.validate(D.with_sources(doc)))} == {}


def test_a_cause_in_line_one_is_the_glossary_s_sentence_word_for_word():
    line = C.about("What is the time value of money?")["blocks"][0]
    held = next(t for t in glossary_terms() if t["id"] == "time-value-of-money")["meaning"]
    assert D.CAUSAL.search(line["text"]) and line["text"] in held and line["quoted"]["text"] == " ".join(held.split())
