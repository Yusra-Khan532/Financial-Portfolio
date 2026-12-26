"""Task #887 (found live on 26 Dec 2026): bank-deck-2's RoE label was `roae?`, which also matches "ROA", so a presentation's return-on-assets
line was kept as return on equity. RoE is read only from "RoE", "RoAE" or "return on (average) equity", never from "RoA". Made-up lines; no
bank's figures."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.kpireg import bank_deck as BD

F = date(2026, 11, 3)
H = "Key ratios (standalone)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27\n"


def _kpis(text):
    vals, _ = BD.read([text], F)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}


def test_a_return_on_assets_line_is_never_kept_as_return_on_equity():
    got = _kpis(H + "ROA (%) 1.10 1.12 1.15\n")
    assert not any(k == "roe" for k, _ in got)


@pytest.mark.parametrize("label", ["ROE (%)", "RoAE (%)", "Return on equity (%)", "Return on average equity (%)"])
def test_return_on_equity_is_read_under_each_of_its_names(label):
    got = _kpis(H + f"{label} 15.0 15.5 16.2\n")
    assert got.get(("roe", "Q2 FY27")) == 16.2


def test_both_lines_on_one_page_give_roe_from_the_roe_line_only():
    got = _kpis(H + "ROA (%) 1.10 1.12 1.15\nROE (%) 15.0 15.5 16.2\n")
    assert got.get(("roe", "Q2 FY27")) == 16.2 and BD.READER == "bank-deck-3"


# ---------------------------------------------------------------------------------------------------- the wrong rows, never shown (read time)
from finlit.kpireg import registry as R  # noqa: E402
from finlit.kpireg import service as S  # noqa: E402


def _row(reader, kpi="roe", value=1.19):
    return {"id": 1, "symbol": "ZZBANK", "kpi": kpi, "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": value, "unit": "%",
            "basis": None, "link": "https://x/zzbank-deck.pdf", "kind": R.DECK, "filed": F, "page": 25, "quote": "ROA (%) 1.17 1.11 1.19",
            "made_at": None, "source": "rules", "reader": reader}


def test_an_old_readers_roe_row_is_withdrawn_and_a_bank_deck_3_row_is_shown():
    keep, gone = S.withdraw([_row("bank-deck-1"), _row("bank-deck-2"), _row("bank-deck-3", value=16.2), _row("bank-deck-2", kpi="casa", value=38.3)])
    assert [(r["reader"], r["kpi"]) for r in keep] == [("bank-deck-3", "roe"), ("bank-deck-2", "casa")]      # only RoE of the old versions goes
    assert gone == [("roe", "https://x/zzbank-deck.pdf")] * 2


def test_the_table_shows_not_read_yet_for_a_withdrawn_row_never_its_value():
    roe = next(k for k in R.BANKS.kpis if k.id == "roe")
    deck = {"link": "https://x/zzbank-deck.pdf", "symbol": "ZZBANK", "kind": R.DECK, "filed": F, "title": "Q2 presentation"}
    read = {deck["link"]: "rules", f"withdrawn:roe:{deck['link']}": "withdrawn"}
    r = S.reason(roe, "ZZ Bank", date(2026, 9, 30), date(2026, 12, 26), [deck], read)
    assert r["reason"] == "not_read"
    keep, _ = S.withdraw([_row("bank-deck-2")])
    t = S.table(R.BANKS, [{"symbol": "ZZBANK", "name": "ZZ Bank", "basic_industry": "Private Sector Bank"}], keep, [deck], read, date(2026, 12, 26))
    cell = next(c for c in t["companies"][0]["kpis"]["roe"] if c["quarter"] == "Q2 FY27")
    assert cell["value"] is None and cell["reason"] == "not_read"
