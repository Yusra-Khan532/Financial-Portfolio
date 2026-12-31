"""The line on the plan never names what the answer already shows (COM-38, OWN-13) nor one company twice (BNK-06), 28 Dec 2026."""
import pytest

from finlit.ask import answergate as G
from test_answer_gate import YEARS, Site, asked, plan_lines

Q = "What is Titan's dividend history?"


def table(blank=None):
    cells = [{"cell": "p.fy25"}, {"blank": blank} if blank else {"cell": "p.fy26"}]
    return {"blocks": [{"kind": "verdict", "text": "x"}, {"kind": "table", "columns": [{"key": "year"}, {"key": "payout"}], "rows": [{"cells": {"payout": c}} for c in cells]}]}


def test_a_table_that_gives_every_year_leaves_nothing_to_name():
    assert G.payout_shown(table()) and G.payout_shown(table("not held"))          # a year FinLit doesn't hold is no plan's
    assert not G.payout_shown(table("Gold plan"))
    assert not G.payout_shown({"blocks": [{"kind": "table", "columns": [{"key": "year"}, {"key": "dps"}], "rows": [{"cells": {}}]}]}) and not G.payout_shown(None)


@pytest.mark.parametrize("plan", ["free", "gold", "platinum"])
async def test_with_the_profit_a_share_held_the_table_works_the_part_out_and_no_line_stands(plan, monkeypatch):
    """The yearly profit a share is open to every plan: the part paid out is worked out from it for each year, so there is nothing to name as Gold's."""
    real = Site.json

    async def json(self, path, params=None, **k):
        got = await real(self, path, params, **k)
        if path.endswith("/financials") and isinstance(got, dict):
            pl, eps = got["yearly"]["pl"], [12.5, 23.5, 31.3, 34.5, 36.1, 47.0]          # FY26: 15 of 47.0 is the 31.9% the ratios hold
            rows = {**pl["rows"], "eps": eps, "net_profit": [round(e * 88.8, 1) for e in eps]}
            got = {**got, "meta": {**(got.get("meta") or {}), "statement": "consolidated"}, "yearly": {**got["yearly"], "pl": {**pl, "periods": YEARS, "rows": rows}}}
        if path.endswith("/ratios") and isinstance(got, dict):          # the newest year's part is open to every plan
            got = {**got, "latest": {**got["latest"], "dividend_payout": {"value": 31.9, "period": "FY26"}}}
        return got
    monkeypatch.setattr(Site, "json", json)
    doc = await asked(Q, plan, monkeypatch)
    paid = [r["cells"]["payout"] for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"]]
    assert len(paid) == len(YEARS) and all("cell" in p for p in paid)
    assert not any("the part of" in t.lower() for t in plan_lines(doc))


async def test_when_the_years_are_closed_the_line_still_names_them(monkeypatch):
    doc = await asked(Q, "free", monkeypatch)
    assert "the part of" in plan_lines(doc)[0].lower()


def test_a_company_read_twice_is_named_once():
    bank = {"name": "ICICI Bank", "short": "ICICI Bank", "more": True}
    assert G.parts("measure", [bank, dict(bank)]) == ["more on ICICI Bank from FinLit's industry reports"]
    assert G.parts("measure", [bank, {"name": "Axis Bank", "more": True}]) == ["more on ICICI Bank and Axis Bank from FinLit's industry reports"]
