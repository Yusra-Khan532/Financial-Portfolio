"""How a material's price reaches one company's margin (ask/answerpass.py; CMD-16, 28 Dec 2026). The company's figures are made up, the reports'
sentences are written here in the reports' shape."""
import copy

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerpass as P
from finlit.ask import answersend as S

Q = "How do aluminium prices on the LME feed through to Hindalco's margins?"
ENDS = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


@pytest.mark.parametrize("q,key", [(Q, "aluminium"), ("How do gold prices affect Titan's margins?", "gold"), ("Do crude oil prices hurt Asian Paints' profit?", "crude"),
                                   ("How does the price of palm oil reach Hindustan Unilever's margin?", "palm"), ("How do raw material prices impact Pidilite's margins?", "raw"),
                                   ("How do higher jet fuel prices hit IndiGo's profits?", "fuel"), ("How do iron ore prices pass through to Tata Steel's margin?", "iron")])
def test_the_material_and_the_margin_are_both_asked(q, key):
    assert P.asked(q)[0] == key


@pytest.mark.parametrize("q", ["What is the aluminium price today?", "How has Hindalco's operating margin moved?", "How does Titan's share price affect its margins?", "Will aluminium prices rise and help Hindalco's margin?",
                               "Should I buy Hindalco as copper prices affect its margins?", "How do commodity futures on MCX work, and what are the margins?", "Why did Hindalco's profit rise?", "", "How does Titan price its gold jewellery?"])
def test_near_questions_are_not_taken(q):
    assert P.asked(q) is None


def said(text, title="Questions people ask", **k):
    return {"text": text, "section": "faq", "title": title, "quarters": [], "report": "Non-Ferrous Metals", "date": "2026-12-21", "link": "/learn/sectors/metals-mining/non-ferrous-metals?view=full", **k}


def company(facts=(), more=False, **k):
    rows = {"revenue": [100.0, 102.0, 105.0, 110.0, 120.0], "operating_profit": [10.0, 11.0, 12.0, 13.0, 15.0], "net_profit": [5.0, 5.5, 6.0, 6.5, 8.0]}
    q = {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "periodEnds": ENDS, "rows": rows}
    y = {"periods": ["FY24", "FY25", "FY26"], "periodEnds": ["2024-03-31", "2025-03-31", "2026-03-31"], "rows": {"revenue": [300.0, 350.0, 400.0], "operating_profit": [30.0, 38.0, 45.0], "net_profit": [12.0, 16.0, 20.0]}}
    many = {k2: [round(v * 100, 1) for v in vs] for k2, vs in rows.items()}
    q["rows"], y["rows"] = many, {k2: [round(v * 100, 1) for v in vs] for k2, vs in y["rows"].items()}
    return {"symbol": "HINDALCO", "name": "Hindalco Industries", "short": "Hindalco", "lender": None, "more": more, "peers": None, "next": None,
            "fin": {"meta": {"statement": "consolidated"}, "quarterly": {"pl": q}, "yearly": {"pl": y, "bs": {}}},
            "words": {"does": None, "said": [], "beside": [], "facts": [said(t) for t in facts]}, **k}


FACTS = ("How do aluminium prices on the LME feed through to Hindalco's margins?Less directly than at a pure smelter.",
         "Much of Hindalco's revenue comes from a conversion business abroad, so the metal price passes through revenue without all of it becoming margin.",
         "Hindalco's shipments of aluminium rose to 345 kt from 341 kt.")
MACRO = {"series": {"aluminium_m": {"freq": "M", "points": [["2025-11-30", 2650.0], ["2026-10-31", 2870.0], ["2026-11-30", 2890.0]]},
                    "brent_d": {"freq": "D", "points": [["2025-12-22", 61.4], ["2026-12-22", 70.25]]}}}


def first(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def test_line_one_is_the_mechanism_and_the_newest_margin():
    doc = S._sent(P.tell(company(FACTS), Q, MACRO, {"held": True, "share": 61.2, "segment": "Aluminium upstream", "label": "Sep 2026 quarter"}), "x")
    assert D.validate(doc) == []
    assert first(doc) == "At Hindalco, the metal price passes through revenue without all of it becoming margin. Its operating margin was 12.5% in the Sep 2026 quarter, against 10.0% a year earlier."
    text = D.to_text(doc)
    assert "Aluminium was at 2,890 US dollars a tonne in Nov 2026" in text and "against 2,650 in Nov 2025" in text and "61.2%" in text and "Aluminium upstream" in text
    assert "feed through" not in text and "345" not in text          # the reader's question is not repeated; a volume says nothing of a price
    assert "World Bank" in text and "FinLit Learn: Non-Ferrous Metals" in text
    assert not any(w in text.lower() for w in ("will rise", "will fall", "expect", "because"))


def test_no_sentence_of_a_report_is_told_twice():
    words = company(FACTS)
    words["words"]["beside"] = [said("The metal price passes through revenue at Hindalco, whose conversion business abroad earns a margin of its own on aluminium prices, so margin stays thinner.", "How companies here make money")]
    text = D.to_text(P.tell(words, Q, MACRO))
    assert text.count("passes through revenue without all of it becoming margin.") == 2          # line one, and the whole sentence under it


@pytest.mark.parametrize("macro,says", [(None, "couldn't read the price of aluminium just now"), ({"series": {}}, "couldn't read the price of aluminium just now")])
def test_a_price_not_read_is_said_to_be_not_read(macro, says):
    doc = P.tell(company(FACTS), Q, macro)
    assert D.validate(S._sent(doc, "x")) == [] and says in D.to_text(doc)


def test_a_price_not_held_is_said_and_a_way_not_told_is_not_made_up():
    doc = S._sent(P.tell(company(), "How do zinc prices affect Hindalco's margin?", MACRO), "x")
    assert doc and first(doc).startswith("FinLit's reports don't say how the price of zinc reaches Hindalco's margin. Its operating margin was 12.5%")
    assert "FinLit doesn't hold a price for zinc" in D.to_text(doc) and "2,890" not in D.to_text(doc)
    assert "give no reason for the newest quarter's margin" in D.to_text(doc)
    assert "give no reason" not in D.to_text(P.tell(company(more=True), "How do zinc prices affect Hindalco's margin?", MACRO))          # its plan closes the parts that might


def test_a_daily_price_has_its_day():
    text = D.to_text(P.tell(company(), "How do crude oil prices affect Hindalco's margin?", MACRO))
    assert "Crude oil was at 70.25 US dollars a barrel on 22 Dec 2026" in text and "against 61.4 on 22 Dec 2025" in text


def test_none_without_a_margin():
    assert P.tell(company(lender="bank"), Q, MACRO) is None and P.tell(company(), "What is Hindalco's margin?", MACRO) is None
    assert P.tell({**company(), "fin": None}, Q, MACRO) is None


def test_the_documents_given_are_not_changed():
    c = company(FACTS)
    was = copy.deepcopy(c)
    P.tell(c, Q, MACRO)
    assert c == was
