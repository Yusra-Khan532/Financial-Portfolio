"""The growth a price counts on, sales growth and margin beside the peers (ask/answerpeers.py), and the ratios, yield and interest cover asked for by
name. Every company and figure here is made up."""
import copy
import json
from pathlib import Path

import pytest
from test_answer_about import who as real
from test_answer_fill import block
from test_answer_value import first, who

from finlit.ask import answerdoc as D
from finlit.ask import answermeasure, answerpeers, answersend, answervalue
from finlit.ask import answerpeers as P
from finlit.ask.answercalc import dcf_value

BANK = {q["id"]: q["question"] for q in json.loads((Path(__file__).resolve().parents[1] / "finlit" / "ask" / "qbank.json").read_text())["questions"]}


def firm(flows=(40.0, 60.0, 50.0, 80.0, 100.0), **more):
    years = ["FY22", "FY23", "FY24", "FY25", "FY26"]
    return {"symbol": "ALPHAPNT", "name": "Alpha Paints", "lender": False, "ratios": {"meta": {"generatedAt": "2026-12-26T01:00:00+00:00"}, "latest": {"market_cap": {"value": 2900.0}, "profit_cagr_5y": {"value": 14.2}}},
            "fin": {"meta": {"statement": "consolidated"}, "yearly": {"cf": {"periods": years, "rows": {"free_cash_flow": list(flows)}}, "bs": {"periods": years, "rows": {"borrowings": [0, 0, 0, 0, 200.0], "cash": [0, 0, 0, 0, 100.0]}}}}, **more}


def test_which_questions_it_answers():
    assert P.asked(BANK["COM-22"]) == "priced" and P.asked(BANK["COM-36"]) == "gaining"
    assert P.asked("What growth is priced into TCS?") == "priced" and P.asked("Do a reverse DCF for ITC") == "priced" and P.asked("Is Titan losing market share to its rivals?") == "gaining"
    for q in ("How has Titan's revenue growth changed?", "What is the share price of ITC?", BANK["COM-23"], BANK["COM-05"], "How does ITC compare with its peers?", "Who gained from the share buyback?"):
        assert P.asked(q) is None, q


def test_the_growth_in_the_price_redoes_the_sum():
    doc = P.priced(firm())
    text, cells = D.to_text(doc), doc["cells"]
    assert D.validate(doc) == [] and cells["whole"]["value"] == 3000.0
    assert dcf_value(100.0, cells["g"]["value"], 12, 5) == pytest.approx(3000.0, rel=0.005)          # the growth shown brings back the price
    assert first(doc) == f"At today's price, Alpha Paints would need its free cash flow to grow about {cells['g']['display']} a year for 10 years. That is for a return of 12% a year, with growth of 5% after that."
    assert "Its net profit grew 14.2% a year over the last five years." in text and "swung" in text and "isn't one" in text
    assert cells["if.0"]["value"] > cells["g"]["value"] > cells["if.1"]["value"] and cells["if.3"]["value"] > cells["g"]["value"]


def test_the_sum_that_cannot_be_done_is_said_and_a_lender_has_none():
    doc = P.priced(firm(flows=(10.0, 20.0, 30.0, -5.0, -40.0)))
    assert D.validate(doc) == [] and "can't be done" in first(doc) and "below zero in FY26" in first(doc) and "g" not in doc["cells"]
    assert P.priced(firm(lender="bank")) is None and P.priced(firm(ratios={})) is None and P.priced(firm(fin=None)) is None
    assert P.implied(1e9, 1.0) is None and P.implied(100.0, 0) is None


def test_sales_growth_beside_the_peers_is_never_called_a_market_share():
    doc = P.gaining(who())
    assert D.validate(doc) == [] and first(doc).startswith("Alpha Paints' sales have grown faster than most of its peers. They grew") and "11.0% a year over five years, faster than three of the four listed peers" in first(doc)
    assert "It is not a market share" in block(doc, "scope")["text"] and "answers this as" in block(doc, "scope")["text"] and doc["links"]["Beta Paints"] == "/stocks/BETAPNT"
    up, down = who(), who()
    up["peers"]["figures"]["ALPHAPNT"]["sales_cagr"], down["peers"]["figures"]["ALPHAPNT"]["sales_cagr"] = 25.0, 2.0
    assert "faster than most of its peers" in first(P.gaining(up)) and "faster than all four" in first(P.gaining(up))
    assert "slower than most of its peers" in first(P.gaining(down)) and "slower than all four" in first(P.gaining(down))
    assert block(doc, "chart")["title"] == "Alpha Paints' sales growth is above the middle of its peers"
    assert [c["key"] for c in block(doc, "table")["columns"]] == ["name", "g"]          # no market value is held for any of them: no blank column
    near = who()
    near["peers"]["figures"]["ALPHAPNT"].update(sales_cagr=9.6, market_cap=5000.0)
    assert "at about the same pace as the middle of its peers" in first(P.gaining(near)) and "level with" in block(P.gaining(near), "chart")["title"] and "cap" in [c["key"] for c in block(P.gaining(near), "table")["columns"]]
    assert P.gaining(who(peers=None)) is None


def ratios(v, year="FY26"):
    return {"latest": {"opm": {"value": v, "period": year}, "npm": {"value": v / 2, "period": year}}}


NEAR = {"BETAPNT": ("Beta Paints", ratios(7.0)), "GAMMAPNT": ("Gamma Coatings", ratios(12.0)), "DELTAPNT": ("Delta Colours", ratios(20.0, "FY25")), "EPSPNT": ("Epsilon Paints", None)}


def books():
    """The shape the site serves, every line of it invented: Rs crore, sales and margin growing evenly."""
    fin = copy.deepcopy(real("TITAN")["fin"])
    fin["meta"]["symbol"] = "ALPHAPNT"
    for part in (fin["yearly"], fin["quarterly"]):
        for name, table in part.items():
            if not isinstance(table, dict) or "rows" not in table:
                continue
            size, n = (1000.0 if part is fin["yearly"] else 400.0), max(len(v) for v in table["rows"].values())
            for i in range(n) if name == "pl" else ():
                rev, op = size * (1 + 0.1 * i), 0.095 - 0.003 * (n - 1 - i)          # the margin widens a little every period, to 9.5%
                line = {"revenue": 1.0, "other_income": 0.01, "total_income": 1.01, "expenses": 1 - op, "operating_profit": op, "finance_costs": 0.005, "depreciation": 0.02, "profit_before_tax": op - 0.015,
                        "tax": (op - 0.015) / 4, "net_profit": (op - 0.015) * 3 / 4, "eps": op / 10}
                for k, vals in table["rows"].items():
                    vals[i] = round(rev * line[k], 2) if k in line else None
            if name != "pl":
                table["rows"] = {k: [None] * len(v) for k, v in table["rows"].items()}
    return fin


def margin(near=None):
    """A made-up company's lines beside made-up peers."""
    return answermeasure.measure([{"symbol": "ALPHAPNT", "name": "Alpha Paints", "short": "Alpha Paints", "lender": False, "words": None, "fin": books(), "ratios": ratios(9.5), "near": near or NEAR}], "How does Alpha Paints' operating margin compare with its peers?")


def named():
    asked = who()
    asked["ratios"]["latest"].update(ev_ebitda={"value": 31.26, "period": "TTM"}, ps={"value": 4.95, "period": "As of 24 Dec 2026"})
    return asked


def test_a_margin_asked_against_the_peers_gives_theirs_on_one_year():
    doc = margin()
    assert D.validate(doc) == [] and first(doc).startswith("Alpha Paints' operating margin was 9.5% in FY26, above one of the two peers FinLit holds it for: theirs were 7.0% and 12.0%.")
    assert [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]] == ["Gamma Coatings", "Alpha Paints", "Beta Paints"]          # another year's figure is not set beside these
    alone = margin({"BETAPNT": NEAR["BETAPNT"]})
    assert "against 7.0% at Beta Paints, the one peer" in first(alone)


def test_the_ratios_named_in_the_question_stand_in_line_one():
    asked = named()
    doc = answervalue.value(asked, BANK["COM-20"])
    assert D.validate(doc) == [] and first(doc) == "Alpha Paints trades at a P/E of 52.0 times, an EV/EBITDA of 31.3 times and a price-to-sales ratio of 4.95 times. That P/E is above all four peers that have one."
    assert [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]] == ["P/E", "EV/EBITDA", "Price to sales"]
    del asked["ratios"]["latest"]["ps"]
    assert "FinLit doesn't hold Price to sales for Alpha Paints" in D.to_text(answervalue.value(asked, BANK["COM-20"]))


def test_asked_against_its_own_past_the_past_stands_first():
    past = {"FY22": 90.0, "FY23": 85.0, "FY25": 58.0, "FY26": 60.0}
    assert first(answervalue.value(who(past), BANK["COM-21"])).startswith("Alpha Paints trades at 52.0 times its yearly profit, against 72.5 times in the middle of its past year ends. That is below its own range")
    assert "above all four peers" in first(answervalue.value(who(past), "Is Alpha Paints expensive compared with its own history and its peers?"))


async def test_both_questions_reach_their_builder_on_a_company_s_page(monkeypatch):
    async def named(gw, q, limit=2):
        return []

    async def listed(gw):
        return {}, {"ALPHAPNT": "Alpha Paints"}

    async def one(gw, sym, pool, **k):
        return {**firm(), "peers": who()["peers"]}

    async def names(gw, syms):
        return {s: (s, who()["names"].get(s, "Alpha Paints")) for s in syms}
    monkeypatch.setattr(answersend.companies, "named_in", named)
    monkeypatch.setattr(answersend.companies, "load", listed)
    monkeypatch.setattr(answersend.companies, "names_of", names)
    monkeypatch.setattr(answersend, "_company", one)
    priced = await answersend.build(None, BANK["COM-22"], "ALPHAPNT", tier="all")
    assert priced["type"] == "howto" and priced["subject"]["id"] == "ALPHAPNT"
    gaining = await answersend.build(None, BANK["COM-36"], "alphapnt", tier="all")
    assert gaining["type"] == "measure" and gaining["subject"]["name"] == "Alpha Paints"
    assert answerpeers.asked(BANK["COM-36"]) == "gaining" and (await answersend.build(None, BANK["COM-22"], None, tier="all"))["subject"]["kind"] == "concept"          # off a page: the made-up example
