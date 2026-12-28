"""One company over time (ask/answerabout.py): overview, change and lately, on the figures and filings the site served on 27 Dec 2026."""
import copy
import json
import re
from pathlib import Path

import jsonschema
import pytest
from test_answer_fill import block

from finlit.ask import answerabout as A
from finlit.ask import companywords as W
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
    assert first(A.change(who("TITAN"))) == "Titan Company's sales in FY26 were 4.0 times the FY21 figure, and its net profit was 5.2 times. Its operating margin rose to 9.5%, from 8.0%."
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
    # the exchange's own heading, in quotation marks (the coordinator, 27 Dec 2026)
    assert items[1]["what"] == "\u201cAcquisition of shares of Vivish Technologies Private Limited and sale of shares of Adonmo Private Limited\u201d"
    assert "No filing of note came in" in first(A.lately(who("DIXON"), TODAY))                          # a month of analyst meetings only
    assert A.filed_words({"category": "General Updates", "description": "X Limited has informed the Exchange about General Updates"}) == ""
    assert A.filed_words({"category": "Allotment", "description": "X Limited has informed the Exchange regarding Allotment of 242242 Shares."}) == "Allotment"


def test_a_filing_is_told_by_what_it_says_and_a_bare_heading_is_not_a_line():
    def said(cat, desc, **more):
        return A.filing({"category": cat, "description": desc, **more})[0]
    assert said("Credit Rating", "X Limited has informed the Exchange about Credit Rating") == ""
    assert said("Updates", "Please find attached a media statement issued by the Company.") == ""
    assert said("General Updates", "Pursuant to the inter-se transfer of 78,55,68,919 shares amongst the promoters, Network18 Media & Investments Limited has become a direct subsidiary of the Company.") == "Network18 Media & Investments Limited has become a direct subsidiary of the Company"
    assert said("Updates", "word " * 60) == ""                                                                          # cut by the exchange: never shown as if whole
    says = {"category": "Order", "description": "X Limited has informed the Exchange about Order", "text": "The company won an order of \u20b9450 crore from NTPC.", "words": "pdf"}
    assert A.filing(says) == ("The company won an order of \u20b9450 crore from NTPC.", "Order", True) and A.filing({**says, "words": "none"})[0] == "" == A.filing({k: v for k, v in says.items() if k != "words"})[0]


def test_line_one_names_the_filing_that_matters_most_and_a_figure_in_it_keeps_its_date_and_source():
    link = "https://nsearchives.nseindia.com/a.pdf"
    rows = [{"date": "2026-12-24", "category": "Credit Rating", "description": "X has informed the Exchange about Credit Rating", "link": link},
            {"date": "2026-12-23", "category": "Updates", "description": "Radisys Shanghai, a step-down subsidiary, is wound up.", "link": link},
            {"date": "2026-12-20", "category": "Order", "description": "", "text": "The company won an order worth \u20b9450 crore.", "words": "exchange", "link": link}]
    doc = A.lately(who("DIXON", events={"announcements": rows}), TODAY)
    assert D.validate(doc) == [] and "below" not in first(doc) and first(doc).startswith("Dixon Technologies told the exchange on 23 Dec 2026: \u201cRadisys")          # the filing's own words, in quotation marks (the coordinator, 27 Dec)
    items = block(doc, "timeline")["items"]
    cell = next(c for c in doc["cells"].values() if c["display"] == "\u20b9450 crore")
    assert D.said(items[1]["what"], doc["cells"]) == "The filing says: The company won an order worth \u20b9450 crore." and cell["period"] == "20 Dec 2026"
    assert "credit rating (24 Dec 2026)" in block(doc, "nothold")["text"]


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


# ------------------------------------------------------------------------------------------------ "nothing stood out" is never said of a table that says otherwise
def test_borrowings_that_outgrew_sales_and_a_margin_under_its_best_year_are_always_told():
    weaker = block(A.change(who("TITAN")), "twosides")["right"]
    assert "emptyWhy" not in weaker
    doc = A.change(who("TITAN"))
    said = [D.said(p, doc["cells"]) for p in weaker["points"]]
    assert said[0].startswith("Borrowings went from \u20b9164 crore to \u20b911,378 crore") and said[0].endswith("FinLit's figures don't show whether what is counted changed.")          # the coordinator's ruling of 27 Dec 2026
    assert D.to_text(doc).count("4.0 times") == 1                    # a fact is said once: line one has it
    assert said[1] == "Its operating margin is well under its best year. It was 9.5% in FY26, against 12.0% in FY23."
    over = A.overview(who("TITAN"))
    assert any("\u20b911,378 crore" in D.said(p, over["cells"]) for p in block(over, "twosides")["right"]["points"])


@pytest.mark.parametrize("sym", NAMES)
def test_nothing_stood_out_is_said_only_when_no_row_was_lower(sym):
    for make in (A.change, A.overview):
        doc = make(who(sym))
        sides = block(doc, "twosides")
        if sides and sides["right"].get("emptyWhy") == A.NOTHING:
            assert not A._slipped(A._Years(who(sym)))


def test_one_form_for_a_rise_everywhere():
    for sym in ("TITAN", "DIXON", "ETERNAL"):
        for make in (A.change, A.overview):
            text = D.to_text(make(who(sym)))
            assert not re.search(r"(?:rose|grew) (?:[2-9]\d\d|\d,\d{3})\.\d%[^.]*FY2\d to FY26", text) and "small base" not in text, sym
    assert "went from \u20b94,192 crore to \u20b954,364 crore" in D.to_text(A.change(who("ETERNAL")))


def test_a_merger_inside_the_years_starts_the_overview_at_the_first_full_year_after_it():
    doc = A.overview(who("HDFCBANK"))
    said = D.to_text(doc)
    assert D.validate(doc) == [] and "FY26 against FY25" in said and "not like for like" not in said and "FY21" not in said
    assert said.count("HDFC Ltd merged into the bank in July 2023") == 1 and any("merger" in s["name"] for s in block(doc, "sources")["items"])


def test_a_move_in_the_first_line_of_what_is_new_comes_with_the_reason_held_else_with_what_moved_it():
    import json
    from pathlib import Path
    for name, told in (("reliance", "its net profit rose 40.6% on the year; it said its oil-to-chemicals earnings rose 68% on refining margins."),          # the company's word, never a fact (the coordinator, 27 Dec 2026)
                       ("eternal", "its net profit rose 92.3% on a year earlier, and higher operating profit added \u20b9513 crore.")):
        doc = json.loads((Path(__file__).parents[2] / "docs" / "finlit-ai" / "answer-doc" / f"lately-{name}.json").read_text())
        assert D.validate(doc) == [] and told in D.to_text(doc).split("\n\n")[0]


def test_a_free_member_is_told_what_the_company_makes_when_an_open_section_says_it():
    doc = A.overview({**who("DIXON"), "words": W.company_words("DIXON", ("free",))})
    assert D.validate(doc) == [] and first(doc).startswith("Dixon Technologies makes smartphones, televisions, lighting and appliances for other brands. It had sales of")
    assert any("Consumer Electronics" in s["name"] for s in block(doc, "sources")["items"])


def test_borrowings_that_leapt_in_one_year_are_told_as_today_s_level_only():
    import copy
    w = copy.deepcopy(who("DIXON"))
    rows = w["fin"]["yearly"]["bs"]["rows"]["borrowings"]
    rows[-6:] = [100.0, 110.0, 120.0, 9000.0, 9100.0, 9200.0]
    text = D.to_text(A.change(w))
    assert "Borrowings were \u20b99,200 crore in FY26; most of the rise came in one year, FY24" in text and "Borrowings grew faster" not in text


def test_the_net_profit_row_says_what_it_did_without_a_one_time_gain():
    assert "The change is 54% without a one-time gain." in D.to_text(A.lately({**who("TITAN"), "words": W.company_words("TITAN", ("free", "paid"))}, TODAY))


def test_a_merger_in_the_years_gives_both_amounts_in_line_one():
    doc = A.change(who("HDFCBANK"))
    assert D.validate(doc) == []
    # the coordinator, 28 Dec 2026, point 12: "2.4 times" for both lines; the amounts of FY21 stand in the table
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == ("HDFC Bank's net interest income in FY26 was 2.4 times the FY21 figure, at \u20b91,63,124 crore, and its net profit 2.4 times, at "
                                                              "\u20b976,026 crore. HDFC Ltd merged into the bank in July 2023, so not all of the rise is growth.")
    assert "| FY21 | \u20b969,305 crore |" in D.to_text(doc) and "\u20b931,833 crore |" in D.to_text(doc)
    assert "The years before and after FY24 are not like for like." in block(doc, "scope")["text"]
    assert any("merger" in s["name"] for s in block(doc, "sources")["items"])


def test_a_quarter_is_told_with_its_one_time_gain_in_the_years_answer_too():
    told = {**who("TITAN"), "words": W.company_words("TITAN", ("free", "paid"))}
    text = D.to_text(A.change(told))
    assert "In the Sep 2026 quarter its net profit rose 113.7% on a year earlier. The change is 54% without a one-time gain." in text


def test_borrowings_many_times_higher_are_an_amount_and_never_the_first_risk():
    doc = A.overview({**who("TITAN"), "words": W.company_words("TITAN", ("free", "paid"))})
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "| Borrowings | \u20b911,378 crore | \u20b9164 crore | +\u20b911,214 crore |" in text and "see the amounts" not in text
    assert "whether what is counted changed" in text and "Borrowings" not in block(doc, "twosides")["right"]["points"][0]


def test_every_filing_line_one_names_has_its_line_and_its_link():
    day = "2026-12-27"
    filed = [{"date": f"2026-12-1{n}", "category": c, "description": "", "link": f"https://nsearchives.nseindia.com/{n}.pdf"} for n, c in ((5, "Change in Director(s)"), (4, "Change in Management"))]
    doc = A.lately({**who("HDFCBANK"), "lender": "bank", "events": {"announcements": filed}}, day)
    said, listed = D.said(doc["blocks"][0]["text"], doc["cells"]), {s["id"]: s for s in block(doc, "sources")["items"]}
    assert D.validate(doc) == [] and "a change of director (15 Dec 2026) and a change in senior management (14 Dec 2026)" in said
    assert [i["what"] for i in block(doc, "timeline")["items"]] == ["A change of director", "A change in senior management"] and doc["blocks"][2]["kind"] == "timeline"
    assert {f["link"] for f in filed} < {listed[s]["link"] for s in doc["blocks"][0]["sources"]}
    one = A.lately({**who("HDFCBANK"), "lender": "bank", "events": {"announcements": filed[:1]}}, day)          # one filing makes no list; its link stands with line one
    assert D.validate(one) == [] and block(one, "timeline") is None and filed[0]["link"] in str(block(one, "sources"))
