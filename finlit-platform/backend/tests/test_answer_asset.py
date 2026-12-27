"""A lender's bad loans over its last quarters (ask/answerasset.py), on figures made up for the test."""
import pytest

from finlit.ask import answerasset as X
from finlit.ask import answerdoc as D
from finlit.ask import answerlenders as L
from finlit.ask import answerreport as R

ENDS = (("Q2 FY26", "2025-09-30", "2026-10-20"), ("Q3 FY26", "2025-12-31", "2026-01-20"), ("Q4 FY26", "2026-03-31", "2026-04-20"), ("Q1 FY27", "2026-06-30", "2026-07-20"), ("Q2 FY27", "2026-09-30", "2026-10-20"))
ASK = "Explain Cedar Finance's asset quality over the last five quarters in plain language."


def cells(values, basis="standalone", reason="not_read"):
    out = []
    for (q, end, filed), v in zip(ENDS, values, strict=True):
        paper = {"kind": "Results filing", "title": f"Results filing, {q}", "filed": filed, "page": 9, "link": f"https://example.com/{q[:2]}{q[-2:]}-{filed}.pdf"}
        c = {"quarter": q, "periodEnd": end, "basis": basis, "document": paper}
        out.append({**c, "value": v, "valueText": f"{v}%", "status": "filed"} if v is not None else {**c, "value": None, "status": "blank", "reason": reason})
    return out[::-1]


def who(gross, net=None, car=None, **more):
    kpis = {"gnpa": cells(gross), **({"nnpa": cells(net)} if net else {}), **({"car": cells(car)} if car else {})}
    return {"symbol": "CEDAR", "name": "Cedar Finance", "lender": "nbfc", "fin": None, "registry": {"symbol": "CEDAR", "company": {"symbol": "CEDAR", "kpis": kpis}}, **more}


def first(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def test_the_year_and_the_newest_quarter_s_turn_stand_in_line_one():
    doc = R.company(who((1.6, 1.5, 1.3, 1.2, 1.4), (0.8, 0.6, None, 0.5, 0.55), (21.0, 21.5, None, 20.9, 20.3)), ASK)
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc) == ("Cedar Finance's gross bad loans fell to 1.40% of its loans in Sep 2026, from 1.60% a year earlier, though they rose from 1.20% in Jun 2026. "
                          "Net bad loans, after the money already set aside, were 0.55%, against 0.80%.")
    assert "| Mar 2026 | 1.30% | not read | not read |" in text and "FinLit couldn't read these in the filing: net bad loans for Mar 2026, capital ratio for Mar 2026." in text
    assert "Sep 2025's figures are as printed beside Sep 2026 in the filing of 20 Oct 2026." in text and "Cedar Finance itself, without its subsidiaries" in text
    assert "Results filing, Q4 FY26" in text                          # the filing whose line was not read is linked too


@pytest.mark.parametrize("gross, says", [((1.6, 1.5, 1.4, 1.3, 1.2), "fell to 1.20% of its loans in Sep 2026, from 1.60% a year earlier."),
                                         ((1.2, 1.5, 1.4, 1.3, 1.2), "stayed at 1.20% of its loans in Sep 2026, the same as a year earlier, though they fell from 1.30% in Jun 2026."),
                                         ((1.0, 1.5, 1.4, 1.2, 1.2), "rose to 1.20% of its loans in Sep 2026, from 1.00% a year earlier, and were level with Jun 2026."),
                                         ((None, 1.5, 1.4, 1.3, 1.2), "were 1.20% of its loans in Sep 2026, against 1.30% in Jun 2026.")])
def test_each_way_it_can_go(gross, says):
    doc = X.loans(who(gross))
    assert D.validate(doc) == [] and first(doc).endswith(says), first(doc)


def test_a_line_the_filing_seems_not_to_hold_is_said_as_not_found_never_as_not_printed():
    w = who((1.6, 1.5, 1.3, 1.2, 1.4))
    w["registry"]["company"]["kpis"]["nnpa"] = cells((0.8, 0.6, None, 0.5, 0.55), reason="not_printed")
    text = D.to_text(X.loans(w))
    assert "| Mar 2026 | 1.30% | not found |" in text and "FinLit didn't find these in the filing: net bad loans for Mar 2026." in text and "not printed" not in text


def test_no_answer_on_too_little_two_bases_or_an_older_quarter_than_the_results():
    assert X.loans(who((None, None, None, 1.2, 1.4))) is None and X.loans({**who((1.6, 1.5, 1.3, 1.2, 1.4)), "lender": False}) is None
    w = who((1.6, 1.5, 1.3, 1.2, 1.4))
    for c in w["registry"]["company"]["kpis"]["gnpa"][1:]:
        c["basis"] = "consolidated"
    assert X.loans(w) is None                                         # one quarter of the bank alone beside four of the group
    from test_answer_fill import FIVE
    late = who((1.6, 1.5, 1.3, 1.2, 1.4), fin=FIVE["BAJFINANCE"])
    late["registry"]["company"]["kpis"]["gnpa"] = late["registry"]["company"]["kpis"]["gnpa"][1:]
    assert X.loans(late) is None


def test_the_list_read_by_eye_keeps_blanks_and_never_a_figure_off_the_list(monkeypatch):
    monkeypatch.setattr(L, "_read", lambda: {"CEDAR": {"gnpa": ["Q2 FY27", "Q1 FY27"]}})
    reg = who((1.6, None, 1.3, 1.2, 1.4), (0.8, 0.6, 0.5, 0.5, 0.55))["registry"]
    kept = L.checked("CEDAR", reg)["company"]["kpis"]
    assert list(kept) == ["gnpa"] and [c["value"] for c in kept["gnpa"]] == [1.4, 1.2, None]
    monkeypatch.setattr(L, "_read", lambda: {"CEDAR": {"gnpa": ["Q3 FY26"]}})
    assert L.checked("CEDAR", reg) is None


def test_a_figure_not_found_is_told_so_under_the_registry_s_new_word_and_its_old_one():
    for word in ("not_found", "not_printed"):
        reg = who((1.6, 1.5, 1.4, 1.3, 1.2), (0.8, 0.6, 0.6, 0.5, 0.5))
        reg["registry"]["company"]["kpis"]["nnpa"] = cells((0.8, 0.6, None, 0.5, 0.5), reason=word)
        text = D.to_text(R.company(reg, ASK))
        assert "| not found |" in text and "FinLit didn't find these in the filing: net bad loans for Mar 2026." in text


def test_a_bad_loan_is_told_by_the_rule_with_its_glossary_page():
    doc = R.company(who((1.6, 1.5, 1.4, 1.3, 1.2)), ASK)
    text = D.to_text(doc)
    assert "more than 90 days overdue" in text and "stage three loans" in text and "payments have stopped" not in text
    assert any(s.get("link") == "/glossary#non-performing-asset-npa" for s in doc["blocks"][-2]["items"])


def test_why_bad_loans_moved_is_told_only_where_a_report_says_it():
    line = {"text": "Cedar Finance's gross bad loans fell after it wrote off old loans.", "section": "cos", "title": "Company snapshots", "quarters": ["Jul\u2013Sep 2026"], "report": "Lenders", "date": "2026-12-20",
            "link": "/learn/sectors/lenders?view=full"}
    held = R.company(who((1.6, 1.5, 1.4, 1.3, 1.2), words={"said": [line]}), ASK)
    assert D.validate(held) == [] and "wrote off old loans" in D.to_text(held) and "No report FinLit holds says why" not in D.to_text(held)
    for other in ({**line, "text": "Cedar Finance's gross bad loans were lower."}, {**line, "quarters": ["Jul\u2013Sep 2025"]}):          # the figure alone, or an older quarter's reason
        assert "No report FinLit holds says why they moved." in D.to_text(R.company(who((1.6, 1.5, 1.4, 1.3, 1.2), words={"said": [other]}), ASK))


def test_a_reason_for_a_rise_never_stands_beside_a_fall():
    line = {"text": "Cedar Finance's gross bad loans rose after a new rule on overdue loans.", "section": "cos", "title": "Company snapshots", "quarters": ["Jul\u2013Sep 2026"], "report": "Lenders", "date": "2026-12-20",
            "link": "/learn/sectors/lenders?view=full"}
    said = D.to_text(R.company(who((1.6, 1.5, 1.4, 1.3, 1.2), words={"said": [line]}), ASK))
    assert "new rule" not in said and "No report FinLit holds says why they moved." in said
    assert "new rule" in D.to_text(R.company(who((1.2, 1.3, 1.4, 1.5, 1.6), words={"said": [line]}), ASK))
