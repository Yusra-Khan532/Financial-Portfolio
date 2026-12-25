"""Task #871 (UPGRADE-PLAN L2): the aspect list as data (finlit/learn/aspect_meta.py), and the aspects the 20 Dec member run found missing
(standard 2): required of a report that declares standard 2, counted (never failed) on a standard-1 report."""
from __future__ import annotations

import json
from pathlib import Path

from finlit.ask import qbank
from finlit.learn import aspect_meta as M
from finlit.learn import aspects as A

ROOT = Path(__file__).resolve().parents[2]


def test_every_aspect_is_a_record_with_its_questions_facts_and_rule():
    ids = list(A.ASPECTS) + [a for lv in A.LEVEL_ASPECTS.values() for a in lv] + list(M.NEW_ASPECTS)
    assert set(ids) == set(M.META), set(ids) ^ set(M.META)
    buckets = set(qbank.bank()["buckets"])
    for r in M.all_records():
        assert r["levels"] and set(r["levels"]) <= set(M.ALL_LEVELS), r["id"]
        assert r["facts"] and len(r["questions"]) >= 2 and r["rule"].startswith("covered"), r["id"]
        assert r["buckets"] and set(r["buckets"]) <= buckets, r["id"]
        assert r["families"] is None or set(r["families"]) <= set(A.FAMILIES), r["id"]


def test_every_listed_question_is_one_finlit_ai_answers_never_a_refusal():
    for aid, (_, qs, _, _) in M.META.items():
        for q in qs:
            assert qbank.classify(q).refusal is None, (aid, q)


def test_the_new_aspects_the_member_run_asked_for_are_there():
    want = {"product_split", "entry_barriers", "esg_metrics", "kpi_table", "reg_transition", "rate_linked", "highlights", "named_midsize"}
    assert want == set(M.NEW_ASPECTS)
    # value chain, seasonality, pricing power and schemes were already aspects (task #777); they stay, now with their questions
    assert {"value_chain", "seasonality", "pricing_power", "schemes"} <= set(A.ASPECTS)


def test_standard_2_adds_them_where_they_apply():
    bank1, bank2 = A.applicable("industry", "Banks"), A.applicable("industry", "Banks", 2)
    assert set(bank2) - set(bank1) == set(M.NEW_ASPECTS)
    cement2 = A.applicable("industry", "Cement & Cement Products", 2)
    assert "product_split" in cement2 and "rate_linked" not in cement2 and "reg_transition" not in cement2
    assert set(A.applicable("macro", None, 2)) - set(A.applicable("macro", None)) == {"esg_metrics", "highlights", "named_midsize"}


def test_a_standard_2_report_must_account_for_them_a_standard_1_report_only_owes_them():
    doc = json.loads((ROOT / "backend/finlit/learn/data/deep/A-I-financial-services--banks.json").read_text())
    # the Banks report as a standard-1 report: without the standard-2 aspects (it is on standard 2 since #2297, 22 Dec 2026, which accounts for them)
    doc = dict(doc, standard=1, aspects={k: v for k, v in (doc.get("aspects") or {}).items() if k not in M.NEW_ASPECTS})
    errs1, cov1 = A.check(doc, "industry", "Banks")
    assert not errs1 and "rate_linked" in cov1["owes_standard_2"]
    errs2, cov2 = A.check(dict(doc, standard=2), "industry", "Banks")
    assert any("rate_linked" in e and "not accounted" in e for e in errs2) and cov2["owes_standard_2"] == []
    # accounted for with a reason, and the reason in the method: no error for that aspect
    reason = "FinLit does not yet hold the lenders' rate-linked loan shares from their filings"
    d3 = dict(doc, standard=2, aspects=dict(doc["aspects"], rate_linked={"status": "no_data", "reason": reason}))
    d3["sections"] = [dict(s, body_html=s["body_html"] + f"<ul><li><b>Rate-linked book</b> {reason}</li></ul>") if s["key"] == "meth" else s
                      for s in doc["sections"]]
    assert not any("rate_linked" in e or "Rate-linked" in e for e in A.check(d3, "industry", "Banks")[0])


def test_a_question_finds_the_aspect_that_answers_it():
    assert "kpi_table" in M.for_question("What is the CASA ratio of each bank?")
    assert "seasonality" in M.for_question("Is this business seasonal?")


def test_the_standard_lists_every_aspect_with_its_questions():
    std = (ROOT / "docs/learn-deep/STANDARD.md").read_text()
    for r in M.all_records():
        assert f"`{r['id']}`" in std, r["id"]
    for aid in M.NEW_ASPECTS:
        assert M.META[aid][1][0] in std, aid


def test_the_kpi_table_speaks_the_registry_s_vocabulary():
    assert M.kpi_keys("Banks")[:9] == ["deposits", "advances", "casa", "gnpa", "nnpa", "nim", "pcr", "credit_cost", "car"]
    assert "crar" not in M.kpi_keys("Banks") and M.kpi_keys("Textiles & Apparels") == ["cfo", "capex", "net_debt"]   # not in the registry: common only
    assert M.kpi_keys("Realty") == ["presales", "collections", "area_sold", "cfo", "capex", "net_debt"]   # #887 group 5: its own set first
    assert "kpi_keys" in M.record("kpi_table") and "company_kpis" in M.record("kpi_table")["facts"][0]


def test_bucket_labels_agreed_with_the_routing_owner():
    assert "XIM" in M.META["taxes"][2] and "COM" in M.META["world"][2]          # B3, task #897
