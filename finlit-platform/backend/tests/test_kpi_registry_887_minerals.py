"""Task #887 (A13; the coordinator, 23 Dec 2026, UPGRADE-PLAN layer 1): Minerals & Mining in the Industry KPI registry (NMDC, MOIL, GMDC
and the like print ore production and sales in their quarterly presentation or production update), read by rules with A14's reader.
The documents below are made up for the tests; no figure is any company's, nothing is copied from anywhere."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

F = date(2026, 10, 25)
H = "Operational highlights (consolidated)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27 YoY\n"


def _got(text, filed=F):
    vals, checks = D.read_deck([text], filed, M.SPECS["minerals"])
    out = {}
    for v in vals:
        out.setdefault(v["kpi"], {})[v["period"]] = v["value"]
    return out, checks


def test_minerals_and_mining_is_in_the_registry_with_one_vocabulary():
    assert len(R.INDUSTRIES) == 36 and R.MINERALS.levels[0] == ("industry", "Minerals & Mining")
    assert R.MINERALS.kpi_ids == ("ore_production_mt", "ore_sales_mt")
    assert set(R.MINERALS.kpi_ids) == {m.key for m in K.MEASURES["minerals"]} and K.key_of("Minerals & Mining") == "minerals"
    assert all(k.unit == "mt" and k.comparable and not k.required for k in R.MINERALS.kpis)
    assert M.READER["minerals"] == "minerals-deck-1" and "minerals-deck-1" in S.SAMPLE_LABELS
    assert ("Minerals & Mining", "minerals-deck-1") in {(i, r) for i, r, _, _ in S.READERS}


def test_ore_production_and_sales_for_three_quarters_in_million_tonnes():
    got, checks = _got(H + "Iron ore production (MT) 9.1 10.5 11.2 23%\nIron ore sales (MT) 9.0 10.2 10.8 20%\n")
    assert checks == {}
    assert got == {"ore_production_mt": {"Q2 FY26": 9.1, "Q1 FY27": 10.5, "Q2 FY27": 11.2},
                   "ore_sales_mt": {"Q2 FY26": 9.0, "Q1 FY27": 10.2, "Q2 FY27": 10.8}}
    got, _ = _got(H + "Manganese ore production ('000 tonnes) 420 450 480\n")
    assert got == {"ore_production_mt": {"Q2 FY26": 0.42, "Q1 FY27": 0.45, "Q2 FY27": 0.48}}


def test_revenue_price_guidance_and_metric_tonnes_are_never_read_as_million_tonnes():
    text = H + ("Sales revenue (Rs crore) 5,200 6,100 6,700\nAverage sales price (Rs per tonne) 5,400 5,600 5,900\n"
                "Production target for FY27 (MT) 50 50 50\nProduction growth (%) 8 10 12\n")
    assert _got(text)[0] == {}
    got, checks = _got(H + "Iron ore production (MT) 1,45,000 1,52,000 1,60,000\n")       # metric tonnes, printed "MT": out of range, dropped
    assert got == {} and checks.get("ore_production_mt: outside the plausible range") == 3


@pytest.mark.parametrize("line, want", [("Production of iron ore stood at 11.2 million tonnes in the quarter.", 11.2)])
def test_a_single_figure_is_for_the_quarter_the_document_reports_on(line, want):
    assert _got(line)[0] == {"ore_production_mt": {"Q2 FY27": want}}
