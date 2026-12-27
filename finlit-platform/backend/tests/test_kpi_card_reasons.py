"""A KPI with no filed value says why (B3, 22 Dec 2026; UPGRADE-PLAN §2 "a missing value shows its reason, never 0.00" and §3.2 "never a dead
end", #866, on #868's registry rows). The KPI card gave nothing when the KPI asked had no filed value, so the question fell to the written answer
with no reason. Now:
- a settled reason (the results are not due yet, FinLit keeps no document for the quarter, the KPI is printed in a document FinLit does not keep,
  the documents read do not print it, the KPI does not apply to the company) is said plainly on the card, in the registry's own words;
- a reason the written answer can still do better on (the document is kept but not read yet; the required line is in the filing but could not be
  read by rules) gives no card, so the answer reads the document itself;
- two KPIs, one filed and one not: the filed figures and the other's reason, never a half answer without the gap named.
Never a figure that is not filed, never 0.00."""
from __future__ import annotations

import pytest

from finlit.ask import kpicards as KC
from finlit.kpireg import registry as R


def _filed(q, v, text, label, page=12, filed="2026-10-18"):
    return {"quarter": q, "status": "filed", "value": v, "valueText": text, "label": label,
            "document": {"kind": R.RESULTS, "filed": filed, "page": page, "link": "https://x/d.pdf"}, "quote": None}


def _blank(q, reason, why, status="not_filed"):
    return {"quarter": q, "status": status, "value": None, "reason": reason, "why": why}


def _block(**kpis):
    return {"symbol": "ZZABANK", "industry": "Banks", "kpis": R.public(R.find("banks")[0])["kpis"],
            "company": {"symbol": "ZZABANK", "name": "ZZ A Bank", "kpis": kpis}}


CASA_WHY = ("CASA ratio is printed in the investor presentation or call transcript; FinLit keeps only the results filing of ZZ A Bank for Q2 FY27. "
            "CASA is not in the bank results format; banks print it in the investor presentation or press release, and some smaller banks print it "
            "in neither.")


@pytest.mark.parametrize("reason, why", [
    ("not_kept", CASA_WHY),
    ("no_document", "FinLit keeps no results filing, investor presentation or call transcript of ZZ A Bank for Q2 FY27."),
    ("due", "ZZ A Bank's results for Q3 FY27 are due by 14 Feb 2027; not filed yet."),
    ("not_printed", "Not printed in the investor presentation of 18 Oct 2026. Some smaller banks print it in neither."),
    ("not_found", "FinLit hasn't found this figure in the investor presentation of 18 Oct 2026; it may be printed there in a form FinLit doesn't "
                  "read yet. Some smaller banks print it in neither.")])
def test_a_settled_reason_is_said_on_the_card_in_the_registry_words(reason, why):
    c = KC.card(_block(casa=[_blank("Q2 FY27", reason, why), _blank("Q1 FY27", "no_document", "older quarter")]), ["casa"])
    lines = c["text"].splitlines()
    assert lines[0] == "ZZ A Bank (ZZABANK), Banks: what the company's filings hold for what was asked (FinLit KPI registry):"
    assert lines[1] == f"- CASA ratio, Q2 FY27: no filed value. {why} [FinLit KPI registry]"
    assert "0.00" not in c["text"] and "%" not in c["text"]                                          # never a figure that is not filed
    assert c["kind"] == "kpi" and c["pages"] == [{"to": "/stocks/ZZABANK", "label": "ZZABANK company report"}]


def test_a_kpi_that_does_not_apply_says_so():
    why = "Liquidity coverage ratio is reported by non banking financial company (nbfc) companies; ZZ A Bank is a private sector bank company."
    c = KC.card(_block(casa=[_blank("Q2 FY27", "not_applicable", why, status="not_applicable")]), ["casa"])
    assert c["text"].splitlines()[1] == f"- CASA ratio: {why} [FinLit KPI registry]"


@pytest.mark.parametrize("cell", [
    _blank("Q2 FY27", "not_read", "The investor presentation of 18 Oct 2026 is kept but not read for its KPIs yet."),
    {**_blank("Q2 FY27", "not_found", "FinLit hasn't read this figure from the results filing of 18 Oct 2026 yet. The filing's format requires "
                                       "this line, so the filing should hold it."), "required": True}])
def test_a_reason_the_written_answer_can_still_beat_gives_no_card(cell):
    assert KC.card(_block(casa=[cell]), ["casa"]) is None


def test_two_kpis_one_filed_one_not_names_the_gap():
    c = KC.card(_block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")], casa=[_blank("Q2 FY27", "not_kept", CASA_WHY)]), ["gnpa", "casa"])
    lines = c["text"].splitlines()
    assert lines[0] == "ZZ A Bank (ZZABANK), Banks: the company's own figures, copied from its filings (FinLit KPI registry):"
    assert lines[1].startswith("- Gross NPA, Q2 FY27: 1.24% [Results filing, filed 18 Oct 2026, p.12")
    assert lines[2] == f"- CASA ratio, Q2 FY27: no filed value. {CASA_WHY} [FinLit KPI registry]"
    # one filed, the other only readable from the document: no half card
    assert KC.card(_block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")],
                          casa=[_blank("Q2 FY27", "not_read", "kept but not read")]), ["gnpa", "casa"]) is None


def test_no_cells_or_no_company_still_gives_nothing():
    assert KC.card(_block(casa=[]), ["casa"]) is None
    assert KC.card({"symbol": "RELIANCE", "industry": None}, ["casa"]) is None


def test_a_reason_that_contradicts_a_filed_figure_of_the_same_quarter_is_never_said():
    # "FinLit keeps no document for Q2 FY27" while another KPI of the same company is filed from a Q2 FY27 document: the reason is not
    # trusted, no card (the written answer reads the documents)
    nodoc = _blank("Q2 FY27", "no_document", "FinLit keeps no results filing, investor presentation or call transcript of ZZ A Bank for Q2 FY27.")
    blk = _block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")], casa=[nodoc])
    assert KC.card(blk, ["casa"]) is None
    due = _blank("Q2 FY27", "due", "ZZ A Bank's results for Q2 FY27 are due by 14 Nov 2026; not filed yet.")
    assert KC.card(_block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")], casa=[due]), ["casa"]) is None
    # a reason about the document kinds (not kept) does not contradict a results-filing figure: said
    assert KC.card(_block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")], casa=[_blank("Q2 FY27", "not_kept", CASA_WHY)]), ["casa"]) is not None


def test_a_not_found_blank_keeps_the_card_with_the_filed_figure_beside_it_and_a_required_one_gives_none():
    # the coordinator, 27 Dec 2026: with the new code a not_found blank (required false) is settled, so the card is kept, the other measure's
    # filed figure included; a required one (the filing's format holds the line) still gives no card, by the field, never by the words
    why = ("FinLit hasn't found this figure in the investor presentation of 18 Oct 2026; it may be printed there in a form FinLit doesn't read "
           "yet. Some smaller banks print it in neither.")
    c = KC.card(_block(gnpa=[_filed("Q2 FY27", 1.24, "1.24%", "Gross NPA")], casa=[{**_blank("Q2 FY27", "not_found", why), "required": False}]),
                ["gnpa", "casa"])
    lines = c["text"].splitlines()
    assert lines[1].startswith("- Gross NPA, Q2 FY27: 1.24% [Results filing, filed 18 Oct 2026, p.12")
    assert lines[2] == f"- CASA ratio, Q2 FY27: no filed value. {why} [FinLit KPI registry]"
    req = {**_blank("Q2 FY27", "not_found", "FinLit hasn't read this figure from the results filing of 18 Oct 2026 yet. The filing's format "
                                            "requires this line, so the filing should hold it."), "required": True}
    assert KC.card(_block(casa=[_filed("Q2 FY27", 31.2, "31.2%", "CASA ratio")], gnpa=[req]), ["casa", "gnpa"]) is None


def test_the_table_short_form_of_a_not_found_blank():
    from finlit.ask import kpitable as KT
    assert KT._blank({"reason": "not_found"}) == KT._blank({"reason": "not_printed"}) == "not found in the filing by FinLit"   # B3's words in #2771, identical
