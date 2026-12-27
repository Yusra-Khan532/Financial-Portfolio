"""A sector explained (ask/answersector.py): from FinLit's own deep report, at the sections the member's plan opens, each figure as the report prints it."""
import asyncio
import re

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answersector as X
from finlit.ask import answersend as S

DEFENCE = "Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks."
ALL = ("free", "paid")
NAMES = ("defence", "auto components", "automobile", "NBFC", "insurance", "capital markets", "banking", "pharma", "hospital", "healthcare", "cement", "steel", "metals", "paints",
         "consumer durables", "FMCG", "fertiliser", "chemicals", "textile", "telecom", "power", "real estate", "oil and gas", "railway wagon", "capital goods", "construction", "airline",
         "hotel", "retail", "IT")


@pytest.mark.parametrize("levels", [("free",), ALL])
@pytest.mark.parametrize("name", NAMES)
def test_every_sector_is_sound_and_each_figure_stands_in_a_section_open_to_the_member(name, levels):
    doc = X.sector(f"Explain the {name} sector in India", levels)
    assert D.validate(doc) == [] and doc["type"] == "sector" and doc["private"] is False
    d = X.pack.doc(X.asked(f"Explain the {name} sector in India")[0], "full")
    held = "".join(X._text(s["body_html"]) for s in d["sections"] if s["access"] in levels).replace(" ", "").replace("crore", "Cr")
    own = {s["id"] for s in block(doc, "sources")["items"] if s["name"].startswith(f"FinLit Learn: {d['title']}, ")}
    for cid, c in doc["cells"].items():
        assert c["source"] not in own or c["display"].replace(" crore", " Cr").replace(" ", "") in held, (cid, c["display"])
    assert (block(doc, "twosides") is not None) is (levels == ALL)
    assert (block(doc, "nothold") is not None) is (levels != ALL)


def test_the_defence_question_gets_its_companies_its_drivers_and_its_risks():
    doc = X.sector(DEFENCE, ALL)
    assert D.said(block(doc, "verdict")["text"], doc["cells"]).startswith("The aerospace and defence industry makes what India's armed forces fly, sail, fire and see with.")
    who = [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]]
    assert who[:2] == ["Hindustan Aeronautics", "Bharat Electronics"] and all(doc["links"][w].startswith("/stocks/") for w in who)
    sides = block(doc, "twosides")
    assert any(p.startswith("Exports: ") for p in sides["left"]["points"]) and any(p.startswith("Order timing and one buyer: ") for p in sides["right"]["points"])
    assert "Union Budget" in block(doc, "watch")["items"][0]["measure"]
    assert not re.search(r"\b(?:cheap|expensive|attractive)\b", D.to_text(doc), re.I)


def test_a_free_member_is_told_what_the_plan_leaves_out_and_sees_none_of_it():
    text = D.to_text(X.sector(DEFENCE, ("free",)))
    assert "your plan doesn't open" in text and "Order timing" not in text and "Union Budget" not in text


def test_numbered_headings_lose_their_number_and_keep_their_place():
    sides = block(X.sector("Explain the banking sector", ALL), "twosides")
    assert sides["left"]["points"][0].startswith("Broad loan demand: ") and sides["right"]["points"][0].startswith("Deposits falling further behind loans: ")


@pytest.mark.parametrize("q", [
    "Which sectors am I missing?", "Is the defence sector a good buy?", "How is the banking sector performing this week?", "Compare the cement and steel sectors",
    "What are the key risks for India's steel industry, and which companies are most exposed to each?", "How concentrated is India's cement industry?",
    "Explain the value chain of the Indian textile industry, from fibre to garment, with the listed companies at each stage.", "Explain cement and steel sectors", "What is it like in the paint industry's results?"])
def test_another_question_about_a_sector_is_left_alone(q):
    assert X.asked(q) is None


def test_it_is_sent_through_the_one_door(monkeypatch):
    async def none(*_):
        return []
    monkeypatch.setattr(S.companies, "named_in", none)
    doc = asyncio.run(S.build(None, DEFENCE, levels=ALL))
    assert doc["type"] == "sector" and D.validate(doc) == [] and all(b.get("sources") for b in doc["blocks"] if b["kind"] in ("verdict", "table", "twosides", "watch"))


def test_line_one_gives_the_size_the_growth_and_a_risk_and_the_table_the_largest_with_their_figures():
    doc = X.sector(DEFENCE, ALL)
    assert D.said(block(doc, "verdict")["text"], doc["cells"]) == (
        "The aerospace and defence industry makes what India's armed forces fly, sail, fire and see with. The sector's 33 listed companies are worth \u20b99,51,752 crore; sales grew 23.3% in "
        "Jul\u2013Sep 2026, at a 22.0% operating margin. A main risk is order timing and one buyer.")
    t = block(doc, "table")
    rows = {r["cells"]["name"]["text"]: {k: D.said("{" + c["cell"] + "}", doc["cells"]) if "cell" in c else c.get("text") for k, c in r["cells"].items()} for r in t["rows"]}
    assert rows["Bharat Electronics"] == {"name": "Bharat Electronics", "does": "State-owned, makes radars, missile systems and other defence electronics.", "value": "\u20b93,09,204 crore", "growth": "26.5%", "margin": "27.9%"}
    assert "Astra Microwave Products" in rows and "Zen Technologies" in rows and not any("company report" in n for n in rows)
    worth = [float(re.sub(r"[^\d.]", "", r["value"])) for r in rows.values()]
    assert worth == sorted(worth, reverse=True)
    assert all(len(s.split()) <= 34 for s in re.split(r"(?<=[.])\s", block(doc, "definition")["text"]))
    c = block(doc, "chart")
    assert c["x"] == ["FY19", "FY25", "FY26"] and c["series"][0]["values"] == [10746.0, 23622.0, 38424.0] and c["note"] == "FY20 to FY24 are not held."


@pytest.mark.parametrize("name", NAMES)
def test_growth_and_margin_are_of_the_newest_quarter_over_when_the_report_was_written(name):
    doc = X.sector(f"Explain the {name} sector in India", ALL)
    when = {c["period"][:12] for k, c in doc["cells"].items() if k in ("size.growth", "size.margin") or k.endswith((".g", ".m")) and k.startswith("n")}
    assert when <= {"Jul\u2013Sep 2026"}, when


def test_the_companies_table_leaves_no_larger_one_out_and_says_why_sales_swung():
    doc = X.sector("Explain the aerospace and defence sector in India and the companies in it", ("free", "paid"))
    t = next(b for b in doc["blocks"] if b["kind"] == "table")
    # the title and Sigma's place follow the coordinator's order of 27 Dec 2026, before this file was merged: a page that shows six rows names no
    # eight, and a company whose business isn't held is named under the table with its value and has no row of its own
    assert t["title"] == "The largest listed companies, by market value" and [bool(r.get("detail")) for r in t["rows"]] == [False] * 6 + [True] * 2
    note = D.said(t["note"], doc["cells"])
    assert "Sigma Advanced Systems (\u20b918,746 crore) is left out: FinLit doesn't hold what it makes." in note
    shown = {r["cells"]["name"]["text"]: float(re.sub(r"[^\d.]", "", doc["cells"][r["cells"]["value"]["cell"]]["display"])) for r in t["rows"]}
    body = {s["key"]: s["body_html"] for s in X.pack.doc("A-I-capital-goods--aerospace-defense", "full")["sections"]}["cos"]
    for _, name, held in X.W._snapshots(body):          # the proof: whoever is worth more than the last row shown stands in a row or in the note
        worth = X._WORTH.search(X._text(held))
        assert name in shown or name in note or worth and float((worth[1] or worth[2]).replace(",", "")) <= min(shown.values()), name
    assert "Data Patterns (India)'s quarter was weak after a strong year." in t["note"] and "Zen Technologies' revenue swings with orders." in t["note"]


def test_largest_is_claimed_only_when_the_report_proves_it():
    def snap(sym, name, worth):
        return f'<h3><a href="/stocks/{sym}">{name}</a></h3><p>{name} makes parts. Worth \u20b9{worth} Cr on 20 Dec 2026.</p>'

    class R:
        def __init__(self, lead, *held):
            self.text = f"<p>{lead}</p>" + "".join(snap(*h) for h in held)

        def body(self, key):
            return self.text
    rows, got = [{"cells": {"name": {"text": "Alpha"}}}, {"cells": {"name": {"text": "Beta"}}}], [{"_": "900"}, {"_": "500"}]
    says = "The 3 largest listed companies by value."
    held = [("AAA", "Alpha", "900"), ("BBB", "Beta", "500")]
    assert X._largest(R(says, *held, ("CCC", "Gamma", "400")), rows, got) is True
    assert X._largest(R(says, *held, ("CCC", "Gamma", "600")), rows, got) is False and X._largest(R("Some of its companies.", *held), rows, got) is False


@pytest.mark.parametrize("q, note", [("Explain the IT sector in India and the companies in it", "Coforge bought Encora in 2026, so its sales are not like for like."),
                                     ("Explain the pharma sector in India and its companies", "Torrent Pharma merged JB Chemicals from 8 Jul 2026, so its sales are not like for like.")])
def test_sales_that_jumped_with_a_business_bought_say_so(q, note):
    doc = X.sector(q, ("free", "paid"))
    assert D.validate(doc) == [] and note in next(b for b in doc["blocks"] if b["kind"] == "table")["note"]


def test_defence_names_the_shipyards_classed_elsewhere_and_leaves_the_years_not_held_open():
    from finlit.ask import companywords as W
    doc = X.sector("Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks.", ("free", "paid"))
    text, bars = D.to_text(doc), next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert D.validate(doc) == [] and "Mazagon Dock and Cochin Shipyard are in FinLit's shipbuilding report." in text and doc["links"]["Cochin Shipyard"] == "/stocks/COCHINSHIP"
    assert any("ship-building" in (s.get("link") or "") for s in block(doc, "sources")["items"])
    assert all(any("ship-building" in r for r in W.reports_of(s)) and not any("aerospace-defense" in r for r in W.reports_of(s)) for s in ("MAZDOCK", "COCHINSHIP"))
    assert bars["x"] == ["FY19", "FY25", "FY26"] and bars["at"] == [0, 6, 7]          # six years apart, then one
    assert "assume" not in text and "the share price is 83.7 times a year's profit" in text
    sides = next(b for b in doc["blocks"] if b["kind"] == "twosides")
    assert sides["claims"] is True          # each point opens with its heading, so all are drawn alike


def test_a_box_with_one_point_without_a_claim_has_none():
    doc = {"cells": {}, "blocks": [{"kind": "twosides", "left": {"title": "a", "points": ["Costs outran income. Expenses grew faster."]}, "right": {"title": "b", "points": ["Sales fell in the year."]}}]}
    assert D.with_sources(doc)["blocks"][0]["claims"] is False
