"""Task #887 (the coordinator, 27 Dec 2026): every text of the KPI registry that reaches a page or an answer is the member's own text. It
never holds a session's name, a file path, a module name, a code identifier or a task number, and a blank's reason never contradicts itself."""
from __future__ import annotations

import re
from datetime import date

import pytest

from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RDV
from finlit.kpireg import service as S

WORKING = re.compile(r"RESULTS-READER|ANSWER-FORMAT|data-even|\bA1\d[a-z]?\b|\bB3\b|\bC2\b|\bRR\b|coordinator|\bsession\b|kpireg|\bfinlit\.|"
                     r"\.(?:py|ts|tsx|md)\b|[\w-]+/[\w-]+/|#\d+|\btask\s*\d+|\b[a-z]+_[a-z0-9_]+\b")
INDUSTRIES = list(R.INDUSTRIES.values()) if isinstance(R.INDUSTRIES, dict) else list(R.INDUSTRIES)
Q2, TODAY = date(2026, 9, 30), date(2026, 12, 20)


def _doc(kind, filed=date(2026, 10, 19), link="r"):
    return {"kind": kind, "filed": filed, "link": link, "page": None, "title": None}


def _texts():
    for ind in INDUSTRIES:
        yield f"{ind.key}.name", ind.name
        yield f"{ind.key}.note", ind.note
        for k in ind.kpis:
            for f in ("name", "definition", "read", "not_filed"):
                yield f"{ind.key}.{k.id}.{f}", getattr(k, f)
            res, deck = _doc(R.RESULTS), _doc(R.DECK, link="p")
            for docs, read in (([], {}), ([res], {}), ([res], {"r": "rules"}), ([res, deck], {"r": "rules", "p": "model"}), ([deck], {"p": "rules"})):
                for end in (Q2, date(2026, 12, 31)):
                    yield f"{ind.key}.{k.id}.reason", S.reason(k, "ABC Ltd", end, TODAY, docs, read)["why"]
    for (ind, kpi), f in RDV.FORMULAS.items():
        yield f"formula.{ind}.{kpi}", f.text
    yield "BANK_FORMAT", R.BANK_FORMAT


def test_no_member_text_holds_a_working_name_path_module_or_task_number():
    bad = sorted({(where, WORKING.search(t).group(0)) for where, t in _texts() if t and WORKING.search(t)})
    assert not bad, bad[:20]


def test_a_required_ratio_read_and_not_found_says_so_without_contradiction():
    k = next(k for k in R.BANKS.kpis if k.required)
    r = S.reason(k, "ABC Bank", Q2, TODAY, [_doc(R.RESULTS)], {"r": "rules"})
    assert r["reason"] == "not_found" and r["required"] is True
    assert r["why"] == "FinLit hasn't read this figure from the results filing of 19 Oct 2026 yet. The filing's format requires this line, so the filing should hold it."
    assert "may be printed" not in r["why"]


def test_a_kpi_outside_the_results_format_read_only_from_the_results_filing_says_the_format_has_no_line():
    k = next(k for ind in INDUSTRIES for k in ind.kpis if k.id == "headcount")
    r = S.reason(k, "ABC Ltd", Q2, TODAY, [_doc(R.RESULTS)], {"r": "rules"})
    assert r["why"] == ("The results filing of 19 Oct 2026 has no line for this figure in its format. A company that publishes it does so in "
                        "its investor presentation, press release or call.") and r["required"] is False
    r = S.reason(k, "ABC Ltd", Q2, TODAY, [_doc(R.RESULTS), _doc(R.DECK, link="p")], {"r": "rules", "p": "model"})
    assert r["why"].startswith("FinLit hasn't found this figure in the investor presentation of 19 Oct 2026; it may be printed there in a form "
                               "FinLit doesn't read yet.") and "results filing" not in r["why"]       # only the document that may hold it
    assert r["document"]["link"] == "p"


def test_a_lenders_ratio_and_a_worked_out_kpi_never_say_the_format_has_no_line():
    gnpa = next(k for k in R.FINANCE.kpis if k.id == "gnpa") if hasattr(R, "FINANCE") else None
    for k in [x for x in (gnpa,) if x] + [next(k for ind in INDUSTRIES for k in ind.kpis if k.id == "ebitda_margin")]:
        r = S.reason(k, "ABC Ltd", Q2, TODAY, [_doc(R.RESULTS)], {"r": "rules"})
        assert "has no line for this figure" not in r["why"] and r["reason"] == "not_found", (k.id, r["why"])
