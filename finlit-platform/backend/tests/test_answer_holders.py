"""Dividends by year, and who owns a company with its pledged shares (ask/answerholders.py), on the demo company's own filed figures."""
import copy
import json
from pathlib import Path

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerholders as H

HELD = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "holders.json").read_text())


def who(**more):
    return {"symbol": "RELIANCE", "name": "Reliance Industries", **copy.deepcopy(HELD), **more}


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("q, key", [
    ("What dividend does ITC pay?", "dividends"), ("How has Coal India's dividend changed over the years?", "dividends"), ("How much of the promoter holding is pledged at Adani Ports?", "holders"),
    ("Who owns Titan?", "holders"), ("Does Vedanta have pledged shares?", "holders"), ("Why did ITC cut its dividend?", None), ("When is TCS's next dividend?", None),
    ("How are dividends taxed?", None), ("Tell me about Titan", None), ("Dividends and promoter holding of ITC", None)])
def test_only_a_question_about_that_and_nothing_else(q, key):
    assert H.asked(q) == key


def test_dividends_by_year_with_the_change_and_the_part_of_the_profit():
    doc = H.dividends(who())
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc) == "Reliance Industries declared dividends of \u20b96.00 a share for FY26, up from \u20b95.50 for FY25. That was 10.1% of its profit for the year."
    assert "The dividend rose every year shown." in text and "0.51% of the price" in text and "+9.1%" in text and "don't promise the next one" in text


def test_the_part_of_the_profit_is_the_years_own_dividend_over_its_own_profit_a_share_on_a_named_basis():
    eps = {"periods": ["FY24", "FY25", "FY26"], "rows": {"eps": [51.45, 51.45, 59.69]}}
    fin = {"meta": {"statement": "consolidated"}, "yearly": {"pl": eps}}
    shown = {r["cells"]["year"]["text"]: r["cells"]["payout"] for r in block(H.dividends(who(fin=fin)), "table")["rows"]}
    doc = H.dividends(who(fin=fin))
    assert doc["cells"][shown["FY25"]["cell"]]["value"] == round(5.5 / 51.45 * 100, 1) and doc["cells"][shown["FY25"]["cell"]]["basis"] == "consolidated"
    assert "the whole group's (consolidated)" in D.to_text(doc) and "It pays out about a tenth of its profit and keeps the rest." in D.to_text(doc)
    wrong = who(fin=fin)                                   # the dividend paid IN the year is the year before's: 5.00 / 51.45
    wrong["ratios"]["history"]["rows"]["dividend_payout"][wrong["ratios"]["history"]["periods"].index("FY25")] = 9.72
    doc = H.dividends(wrong)
    assert D.validate(doc) == [] and next(r for r in block(doc, "table")["rows"] if r["cells"]["year"]["text"] == "FY25")["cells"]["payout"] == {"blank": "not held"}
    bare = who()
    del bare["ratios"]["meta"]
    assert "of its profit" not in D.to_text(H.dividends(bare))          # no basis named: no part is shown


def test_the_yield_names_the_day_of_its_share_price_only_when_both_were_made_together():
    w = who(stock={"meta": {"generatedAt": "2026-12-26T00:43:09+00:00"}, "quote": {"asOf": "2026-12-24T15:59:02+05:30"}})
    w["ratios"]["meta"]["generatedAt"] = "2026-12-26T00:43:09+00:00"
    assert "At the share price of 24 Dec 2026, the last 12 months' dividends" in D.to_text(H.dividends(w))
    w["ratios"]["meta"]["generatedAt"] = "2026-12-20T00:43:09+00:00"
    assert "At its latest share price, the last 12 months' dividends" in D.to_text(H.dividends(w))


def test_a_year_still_running_is_told_apart_and_a_special_dividend_is_named():
    w = who()
    by = w["events"]["dividendsByFY"]
    by["periods"].append("FY27")
    by["dps"].append(2.0)
    by["partial"] = ["FY27"]
    by["dps"][4] = 9.0
    w["events"]["actions"].append({"type": "special_dividend", "forFY": "FY25", "adjustedAmount": 3.5})
    doc = H.dividends(w)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "for FY26, down from \u20b99.00 for FY25" in first(doc) and "For FY27, which has not ended, it has declared \u20b92.00 a share so far." in text
    assert "The figure for FY25 includes a special dividend of \u20b93.50 a share." in text and not any(r["cells"]["year"]["text"] == "FY27" for r in block(doc, "table")["rows"])


def test_a_missing_year_is_no_base_for_a_change_and_no_chart_is_drawn_over_it():
    w = who()
    by = w["events"]["dividendsByFY"]
    del by["periods"][4], by["dps"][4]
    doc = H.dividends(w)
    assert D.validate(doc) == [] and block(doc, "table")["rows"][-1]["cells"]["change"]["blank"] == "none declared the year before" and block(doc, "chart") is None
    assert "a year not shown has no dividend on record" in D.to_text(doc)
    assert H.dividends(who(events={"dividendsByFY": {"periods": ["FY26"], "dps": [1.0]}})) is None and H.dividends(who(events=None)) is None


@pytest.mark.parametrize("pledged, said", [(0.0, "None of those shares are pledged for loans."), (12.34, "They have pledged 12.34% of those shares for loans."), (None, "FinLit doesn't hold how much of that is pledged.")])
def test_a_pledge_is_a_part_of_the_promoters_shares_and_one_not_held_is_said(pledged, said):
    w = who()
    w["insights"]["facts"]["promoter_pledged_pct"] = pledged
    doc = H.holders(w, "How much is pledged?")
    assert D.validate(doc) == [] and first(doc) == f"Reliance Industries' promoters hold 50.44% of its shares, up from 50.01% a year earlier. {said}"
    assert D.to_text(doc).count("not why it changed") == 1


def test_a_company_without_promoters_and_a_filing_without_a_year_before():
    w = who()
    w["insights"]["table"] = [t for t in w["insights"]["table"] if t["key"] != "promoters"]
    doc = H.holders(w)
    assert D.validate(doc) == [] and first(doc).startswith("Reliance Industries has no promoters") and "pledged" not in D.to_text(doc)
    w = who()
    w["insights"]["facts"]["compared_with"] = "Jun 2026"
    doc = H.holders(w)
    assert D.validate(doc) == [] and "a year earlier" not in D.to_text(doc) and len(block(doc, "table")["columns"]) == 2
    assert H.holders(who(insights=None)) is None


def _pays(payout, eps, np, question=""):
    years = ["FY22", "FY23", "FY24", "FY25"]
    return H.dividends({"symbol": "ACME", "name": "Acme", "events": {"dividendsByFY": {"periods": years, "dps": [10.0, 12.0, 9.0, 15.0]}},
                        "ratios": {"meta": {"statement": "consolidated"}, "latest": {"dividend_yield": {"value": 4.91, "period": "TTM"}}, "history": {"periods": years, "rows": {"dividend_payout": payout}}},
                        "fin": {"meta": {"statement": "consolidated"}, "yearly": {"pl": {"periods": years, "rows": {"eps": eps, "net_profit": np}}}}}, question)


def test_a_payout_not_held_is_worked_out_only_where_the_shares_are_the_same():
    def col(doc):
        t = next(b for b in doc["blocks"] if b["kind"] == "table")
        return [D.said("{" + r["cells"]["payout"]["cell"] + "}", doc["cells"]) if "cell" in r["cells"].get("payout", {}) else None for r in t["rows"]]
    doc = _pays([None, None, None, 75.0], [20.0, 20.0, 18.0, 20.0], [200.0, 200.0, 180.0, 200.0])
    assert D.validate(doc) == [] and col(doc) == ["50.0%", "60.0%", "50.0%", "75.0%"] and doc["cells"]["p.fy22"]["derived"]["inputs"] == ["d.fy22", "e.fy22"]
    split = _pays([None, None, None, 75.0], [200.0, 200.0, 180.0, 20.0], [200.0, 200.0, 180.0, 200.0])          # ten times the shares since: nothing worked out
    assert D.validate(split) == [] and not any(c["key"] == "payout" for b in split["blocks"] if b["kind"] == "table" for c in b["columns"])          # and no near-empty column
    assert "75.0% of its profit" in D.to_text(split).split("\n\n")[0]


def test_is_it_a_good_dividend_share_gets_what_decides_it_and_no_verdict_on_it():
    doc = _pays([50.0, 60.0, 50.0, 75.0], [20.0, 20.0, 18.0, 20.0], [200.0] * 4, "Acme achha dividend stock hai?")
    assert D.validate(doc) == [] and D.to_text(doc).split("\n\n")[0] == ("What decides it for Acme's dividend: it declared one for every year from FY22 to FY25, the last 12 months' came to 4.91% of the price, "
                                                                        "FY25's took 75.0% of the year's profit, and it was cut once.")
    assert "This is not advice" in D.to_text(doc)
