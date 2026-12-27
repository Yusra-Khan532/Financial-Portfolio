"""One company over time (ask/answerabout.py): overview, change and lately, on the figures and filings the site served on 27 Dec 2026."""
import copy
import json
from pathlib import Path

import pytest
from test_answer_fill import block

from finlit.ask import answerabout as A
from finlit.ask import answerdoc as D

HELD = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "about.json").read_text())
NAMES = {"TITAN": ("Titan Company", False), "DIXON": ("Dixon Technologies", False), "ETERNAL": ("Eternal", False), "RELIANCE": ("Reliance Industries", False), "HDFCBANK": ("HDFC Bank", "bank"),
         "ITC": ("ITC", False), "TMPV": ("Tata Motors Passenger Vehicles", False), "IDEA": ("Vodafone Idea", False), "MARUTI": ("Maruti Suzuki", False), "BAJFINANCE": ("Bajaj Finance", "nbfc")}
TODAY = "2026-12-27"


def who(sym, **more):
    return {"symbol": sym, "name": NAMES[sym][0], "lender": NAMES[sym][1], **copy.deepcopy(HELD[sym]), **more}


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def text(doc):
    return D.to_text(doc)


@pytest.mark.parametrize("sym", NAMES)
@pytest.mark.parametrize("make", [A.overview, A.change, lambda w: A.lately(w, TODAY)])
def test_every_company_gives_a_sound_document_of_each_kind(sym, make):
    doc = make(who(sym))
    assert D.validate(doc) == [] and len(first(doc).split()) <= 45 and not D.CAUSAL.search(text(doc))
    used = {i for c in doc["cells"].values() for i in (c.get("derived") or {}).get("inputs", [])} | {r for b in doc["blocks"] for r in D._cell_ids(b)}
    assert set(doc["cells"]) <= used                                                      # no figure is sent that nothing shows
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))


@pytest.mark.parametrize("sym", NAMES)
def test_every_yearly_figure_is_the_stored_one(sym):
    doc, pl = A.change(who(sym)), HELD[sym]["fin"]["yearly"]["pl"]
    for key, field in (("rev", "revenue"), ("np", "net_profit"), ("op", "operating_profit")):
        for when, i in (("now", -1), ("then", pl["periods"].index("FY22" if sym == "ETERNAL" else "FY21"))):
            c = doc["cells"].get(f"y.{key}.{when}")
            assert c is None or (c["value"], c["period"]) == (pl["rows"][field][i], pl["periods"][i])
    assert doc["cells"]["y.np.now"]["value"] == pl["rows"]["net_profit"][-1]


def test_the_change_leads_with_sales_profit_and_what_is_kept():
    # the wording asked for on 27 Dec 2026 before this file was merged: the measure is named ("its operating margin", not "it keeps")
    assert first(A.change(who("TITAN"))) == "Titan Company's sales in FY26 were 4.0 times the FY21 figure, and its net profit 5.2 times. Its operating margin rose to 9.5%, from 8.0%."
    dixon = A.change(who("DIXON"))
    assert "operating margin fell to 3.8%, from 4.4%" in first(dixon)                      # a thin margin: a small fall is a large part of it
    assert any(p.startswith("Its operating margin is lower") for p in block(dixon, "twosides")["right"]["points"])
    assert "It owes more." not in text(A.change(who("TITAN"))) and "\u20b9164 crore" in text(A.change(who("TITAN")))                 # its gold on loan may stand elsewhere: the amounts only
    assert "It owes more." in text(A.change(who("RELIANCE")))


def test_years_bent_by_a_one_off_or_a_business_sold_are_said_and_never_ranked():
    itc = A.change(who("ITC"))
    assert "not like for like" in first(itc) and "the bars are not like for like" in text(itc)
    assert not any("grew" in p or "keeps" in p for s in ("left", "right") for p in block(itc, "twosides")[s]["points"]) if block(itc, "twosides") else True
    idea = A.overview(who("IDEA"))
    assert "with a one-off gain of \u20b958,607 crore in it" in first(idea)
    assert "from a business sold or separated" in first(A.overview(who("TMPV")))


def test_what_it_does_is_its_own_first_sentence_or_nothing():
    def said(d, name="Reliance Industries"):
        return A.what_it_does({"profile": {"description": d}}, name)
    assert said("Reliance Industries Ltd. engages in refining, retail and telecommunications. It employs 389,414 people.") == "Reliance Industries engages in refining, retail and telecommunications."
    assert said("Reliance Industries Ltd. is India's largest refiner of crude oil and petrochemicals.") == "" and said("Founded in 1973, it runs 5 plants in India and abroad.") == "" and said("") == ""
    doc = A.overview(who("RELIANCE", stock={"profile": {"description": "Reliance Industries Ltd. engages in refining, retail and telecommunications."}}))
    assert D.validate(doc) == [] and first(doc).startswith("Reliance Industries engages in refining")
    named = A.overview(who("TITAN", industry="Consumer Durables"))
    assert first(named).startswith("Titan Company, listed under Consumer Durables, had sales of")


def test_lately_lists_the_filings_of_note_in_their_own_words_newest_first():
    items = block(A.lately(who("ETERNAL"), TODAY), "timeline")["items"]
    assert [i["date"] for i in items] == sorted((i["date"] for i in items), reverse=True) and all("2026-11-27" <= i["date"] <= TODAY for i in items)
    assert items[1]["what"] == "Acquisition of shares of Vivish Technologies Private Limited and sale of shares of Adonmo Private Limited"
    assert "No filing of note came in" in first(A.lately(who("DIXON"), TODAY))                          # a month of analyst meetings only
    assert A.filed_words({"category": "General Updates", "description": "X Limited has informed the Exchange about General Updates"}) == ""
    assert A.filed_words({"category": "Allotment", "description": "X Limited has informed the Exchange regarding Allotment of 242242 Shares."}) == "Allotment"


def test_lately_tells_the_share_price_only_when_it_is_recent():
    days = [f"2026-{m:02d}-{d:02d}" for m in (11, 12) for d in range(1, 29)][:-3]
    p = {"series": {"t": days, "c": [100.0 + i for i in range(len(days))]}}
    doc = A.lately(who("TITAN", ), TODAY, "What happened in the last month?", p)
    assert D.validate(doc) == [] and "The share price rose" in first(doc)
    assert "share price" not in first(A.lately(who("TITAN"), "2027-02-15", "", p))


def test_no_document_without_years():
    w = who("TITAN")
    w["fin"]["yearly"] = {}
    assert A.overview(w) is None and A.change(w) is None and A.lately(w, TODAY) is not None
    w["fin"] = None
    assert A.lately(w, TODAY) is None
