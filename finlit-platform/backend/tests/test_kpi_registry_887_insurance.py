"""Task #887 (UPGRADE-PLAN.md L1a), group 3: Insurance in the Industry KPI registry, read by rules from IRDAI's results format.

1. The registry: life and general KPIs, each for its kind of insurer, all in the regulator's format. 2. The reader: a life insurer's and a general
insurer's analytical ratios, three quarters each; the solvency ratio in times; persistency on the premium basis only. 3. The table: a KPI for the
other kind of insurer, or for a distributor, says it does not apply. 4. The job reads banks and insurers alike, on Postgres, with no outside host.
"""
from __future__ import annotations

import json
import re
import socket
from datetime import date

import pytest

from finlit.kpireg import insurance_results as IR
from finlit.kpireg import registry as R
from finlit.kpireg import service as S
from test_integration import make_settings, store  # noqa: F401

HEAD = """XYZ LIFE INSURANCE COMPANY LIMITED
STANDALONE REVIEWED RESULTS FOR THE QUARTER AND HALF YEAR ENDED SEPTEMBER 30, 2026
Particulars Three months ended Six months ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""
LIFE = HEAD + """Analytical Ratios
(i) Solvency Ratio 1.95 1.98 2.01 1.95 2.01 1.99
(ii) Expenses of management ratio 14.2% 15.1% 14.8% 14.6% 15.0% 15.3%
(viii) Persistency Ratio (Regular Premium / Limited Premium Payment under Individual category)
Premium Basis
13th month 87.1% 86.5% 85.9% 86.8% 85.4% 86.0%
25th month 78.0% 77.2% 76.1% 77.6% 75.9% 76.4%
61st month 55.2% 54.8% 53.0% 55.0% 52.8% 53.9%
Number of Policy Basis
13th month 80.0% 79.5% 78.0% 79.8% 77.9% 78.4%
61st month 45.0% 44.8% 43.0% 45.0% 42.8% 43.9%
(ix) Conservation Ratio 84.5% 83.9% 82.0% 84.2% 81.8% 82.6%
"""
GENERAL = HEAD.replace("LIFE", "GENERAL") + """Analytical Ratios
1 Gross Direct Premium Growth Rate 12.1% 10.4% 9.8% 11.2% 9.0% 10.0%
2 Net Retention Ratio 72.4% 71.9% 70.0% 72.1% 69.8% 70.5%
3 Net Commission Ratio 14.9% 15.2% 13.1% 15.0% 12.9% 13.6%
4 Expense of Management to Gross Direct Premium Ratio 31.2% 30.8% 29.9% 31.0% 29.5% 30.2%
6 Combined Ratio 104.3% 102.9% 101.5% 103.6% 101.1% 102.0%
12 Return on Net Worth (not annualised) 4.1% 3.8% 3.5% 7.9% 6.8% 14.2%
13 Available Solvency margin to required solvency margin ratio 196% 201% 205% 196% 205% 199%
"""


def _by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_the_insurance_kpis_each_say_which_insurer_they_are_for():
    ins = R.INSURANCE
    assert [n for _, n in ins.levels] == ["Insurance", "Life Insurance", "General Insurance"]
    life = {k.id for k in ins.kpis if "Life Insurance" in k.applies}
    general = {k.id for k in ins.kpis if "General Insurance" in k.applies}
    assert life == {"solvency", "expense_ratio", "persistency_13m", "persistency_61m", "conservation",
                    "ape", "vnb", "vnb_margin"}                                    # new business, from the presentation (the run 6 gap S3)
    assert general == {"solvency", "expense_ratio", "combined_ratio", "net_retention", "net_commission", "ronw"}
    fmt = [k for k in ins.kpis if R.RESULTS in k.filed]                                   # IRDAI's results format: required, each with its rule
    assert all(k.required and k.read and k.not_filed for k in fmt)
    assert {k.id for k in fmt} <= {k for k, _, _, _ in IR.LABELS}
    deck = [k for k in ins.kpis if R.RESULTS not in k.filed]                              # a life insurer's new business: its presentation only
    assert {k.id for k in deck} == {"ape", "vnb", "vnb_margin"} and not any(k.required for k in deck)
    assert {k.id for k in deck} <= {k for k, _, _, _ in __import__("finlit.kpireg.life_deck", fromlist=["LABELS"]).LABELS}
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for k in ins.kpis) + ins.note
    assert not re.findall(r"\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)\b", words, re.I)
    assert R.find("life-insurance")[0] is ins and "Insurance" not in R.PLANNED


def test_a_life_insurers_ratios_three_quarters_persistency_on_the_premium_basis():
    vals, checks = IR.read([LIFE], date(2026, 10, 20))
    got = _by(vals)
    assert got[("solvency", "Q2 FY27")]["value"] == 1.95 and got[("solvency", "Q2 FY27")]["unit"] == "x"
    assert got[("expense_ratio", "Q1 FY27")]["value"] == 15.1 and got[("conservation", "Q2 FY26")]["value"] == 82.0
    p13 = got[("persistency_13m", "Q2 FY27")]
    assert p13["value"] == 87.1 and p13["basis"] == "standalone; premium basis"                 # never the number-of-policies line
    assert got[("persistency_61m", "Q2 FY27")]["value"] == 55.2 and got[("persistency_61m", "Q2 FY26")]["value"] == 53.0
    assert checks == {}


def test_a_general_insurers_ratios_and_the_solvency_percent_in_times():
    vals, _ = IR.read([GENERAL], date(2026, 10, 20))
    got = _by(vals)
    assert got[("solvency", "Q2 FY27")]["value"] == 1.96 and got[("solvency", "Q1 FY27")]["value"] == 2.01
    assert got[("combined_ratio", "Q2 FY27")]["value"] == 104.3 and got[("net_retention", "Q2 FY26")]["value"] == 70.0
    assert got[("net_commission", "Q2 FY27")]["value"] == 14.9 and got[("expense_ratio", "Q2 FY27")]["value"] == 31.2
    r = got[("ronw", "Q2 FY27")]
    assert r["value"] == 4.1 and r["basis"] == "standalone; not annualised"


def test_a_persistency_line_with_no_basis_heading_says_so_and_a_solvency_without_its_unit_is_dropped():
    page = HEAD + "13th month 87.1% 86.5% 85.9% 86.8% 85.4% 86.0%\nSolvency Ratio 195 198 201 195 201 199\n"
    vals, checks = IR.read([page], date(2026, 10, 20))
    got = _by(vals)
    assert got[("persistency_13m", "Q2 FY27")]["basis"] == "standalone; basis not stated on the page"
    assert not any(k == "solvency" for k, _ in got) and checks["solvency: unit not clear"] == 3


def test_a_kpi_for_the_other_kind_of_insurer_says_it_does_not_apply():
    today = date(2026, 12, 20)
    life_vals, _ = IR.read([LIFE], date(2026, 10, 20))
    rows = [dict(v, id=i, symbol="ZZLIFE", source="rules", link="l", kind=R.RESULTS, filed=date(2026, 10, 20), made_at=None)
            for i, v in enumerate(life_vals)]
    cos = [{"symbol": "ZZLIFE", "name": "ZZ Life", "basic_industry": "Life Insurance"},
           {"symbol": "ZZBROKER", "name": "ZZ Broker", "basic_industry": "Insurance Distributors"}]
    docs = [{"link": "l", "symbol": "ZZLIFE", "kind": R.RESULTS, "filed": date(2026, 10, 20), "title": None}]
    t = S.table(R.INSURANCE, cos, rows, docs, {"l": "rules"}, today)
    life = t["companies"][0]["kpis"]
    assert life["persistency_13m"][0]["value"] == 87.1 and life["solvency"][0]["valueText"] == "1.95x"
    na = life["combined_ratio"][0]
    assert na["value"] is None and na["status"] == "not_applicable" and "general insurance companies" in na["why"] and "life insurance" in na["why"]
    broker = t["companies"][1]["kpis"]
    assert all(c["reason"] == "not_applicable" for lst in broker.values() for c in lst)
    cov = t["coverage"]
    # the life insurer: the 4 general-only KPIs; the broker: all 12
    assert cov["byReason"]["not_applicable"] == (4 + 12) * 5 and cov["applicable"] == cov["cells"] - (4 + 12) * 5


@pytest.mark.integration
async def test_the_job_reads_banks_and_insurers_by_rules(store, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    async with store.pool.acquire() as c:
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ('ZZLIFE', 'Financial Services', 'Financial Services', 'Insurance', 'Life Insurance', 'test', 1) "
                        "ON CONFLICT (symbol) DO UPDATE SET industry = 'Insurance', basic_industry = 'Life Insurance'")
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('https://x/zzlife-q2.pdf', 'ZZLIFE', $1, 'Q2', $2, $3::jsonb) "
                        "ON CONFLICT (link) DO NOTHING", R.RESULTS, date(2026, 10, 20), json.dumps([LIFE]))
    try:
        assert await S.has_work(store) is True
        res = await S.run(store)
        assert res["values"] >= 15 and IR.READER in res["readers"]
        async with store.pool.acquire() as c:
            n = await c.fetchval("SELECT count(*) FROM kpi_rule_values WHERE symbol = 'ZZLIFE' AND reader = $1", IR.READER)
            unit = await c.fetchval("SELECT unit FROM kpi_rule_values WHERE symbol = 'ZZLIFE' AND kpi = 'solvency' LIMIT 1")
        assert n == 15 and unit == "x"
    finally:
        async with store.pool.acquire() as c:
            for tb in ("kpi_rule_values", "kpi_rule_reads", "document_pages", "company_classification"):
                await c.execute(f"DELETE FROM {tb} WHERE symbol = 'ZZLIFE'")   # nosec B608 - constant table names
