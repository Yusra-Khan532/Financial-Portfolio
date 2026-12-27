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
    assert got.get(("roe", "Q2 FY27")) == 16.2 and BD.READER == "bank-deck-4"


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


def test_the_wrong_figures_of_the_live_audit_are_withdrawn_one_by_one_and_nothing_else():
    # 26 Dec live audit: each figure shown from a presentation or call, its quote read by hand; the wrong ones are withdrawn by value
    def row(sym, kpi, end, value, reader="bank-deck-2"):
        return {"symbol": sym, "kpi": kpi, "period_end": date.fromisoformat(end), "value": value, "reader": reader, "link": f"https://x/{sym}.pdf"}
    wrong = [row(s, k, e, v) for (s, k, e, v) in S.WITHDRAWN_FIGURES]
    right = [row("BANKBARODA", "casa", "2026-09-30", 40.1), row("SBIN", "credit_cost", "2026-09-30", 0.22), row("SBIN", "casa", "2026-09-30", 38.32),
             row("TECHM", "deal_wins", "2026-06-30", 1.0)]
    keep, gone = S.withdraw(wrong + right)
    assert keep == right and len(gone) == len(S.WITHDRAWN_FIGURES) >= 15
    assert all(why for why in S.WITHDRAWN_FIGURES.values())
    assert S._figure_withdrawn({"symbol": "SUNPHARMA", "kpi": "rnd_spend", "period_end": date(2026, 9, 30), "value": 35500.0000001})
    assert not S._figure_withdrawn({"symbol": "SUNPHARMA", "kpi": "rnd_spend", "period_end": date(2026, 9, 30), "value": None})


def test_a_withdrawn_figure_read_by_the_model_is_withdrawn_too():
    import asyncio

    class Conn:
        async def fetch(self, sql, *args):
            if "FROM kpi_rule_values" in sql:
                return []
            if "FROM company_kpis" in sql:
                base = {"symbol": "TMPV", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "unit": "count", "link": "https://x/tmpv-call.pdf",
                        "kind": R.CALL, "filed": date(2026, 11, 19), "page": 2, "quote": "q", "made_at": None}
                return [dict(base, id=1, measure="vol_pv", value=67000.0), dict(base, id=2, measure="vol_pv", value=150000.0, period_end=date(2026, 6, 30))]
            return []
    autos = next(i for i in R.INDUSTRIES if i.key == "autos")
    gone: list = []
    out = asyncio.run(S._values(Conn(), autos, ["TMPV"], date(2025, 1, 1), gone))
    assert [(r["kpi"], r["value"]) for r in out] == [("vol_pv", 150000.0)] and gone == [("vol_pv", "https://x/tmpv-call.pdf")]


def test_the_models_withdrawn_figure_is_hidden_on_the_report_pages_and_member_routes_too():
    import asyncio
    from finlit.ask import kpis as K

    base = {"industry": "autos", "period": "Q2 FY27", "unit": "units", "unit_std": "units", "source": "filing", "link": "https://x/tmpv-call.pdf",
            "kind": R.CALL, "filed": date(2026, 11, 19), "page": 2, "quote": "q", "symbol": "TMPV", "measure": "vol_pv"}
    rows = [dict(base, period_end=date(2026, 9, 30), value=67000.0, value_std=67000.0),
            dict(base, period="Q1 FY27", period_end=date(2026, 6, 30), value=150000.0, value_std=150000.0)]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    ind = asyncio.run(K.for_industry(Conn(), "autos"))
    assert ind["companies"][0]["values"]["vol_pv"]["value"] == 150000.0                  # the withdrawn Q2 figure is not the latest shown
    co = asyncio.run(K.for_company(Conn(), "TMPV"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "vol_pv"] == [150000.0]


def test_the_unproven_figures_are_withheld_on_both_doors_and_an_older_proven_value_may_show():
    import asyncio
    from finlit.ask import kpis as K

    # 19 unproven by their quote, and (27 Dec 2026, the late presentations) one said only in a later call with no results filing to check it
    later_call = {("EICHERMOT", "vol_2w", "2025-09-30", 327067.0)}
    assert len(S.WITHHELD_FIGURES) == 23 and all("does not show which measure or quarter" in w for k, w in S.WITHHELD_FIGURES.items()
                                                 if k not in later_call)
    assert all("no results filing of the quarter kept" in S.WITHHELD_FIGURES[k] for k in later_call)
    base = {"industry": "banks", "unit": "%", "unit_std": "%", "source": "filing", "link": "https://x/centralbk-deck.pdf", "kind": R.DECK,
            "filed": date(2026, 12, 7), "page": 11, "quote": "q", "symbol": "CENTRALBK", "measure": "casa"}
    rows = [dict(base, period="Q2 FY27", period_end=date(2026, 9, 30), value=44.65, value_std=44.65),
            dict(base, period="Q1 FY27", period_end=date(2026, 6, 30), value=46.83, value_std=46.83)]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    ind = asyncio.run(K.for_industry(Conn(), "banks"))
    assert ind["companies"][0]["values"]["casa"]["value"] == 46.83             # newest shown is the older value; the withheld one never
    co = asyncio.run(K.for_company(Conn(), "CENTRALBK"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "casa"] == [46.83]
    keep, gone = S.withdraw([{"symbol": "UFO", "kpi": "screens", "period_end": date(2026, 9, 30), "value": 3946.0, "reader": "cinemas-deck-1",
                              "link": "https://x/ufo-call.pdf"}])
    assert keep == [] and gone == [("screens", "https://x/ufo-call.pdf")]


def test_a_model_measure_is_matched_through_the_kpi_it_feeds(monkeypatch):
    monkeypatch.setitem(S._KPI_OF_MEASURE, "casa_ratio_model", "casa")
    assert S._figure_withdrawn({"symbol": "CENTRALBK", "kpi": "casa_ratio_model", "period_end": date(2026, 9, 30), "value": 44.65})
    assert not S._figure_withdrawn({"symbol": "CENTRALBK", "kpi": "casa_ratio_model", "period_end": date(2026, 9, 30), "value": 45.0})
