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


def test_the_filler_s_net_profit_verdict_stands_when_no_other_measure_is_asked():
    for args in (("MADHUBAN", "Madhuban Foods", MADHUBAN), ("TARANG", "Tarang Telecom", TARANG), ("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, "bank")):
        doc = doc_of(*args)
        assert "blocks.0.text" not in by_slot(doc) and "blocks.0.text" not in by_slot(doc, f"How did {args[1]} do?")


def test_the_measure_asked_leads_the_verdict_with_the_other_side_in_the_same_breath():
    q = "How are Madhuban Foods' margins?"
    v = by_slot(doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN, q=q), q)["blocks.0.text"]
    assert v == ("Madhuban Foods' operating margin narrowed to {opm.now} in the Sep 2026 quarter, from {opm.then} a year earlier, "
                 "even though its revenue rose {rev.by} to {rev.now}."), v
    q = "What were Madhuban Foods' sales?"
    v = by_slot(doc_of("MADHUBAN", "Madhuban Foods", MADHUBAN, q=q), q)["blocks.0.text"]
    assert v.startswith("Madhuban Foods' revenue rose {rev.by} to {rev.now} in the Sep 2026 quarter, from {rev.then} a year earlier, but its"), v


def test_a_bank_measure_asked_leads_with_net_profit_beside_it():
    q = "Are bad loans rising at Indus Coastal Bank?"
    v = by_slot(doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender="bank", q=q), q)["blocks.0.text"]
    assert v == ("Indus Coastal Bank's gross NPA rose {gnpa.by} to {gnpa.now} in the Sep 2026 quarter, from {gnpa.then} a year earlier, "
                 "even though its net profit rose {np.by} to {np.now}."), v


def test_a_bank_measure_s_meaning_reads_its_own_move_and_up_is_not_stronger_for_bad_loans():
    doc = doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender="bank")
    got = by_slot(doc)
    table = block(doc, "table")
    keys = [r["cells"]["now"]["cell"].split(".")[0] for r in table["rows"]]
    means = {keys[int(s.split(".")[3])]: t for s, t in got.items() if s.endswith(".means.text")}
    assert means["gnpa"] == "A larger share of its loans has stopped being repaid."
    assert means["nim"] == "The bank kept less from each rupee lent after paying for its deposits."
    assert means["casa"] == "A larger share of deposits came from low-cost current and savings accounts."
    assert "np" not in means and "rev" not in means                     # the filler's lines stand for the money rows


def test_the_filler_s_finding_on_a_bank_measure_is_said_with_its_figures_and_meaning():
    doc = doc_of("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, lender="bank")
    pts = [t for s, t in by_slot(doc).items() if ".points." in s]
    assert "Gross NPA rose {gnpa.by} to {gnpa.now}, while interest earned rose {rev.by}: a larger share of its loans has stopped being repaid." in pts, pts
    assert ("Net interest margin narrowed {nim.by} to {nim.now}, while interest earned rose {rev.by}: the bank kept less from each rupee lent "
            "after paying for its deposits.") in pts, pts
    assert not any("Profit rose on both counts" in t or t.startswith("Profit") for t in pts)       # a money finding keeps the filler's words


def test_every_reply_is_taken_by_fill_and_the_document_stays_sound():
    for args in (("MADHUBAN", "Madhuban Foods", MADHUBAN), ("TARANG", "Tarang Telecom", TARANG), ("VEGA", "Vega Motors", VEGA),
                 ("KESAR", "Kesar Paints", KESAR), ("INDCOAST", "Indus Coastal Bank", ICB, ICB_REG, "bank")):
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
