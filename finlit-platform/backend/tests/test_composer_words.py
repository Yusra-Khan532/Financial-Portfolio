"""Our own composer's words for an answer document (ANSWER-PRESENTATION.md 5.4), place by place: the verdict leads with what was asked and
puts the other side in the same breath, a row's "What it means" reads the measure's own move, a two-sides point gives claim, figure and
meaning, and every line is checked before it is offered. Invented companies and figures only."""
import copy

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import answerwords as W
from finlit.ask import composerwords as C

P = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
E = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def fin(rev, op, np_, eps=None):
    rows = {"revenue": rev, "operating_profit": op, "net_profit": np_}
    if eps:
        rows["eps"] = eps
    return {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": P, "periodEnds": E, "rows": rows}}}


# Madhuban Foods: revenue up, profit down (costs took a larger share); Tarang Telecom: a loss that widened on higher revenue;
# Vega Motors: everything up; Kesar Paints: a profit after a loss
MADHUBAN = fin([2000, 2050, 2100, 2150, 2400], [400, 390, 380, 370, 360], [250, 240, 235, 230, 210], [5.0, 4.8, 4.7, 4.6, 4.2])
TARANG = fin([5000, 5100, 5200, 5300, 5600], [1500, 1500, 1520, 1550, 1600], [-1200, -1250, -1300, -1350, -1400])
VEGA = fin([3000, 3100, 3200, 3300, 3600], [450, 460, 470, 480, 560], [300, 305, 310, 320, 380])
KESAR = fin([800, 820, 830, 840, 900], [40, 50, 60, 70, 95], [-20, -10, 5, 10, 30])


def kpi(mid, now, then, page=8):
    doc = {"kind": "Investor presentation", "filed": "2026-10-22", "page": page}
    return [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": now, "valueText": f"{now:.2f}%", "status": "filed", "document": doc},
            {"quarter": "Q2 FY26", "periodEnd": "2025-09-30", "value": then, "valueText": f"{then:.2f}%", "status": "filed", "document": doc}]


BANK_KPIS = [{"id": "casa", "name": "CASA ratio", "definition": "Current and savings account deposits as a share of total deposits.", "unit": "pct"},
             {"id": "nim", "name": "Net interest margin", "definition": "Net interest income as a share of average interest-earning assets.", "unit": "pct"},
             {"id": "gnpa", "name": "Gross NPA", "definition": "Gross non-performing assets as a % of gross advances.", "unit": "pct"},
             {"id": "car", "name": "Capital adequacy ratio (CRAR)", "definition": "Capital as a % of risk-weighted assets.", "unit": "pct"}]
# Indus Coastal Bank: profit up, but bad loans up and the margin narrower
ICB_REG = {"symbol": "INDCOAST", "industry": "Banks", "basicIndustry": "Private Sector Bank", "kpis": BANK_KPIS,
           "company": {"name": "Indus Coastal Bank Ltd", "symbol": "INDCOAST",
                       "kpis": {"nim": kpi("nim", 3.05, 3.40), "gnpa": kpi("gnpa", 2.60, 2.10), "casa": kpi("casa", 41.0, 39.5)}}}
ICB = fin([1800, 1850, 1900, 1950, 2000], [500, 510, 520, 530, 560], [300, 310, 315, 320, 345])


def doc_of(sym, name, f, reg=None, lender=False, q=""):
    d = F.results(sym, name, f, reg, question=q, lender=lender)
    assert d is not None and not D.validate(d), D.validate(d) if d else None
    return d


def block(doc, kind):
    return next(b for b in doc["blocks"] if b["kind"] == kind)


def by_slot(doc, q=""):
    return {r["slot"]: r["text"] for r in C.replies(doc, q)}


def test_a_profit_fall_on_higher_revenue_says_both_in_one_breath():
    doc = doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN)
    v = by_slot(doc)["blocks.0.text"]
    assert v.startswith("Madhuban Foods' net profit fell to {np.now} in the Sep 2026 quarter, from {np.then} a year earlier ({np.chg})"), v
    assert ", even though its revenue rose to {rev.now} from {rev.then} a year earlier." in v


def test_the_measure_asked_leads_the_verdict():
    doc = doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN, q="How are Madhuban Foods' margins?")
    v = by_slot(doc, "How are Madhuban Foods' margins?")["blocks.0.text"]
    assert v.startswith("Madhuban Foods' operating margin narrowed to {opm.now} in the Sep 2026 quarter, from {opm.then}"), v
    assert ", even though its revenue rose" in v
    doc = doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN, q="What were Madhuban Foods' sales?")
    assert by_slot(doc, "What were Madhuban Foods' sales?")["blocks.0.text"].startswith("Madhuban Foods' revenue rose to {rev.now}")


def test_a_wider_loss_is_said_as_a_loss_with_the_stronger_side_beside_it():
    doc = doc_of("TARANG", "Tarang Telecom", TARANG)
    v = by_slot(doc)["blocks.0.text"]
    assert v.startswith("Tarang Telecom made a {np.now} in the Sep 2026 quarter, wider than the {np.then} a year earlier"), v
    assert "even though its revenue rose" in v and "%" not in v


def test_a_profit_after_a_loss_turns():
    doc = doc_of("KESAR", "Kesar Paints", KESAR)
    v = by_slot(doc)["blocks.0.text"]
    assert v.startswith("Kesar Paints turned to a profit of {np.now} in the Sep 2026 quarter, from a {np.then}"), v


def test_a_bank_s_profit_rise_has_its_bad_loans_beside_it_and_up_is_not_stronger_for_bad_loans():
    doc = doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender=True)
    got = by_slot(doc)
    v = got["blocks.0.text"]
    assert v.startswith("Indus Coastal Bank's net profit rose to {np.now} in the Sep 2026 quarter"), v
    assert ", but its " in v and ("Net interest margin narrowed" in v or "net interest margin narrowed" in v or "Gross NPA rose" in v), v
    table = block(doc, "table")
    keys = [r["cells"]["now"]["cell"].split(".")[0] for r in table["rows"]]
    means = {keys[int(s.split(".")[3])]: t for s, t in got.items() if s.endswith(".means.text")}
    assert means["gnpa"] == "A larger share of its loans has stopped being repaid."
    assert means["nim"] == "The bank kept less from each rupee lent after paying for its deposits."
    assert means["casa"] == "A larger share of deposits came from low-cost current and savings accounts."
    sides = block(doc, "twosides")
    left, right = " ".join(sides["left"]["points"]), " ".join(sides["right"]["points"])
    assert "{gnpa.now}" in right and "{gnpa.now}" not in left


def test_a_measure_led_verdict_sets_net_profit_beside_it():
    doc = doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender=True)
    q = "Are bad loans rising at Indus Coastal Bank?"
    v = by_slot(doc, q)["blocks.0.text"]
    assert v.startswith("Indus Coastal Bank's gross NPA rose to {gnpa.now} in the Sep 2026 quarter, from {gnpa.then} a year earlier"), v
    assert v.endswith(", even though its net profit rose to {np.now} from {np.then} a year earlier."), v


def test_a_point_on_a_loss_names_the_company():
    pts = [t for s, t in by_slot(doc_of("KESAR", "Kesar Paints", KESAR)).items() if ".points." in s]
    assert "The company turned to a profit of {np.now} from a {np.then} a year earlier." in pts, pts


def test_a_point_gives_the_claim_its_figure_and_what_it_means():
    doc = doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender=True)
    pts = [t for s, t in by_slot(doc).items() if ".points." in s]
    gn = next(t for t in pts if "{gnpa.now}" in t)
    assert gn == "Gross NPA rose to {gnpa.now} from {gnpa.then} a year earlier: a larger share of its loans has stopped being repaid.", gn


def test_every_reply_is_taken_by_fill_and_the_document_stays_sound():
    for args in (("MADHUBAN", "Madhuban Foods", MADHUBAN), ("TARANG", "Tarang Telecom", TARANG), ("VEGA", "Vega Motors", VEGA),
                 ("KESAR", "Kesar Paints", KESAR), ("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, True)):
        doc = doc_of(*args)
        out, refused = C.compose(doc)
        assert refused == [] and not D.validate(out), (args[0], refused, D.validate(out))
        asked = {r["slot"]: r for r in W.requests(doc)}
        for r in C.replies(doc):
            assert D.words_in(r["text"], doc["cells"]) <= asked[r["slot"]]["limit"]
            assert not D.typed_figure(D.REF.sub(" ", r["text"]))


def test_a_direction_word_against_the_figure_is_never_offered():
    doc = doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN)
    d = C._Doc(doc)
    assert C.agrees("Revenue rose to {rev.now}.", d) and not C.agrees("Revenue fell to {rev.now}.", d)
    assert not C.agrees("Net profit rose to {np.now}.", d)
    assert C.agrees("Less of each rupee of revenue was left after running costs.", d, own="opm")
    assert not C.agrees("More of each rupee of revenue was left after running costs.", d, own="opm")
    tl = C._Doc(doc_of("TARANG", "Tarang Telecom", TARANG))
    assert C.agrees("The net loss widened to {np.now}.", tl) and not C.agrees("The net loss narrowed to {np.now}.", tl)
    assert C.agrees("It made a {np.now}, wider than the {np.then} a year earlier.", tl)
    assert not C.agrees("It made a {np.now}, narrower than the {np.then} a year earlier.", tl)


def test_an_advice_or_judgement_word_is_never_offered(monkeypatch):
    doc = doc_of("VEGA", "Vega Motors", VEGA)
    monkeypatch.setattr(C, "verdict", lambda d, q="": "Vega Motors' net profit rose to {np.now}, a good buy.")
    assert "blocks.0.text" not in by_slot(doc)
    monkeypatch.setattr(C, "verdict", lambda d, q="": "Vega Motors' net profit rose to {np.now} from {np.then} a year earlier.")
    assert "blocks.0.text" in by_slot(doc)


def test_a_typed_figure_or_another_place_s_cell_is_never_offered(monkeypatch):
    doc = doc_of("VEGA", "Vega Motors", VEGA)
    monkeypatch.setattr(C, "means", lambda d, k: "It rose 19 per cent.")
    assert not any(s.endswith(".means.text") for s in by_slot(doc))
    monkeypatch.setattr(C, "means", lambda d, k: "It rose with {np.now}." if k == "rev" else None)
    assert not any(s.endswith(".means.text") for s in by_slot(doc))


def test_no_reply_for_another_type_or_where_the_filler_s_line_is_already_ours():
    doc = doc_of("VEGA", "Vega Motors", VEGA)
    other = copy.deepcopy(doc)
    other["type"] = "comparison"
    assert C.replies(other) == [] and C.replies(None) == []
    for r in C.replies(doc):
        assert r["text"] != next(a["now"] for a in W.requests(doc) if a["slot"] == r["slot"])


@pytest.mark.parametrize("args", [("MADHUBAN", "Madhuban Foods", MADHUBAN), ("TARANG", "Tarang Telecom", TARANG), ("VEGA", "Vega Motors", VEGA)])
def test_the_watch_line_names_the_move_by_its_cell(args):
    doc = doc_of(*args)
    w = [t for s, t in by_slot(doc).items() if s.endswith(".why")]
    assert all(t.startswith("It moved {") and t.endswith("the next quarterly results show whether that move goes on.") for t in w), w
