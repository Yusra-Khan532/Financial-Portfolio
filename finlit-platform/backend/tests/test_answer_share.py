"""The shareholders' share of a consolidated profit (the coordinator, 27 Dec 2026): FinLit's net profit is not always profit before tax less tax, so the
bars go on to it, through the tax and "Minority holders' share and associates", and the label says whose profit it is. Real figures of the Sep 2026
quarter (fixtures/answer_doc/shareholders.json, read from FinLit's own report on 27 Dec 2026)."""
import copy
import json
from pathlib import Path

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F

HELD = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "shareholders.json").read_text())
WHO = {"REDINGTON": ("Redington", False), "GRASIM": ("Grasim Industries", False), "NTPC": ("NTPC", False), "BAJAJFINSV": ("Bajaj Finserv", "nbfc")}
BAR = "Minority holders' share and associates"


def made(sym, fin=None):
    name, lender = WHO[sym]
    return F.results(sym, name, fin or HELD[sym], lender=lender)


def part(doc, kind):
    return next((b for b in doc["blocks"] if b["kind"] == kind), None)


@pytest.mark.parametrize("sym,now,then,moved", [("REDINGTON", 118.81, 37.63, "+\u20b981.4 crore"), ("GRASIM", -1195.63, -883.6, "\u2212\u20b9312 crore"),
                                                ("NTPC", 2240.01, 2098.73, "+\u20b9141 crore"), ("BAJAJFINSV", -3190.62, -2499.17, "\u2212\u20b9692 crore")])
def test_the_bars_reach_the_net_profit_and_the_share_is_its_own(sym, now, then, moved):
    doc = made(sym)
    assert D.validate(doc) == []
    b, cells = part(doc, "bridge"), doc["cells"]
    assert b["title"] == "What moved the net profit" and b["total"]["name"] == "Change in net profit (shareholders' share)"
    assert abs(sum(cells[i["cell"]]["value"] for i in b["items"]) - cells[b["total"]["cell"]]["value"]) <= D.BRIDGE_GAP
    bar = next(i for i in b["items"] if i["name"] == BAR)
    assert cells[bar["cell"]]["display"] == moved and any(i["name"].endswith(" tax") for i in b["items"])          # never folded into the tax
    assert (cells["min.now"]["value"], cells["min.then"]["value"]) == (now, then) and cells["min.now"]["derived"]["inputs"][0] == "np.now"
    assert [r["cells"]["name"]["text"] for r in part(doc, "table")["rows"]].count(BAR) == 1


@pytest.mark.parametrize("sym", list(WHO))
def test_the_label_says_whose_profit_and_the_scope_says_it_once(sym):
    doc = made(sym)
    assert part(doc, "scope")["text"].count("Net profit is the shareholders' share.") == 1
    first = part(doc, "keyfigures")["items"][0]["name"]
    assert first == f"Net {'loss' if sym == 'GRASIM' else 'profit'} (shareholders' share), Sep 2026" and "(shareholders' share)" not in part(doc, "verdict")["text"]


def test_line_one_names_the_share_when_it_is_the_largest_part():
    f = copy.deepcopy(HELD["NTPC"])
    rows = f["quarterly"]["pl"]["rows"]
    for k in rows:                                         # the same quarter twice, but for the associates' part
        if rows[k][-5] is not None:
            rows[k][-1] = rows[k][-5]
    rows["net_profit"][-1] = rows["net_profit"][-5] + 900
    rows["other_income"][-1], rows["finance_costs"][-1] = rows["other_income"][-5] + 40, rows["finance_costs"][-5] + 40          # two small moves that cancel
    line = D.said(part(made("NTPC", f), "verdict")["text"], made("NTPC", f)["cells"])
    assert "inority holders' share and associates added" in line and "\u20b9900 crore" in line


@pytest.mark.parametrize("change", ["small", "alone"])
def test_a_small_gap_or_a_company_s_own_accounts_stay_as_they_were(change):
    f = copy.deepcopy(HELD["NTPC"])
    rows = f["quarterly"]["pl"]["rows"]
    if change == "alone":
        f["meta"]["statement"] = "standalone"
    else:
        rows["net_profit"] = [None if None in (p, t) else round((p - t) * 0.95, 2) for p, t in zip(rows["profit_before_tax"], rows["tax"])]
    doc = made("NTPC", f)
    assert part(doc, "bridge")["title"] == "What moved the profit before tax" and BAR not in D.to_text(doc) and "shareholders' share" not in D.to_text(doc)
