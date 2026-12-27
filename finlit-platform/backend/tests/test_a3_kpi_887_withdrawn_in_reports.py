"""The figures #887 withdraws from the KPI registry (A13's audit of results-filing figures, 26 Dec 2026: a date's "30" or another quarter's figure
read as a KPI) are in no deep report's fact file, and the three reports that repeated them now say what the filings say.

Cholamandalam's capital adequacy at 30 Sep 2026 is 20.62%, checked on the filing's page 37 (results filing of 28 Oct 2026): "The Capital
Adequacy Ratio (CAR) of the company as of 30th September 2026, was at 20.62%". Sammaan Capital's two liquidity coverage ratios of 30% were the
date "September 30, 2026" in a note with no ratio, and Shriram Finance's Q1 FY27 30% the date on the line of its Q2 FY27 303.84%."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DEEP = ROOT / "backend" / "finlit" / "learn" / "data" / "deep"
NBFC, HFC, FIN = ("A-B-financial-services--finance--non-banking-financial-company", "A-B-financial-services--finance--housing-finance-company",
                  "A-I-financial-services--finance")

# #2739's table: (symbol, KPI, quarter, the wrong value)
WITHDRAWN = [("BAJAJ-AUTO", "vol_cv", "Q2 FY27", 100), ("LICI", "persistency_13m", "Q2 FY27", 61), ("LICI", "persistency_13m", "Q1 FY27", 67.58),
             ("LICI", "persistency_13m", "Q2 FY26", 48.33), ("CHOLAFIN", "car", "Q2 FY27", 30), ("CHOLAFIN", "car", "Q2 FY26", 20.62),
             ("SAMMAANCAP", "lcr", "Q2 FY27", 30), ("SAMMAANCAP", "lcr", "Q2 FY26", 30), ("SHRIRAMFIN", "lcr", "Q1 FY27", 30),
             ("SARTELE", "towers", "Q2 FY27", 1800), ("ROHLTD", "rooms", "Q2 FY27", 11000), ("ISFT", "stores", "Q2 FY27", 123),
             ("BHARATCOAL", "coal_mt", "Q2 FY27", 3), ("BHARATCOAL", "coal_mt", "Q1 FY27", 3), ("BHARATCOAL", "coal_mt", "Q4 FY26", 3),
             ("COALINDIA", "coal_offtake_mt", "Q3 FY26", 546), ("ADANIPORTS", "cargo_mt", "Q2 FY27", 47), ("JUBLFOOD", "stores", "Q1 FY27", 400),
             ("RBA", "stores", "Q2 FY27", 137), ("SAPPHIRE", "stores", "Q2 FY27", 5), ("SPECIALITY", "stores", "Q2 FY27", 2),
             ("TRAVELFOOD", "ssg", "Q2 FY27", 4), ("WESTLIFE", "stores", "Q2 FY27", 2), ("NMDC", "ore_production_mt", "Q2 FY27", 9),
             ("NMDC", "ore_production_mt", "Q1 FY27", 9), ("GESHIP", "vessels", "Q2 FY27", 2), ("GESHIP", "vessels", "Q1 FY27", 2),
             ("GESHIP", "vessels", "Q3 FY26", 69.2), ("SHREEJISPG", "vessels", "Q1 FY27", 5)]


def _kpi_cells(facts: dict):
    """(symbol, kpi, quarter, cell) of every KPI figure in a fact file: its table and its companies' latest values."""
    k = facts.get("kpis") or {}
    for r in k.get("table") or []:
        for m, cells in (r.get("kpis") or {}).items():
            for c in cells:
                yield r["symbol"], m, c.get("quarter"), c
    for c in k.get("companies") or []:
        for m, v in (c.get("values") or {}).items():
            yield c["symbol"], m, v.get("period"), v


def _text(doc: str) -> str:
    d = json.loads((DEEP / f"{doc}.json").read_text(encoding="utf-8"))
    return " ".join(re.sub(r"<[^>]+>", " ", (s.get("lead") or "") + " " + (s.get("body_html") or "")) for s in d["sections"])


def test_no_fact_file_holds_a_withdrawn_figure():
    bad = {(s, k, q): v for s, k, q, v in WITHDRAWN}
    found = []
    for p in sorted(FACTS.glob("*.json")):
        for sym, kpi, q, cell in _kpi_cells(json.loads(p.read_text(encoding="utf-8"))):
            v = cell.get("value")
            if (sym, kpi, q) in bad and isinstance(v, (int, float)) and abs(v - bad[(sym, kpi, q)]) < 1e-9:
                found.append(f"{p.stem}: {sym} {kpi} {q} {v}")
    assert found == []


def test_cholamandalams_capital_adequacy_is_the_filings_and_the_withdrawn_cells_say_why():
    for doc in (NBFC, FIN):
        k = json.loads((FACTS / f"{doc}.json").read_text(encoding="utf-8"))["kpis"]
        cells = {(r["symbol"], m, c.get("quarter")): c for r in k["table"] for m, cs in r["kpis"].items() for c in cs}
        latest = next(c["values"]["car"] for c in k["companies"] if c["symbol"] == "CHOLAFIN")
        assert latest["value"] == 20.62 and latest["period"] == "Q2 FY27"
        chola = cells[("CHOLAFIN", "car", "Q2 FY27")]
        assert chola["value"] == 20.62 and chola["document"]["page"] == 37 and "20.62%" in chola["quote"] and "page 37" in chola["checked"]
        old = cells[("CHOLAFIN", "car", "Q2 FY26")]
        assert old["value"] is None and old["reason"] == "not_read" and "#887" in old["why"]


def test_coverage_counts_the_figures_that_remain():
    for doc, filled, companies in ((NBFC, 44, 5), (HFC, 0, 0), (FIN, 68, 7)):
        cov = json.loads((FACTS / f"{doc}.json").read_text(encoding="utf-8"))["kpis"]["coverage"]
        assert (cov["filled"], cov["companiesWithAValue"]) == (filled, companies)


def test_the_three_reports_say_what_the_filings_say():
    nbfc, hfc, fin = _text(NBFC), _text(HFC), _text(FIN)
    assert "Cholamandalam held 20.62%, SBFC Finance 31.27%" in nbfc and "Cholamandalam held 30%" not in nbfc
    assert "read only 44 of its 6,660 cells" in nbfc
    assert "liquidity coverage ratio of 30%" not in hfc and "holds none of its 450 cells" in hfc
    # The balance sheet section says what a reader can use; the counts are in Method (coordinator, 27 Dec 2026)
    assert "This report gives no table of these ratios company by company." in hfc and "every cell is blank with its reason" not in hfc
    assert "The first table gives seven lenders' own ratios" in fin and "68 of its 16,980 cells" in fin and "seven of its 566 companies" not in fin
    row = re.search(r"Cholamandalam Investment &amp; Finance\s+3\.25%\s+1\.8%\s+(\S+)", fin) or re.search(r"Cholamandalam Investment & Finance\s+3\.25%\s+1\.8%\s+(\S+)", fin)
    assert row and row.group(1) == "20.62%"
    assert not re.search(r"Sammaan Capital\s+–\s+–\s+–\s+–\s+30%", fin)


# Added to the withdrawn list later (coordinator, 27 Dec 2026): company -> its withdrawn values, whatever the KPI or quarter
ADDED = {"HDFCLIFE": [81.4, 85.5, 83.3, 85.0, 85.9], "BANDHANBNK": [5.0, 1.4], "UTKARSHBNK": [17.0, 17.4411], "NIVABUPA": [3.05, 1.19]}
GI = "A-B-financial-services--insurance--general-insurance"


def test_no_fact_file_holds_a_later_withdrawn_figure():
    found = []
    for p in sorted(FACTS.glob("*.json")):
        for sym, kpi, q, cell in _kpi_cells(json.loads(p.read_text(encoding="utf-8"))):
            v = cell.get("value")
            if sym in ADDED and isinstance(v, (int, float)) and any(abs(v - b) < 1e-9 for b in ADDED[sym]):
                found.append(f"{p.stem}: {sym} {kpi} {q} {v}")
    assert found == []


def test_the_general_insurance_report_no_longer_gives_niva_bupas_return_on_net_worth():
    gi = _text(GI)
    assert "return on net worth (1.19%, 3.05%)" not in gi
    assert "Go Digit's expense of management ratio (41.6%, 43.4%, 41.9%, 39%) and Niva Bupa's net commission ratio (19.3%, 17.98%)" in gi
    assert "The registry holds 39 of the 270 cells it tracks for the six companies" in gi
    assert "The table gives the ratios held for four of the" in gi
    cov = json.loads((FACTS / f"{GI}.json").read_text(encoding="utf-8"))["kpis"]["coverage"]
    assert (cov["filled"], cov["companiesWithAValue"]) == (39, 4)
