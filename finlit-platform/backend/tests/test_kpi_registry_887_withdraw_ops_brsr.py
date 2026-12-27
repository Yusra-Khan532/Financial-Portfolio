"""Task #887 (27 Dec 2026, the second withdrawal): the paths that read kpi_rule_values directly were audited. ops-generic-1 had 8 of its 10 live
values wrong, so every one of its values is withheld by reader; the BRSR reader had 2 wrong figures (NTPCGREEN's water, 1,000 times too
small) and 1 unproven (NATIONALUM's fatalities). One door for every read (service.shown): the registry's tables, the ops table and the ESG
block. Nothing is deleted. The guard below fails when a new path selects values from kpi_rule_values without going through that door."""
from __future__ import annotations

import asyncio
import pathlib
import re
from datetime import date

from finlit.kpireg import ops_results as OPS
from finlit.kpireg import service as S

FY26 = date(2026, 3, 31)


def _row(sym, kpi, value, reader, end=FY26):
    return {"symbol": sym, "kpi": kpi, "period": "FY26", "period_end": end, "value": value, "unit": "x", "reader": reader, "link": f"https://x/{sym}.pdf",
            "filed": date(2026, 8, 5), "page": 1, "quote": "q"}


def test_every_value_of_the_withheld_reader_is_left_out_and_the_others_stay():
    rows = [_row("BELRISE", "ops_production", 1000.0, "ops-generic-1"), _row("ICIL", "ops_utilisation", 65.0, "ops-generic-1"),
            _row("DRREDDY", "energy_gj", 4649832.0, "brsr-1"), _row("KOTAKBANK", "gnpa", 1.04, "bank-results-3", date(2026, 9, 30))]
    assert [r["symbol"] for r in S.shown(rows)] == ["DRREDDY", "KOTAKBANK"]
    assert S.shown([_row("X", "ops_capacity", 1.0, None)], reader="ops-generic-1") == []          # rows that do not carry their reader
    keep, gone = S.withdraw(rows)
    assert [r["symbol"] for r in keep] == ["DRREDDY", "KOTAKBANK"] and len(gone) == 2
    assert "8 of its 10" in S.WITHHELD_READERS["ops-generic-1"]


def test_the_brsr_figures_found_wrong_or_unproven_are_left_out_and_a_right_one_stays():
    rows = [_row("NTPCGREEN", "water_withdrawal_kl", 650.139, None), _row("NTPCGREEN", "water_consumption_kl", 650.139, None),
            _row("NATIONALUM", "fatalities_employees", 0.0, None), _row("NTPCGREEN", "water_withdrawal_kl", 650139.0, None),
            _row("NTPCGREEN", "fatalities_employees", 0.0, None), _row("NATIONALUM", "energy_gj", 113924833.99, None)]
    got = S.shown(rows, reader="brsr-1")
    assert [(r["symbol"], r["kpi"], r["value"]) for r in got] == [("NTPCGREEN", "water_withdrawal_kl", 650139.0), ("NTPCGREEN", "fatalities_employees", 0.0),
                                                                  ("NATIONALUM", "energy_gj", 113924833.99)]


class _Conn:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, sql, *args):
        return self.rows if "FROM kpi_rule_values" in sql else []


def test_the_ops_table_shows_no_company_while_the_reader_is_withheld():
    rows = [_row("BELRISE", "ops_production", 1000.0, None), _row("SUTLEJTEX", "ops_utilisation", 100.0, None)]
    body = asyncio.run(OPS.table(_Conn(rows), ["BELRISE", "SUTLEJTEX"], {}))
    assert not body.get("companies")


def test_the_esg_block_leaves_out_the_withdrawn_brsr_figures():
    from finlit import industry_facts as IF

    class Pool:
        def acquire(self):
            outer = self

            class Ctx:
                async def __aenter__(self):
                    return outer

                async def __aexit__(self, *a):
                    return False
            return Ctx()

        async def fetch(self, sql, *args):
            if "company_classification" in sql:
                return [{"symbol": "NTPCGREEN", "name": "NTPC Green Energy Ltd"}]
            if "FROM kpi_rule_values" in sql:
                return [{k: v for k, v in _row("NTPCGREEN", kpi, val, None).items() if k != "reader"}
                        for kpi, val in (("water_withdrawal_kl", 650.139), ("energy_gj", 838772.0))]
            return [{"symbol": "NTPCGREEN", "filed": date(2026, 8, 5)}]
    status, body = asyncio.run(IF.esg(Pool(), "industry", "Power"))
    text = str(body)
    assert status == 200 and "650.139" not in text and "838772" in text


SELECT_VALUES = re.compile(r"SELECT[^;]{0,400}?\bvalue\b[^;]{0,400}?FROM\s+kpi_rule_values", re.I | re.S)


def test_every_read_of_kpi_rule_values_values_goes_through_the_one_door():
    root = pathlib.Path(__file__).resolve().parents[1]
    misses = []
    for path in list((root / "finlit").rglob("*.py")) + list((root / "scripts").rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for m in SELECT_VALUES.finditer(text):
            after = text[m.end():m.end() + 900]
            if not re.search(r"\b(?:shown|withdraw)\(", after):
                misses.append(f"{path.relative_to(root)}:{text[:m.start()].count(chr(10)) + 1}")
    assert misses == [], f"values of kpi_rule_values served without service.shown / withdraw: {misses}"
