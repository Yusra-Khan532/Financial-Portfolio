"""FinLit AI plan F3: industry KPIs read by rules (no outside model), checked like the model's values (task #763's kpis.check), and compared with
the model's values of the same document value by value."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from finlit.ask import kpis_local as KL
from finlit.jobs.registry import build_jobs

BANK = ["Zz Bank Q2 FY27 results (₹ crore)\nKey highlights for the quarter ended September 30, 2026\nTotal deposits 4,52,310 4,31,200 3,98,450\n"
        "Gross advances 3,95,120 3,80,000 3,52,100\nCASA ratio 41.2% 40.8% 42.5%\nGross NPA 1.24% 1.31% 1.52%\nNet NPA 0.31% 0.35% 0.42%\n"
        "Net interest margin of 3.92% for the quarter.\nProvision coverage ratio 75.1%\nCapital adequacy ratio (CRAR) 17.4%\n"
        "Registered office: 1 Bank Street, Mumbai 400 001. CIN L65110MH1994PLC080618"]


def test_a_banks_figures_are_read_with_their_units_and_quarter():
    vals, chk = KL.read("Investor presentation", "Q2 FY27 investor presentation", date(2026, 10, 20), "banks", BANK)
    got = {v["measure"]: (v["period"], v["valueStd"], v["unitStd"]) for v in vals}
    assert got == {"deposits": ("Q2 FY27", 452310.0, "cr"), "advances": ("Q2 FY27", 395120.0, "cr"), "casa": ("Q2 FY27", 41.2, "%"),
                   "gnpa": ("Q2 FY27", 1.24, "%"), "nnpa": ("Q2 FY27", 0.31, "%"), "nim": ("Q2 FY27", 3.92, "%"), "pcr": ("Q2 FY27", 75.1, "%"),
                   "car": ("Q2 FY27", 17.4, "%")}
    assert chk["dropped_total"] == 0 and all(v["quote"] in BANK[0].replace("\n", " ") or v["quote"] in BANK[0] for v in vals)


def test_a_measure_of_another_industry_or_a_year_is_never_taken():
    vals, _ = KL.read("Investor presentation", "Q2 FY27", date(2026, 10, 20), "cement", BANK)       # a cement company: no bank measure
    assert not [v for v in vals if v["measure"] in ("casa", "gnpa", "deposits")]
    vals, _ = KL.read("Results filing", "Q2 FY27", date(2026, 10, 20), "banks", ["CASA ratio for 2026 stood strong across branches"])
    assert vals == []


def test_the_comparison_counts_the_models_values_found_and_agreeing():
    local = [{"measure": "casa", "period": "Q2 FY27", "valueStd": 41.2}, {"measure": "gnpa", "period": "Q2 FY27", "valueStd": 1.30},
             {"measure": "nim", "period": "Q2 FY27", "valueStd": 3.92}]
    model = [{"measure": "casa", "period": "Q2 FY27", "value_std": 41.2}, {"measure": "gnpa", "period": "Q2 FY27", "value_std": 1.24},
             {"measure": "deposits", "period": "Q2 FY27", "value_std": 452310.0}]
    c = KL.compare(local, model)
    assert (c["model"], c["found"], c["agree"], c["recallPct"], c["agreePct"], c["onlyLocal"]) == (3, 2, 1, 66.7, 50.0, 1)


def test_the_job_is_registered_and_never_calls_an_outside_host(monkeypatch):
    import httpx

    def refuse(*a, **k):
        raise AssertionError("an outside host was called")
    monkeypatch.setattr(httpx.AsyncClient, "send", refuse)
    vals, _ = KL.read("Investor presentation", "Q2 FY27", date(2026, 10, 20), "banks", BANK)
    assert vals
    j = next(x for x in build_jobs({}) if x.name == "doc-kpis-local")
    assert j.cls == "light" and j.probe == "doc-kpis-local" and "read-local-kpis" in j.argv
