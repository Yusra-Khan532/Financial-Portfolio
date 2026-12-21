"""Task #890 (FinLit AI A14, step a): a deep report's charts, built by code from the figures FinLit keeps for it (finlit/learn/charts.py).

Each chart carries its data table (the same numbers), its source and its date; a chart missing what it needs is not drawn and says why; a locked
section never carries one; the valuation chart only uses an NSE index of the group's own companies."""
import asyncio
import json
from pathlib import Path

from finlit.learn import charts, nightfacts, pack

FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"


def facts_of(doc_id: str) -> dict:
    """A fact file shaped as the nightly facts (doc_facts.facts): its results and the quarter's sums worked out by nightfacts."""
    f = json.loads((FACTS / f"{doc_id}.json").read_text())
    res = [{"symbol": r["symbol"], "quarters": r["quarters"], "revenue": r["revenue"], "net_profit": r["net_profit"],
            "net_profit_continuing": r["net_profit"], "operating_profit": r.get("operating_profit"), "discontinued": None, "exceptional": None}
           for r in f["results_top"] if len(r.get("quarters") or []) == 5]
    return {"as_of": f["as_of"], "measures": f["measures"], "results_top": res, "left_out": [],
            "quarter_sums": nightfacts.quarter_sums(res, [])}


def same_numbers(c: dict) -> None:
    """The chart's table holds exactly the numbers it draws, one row per period."""
    assert c["table"]["head"][1:] == [s["name"] for s in c["series"]]
    assert [r[0] for r in c["table"]["rows"]] == c["x"]
    for k, s in enumerate(c["series"]):
        assert [r[k + 1] for r in c["table"]["rows"]] == s["values"]
    assert c["source"] and c["asOf"]


def test_quarters_chart_cement_sums_match_the_facts():
    f = facts_of("A-I-construction-materials--cement-cement-products")
    c, why = charts.quarters_chart(f, "")
    assert why is None and c["kind"] == "bar" and c["unit"] == "₹ Cr" and len(c["x"]) == 5
    assert c["series"][0]["name"] == "Revenue"
    assert c["series"][0]["values"] == [round(v, 1) for v in f["quarter_sums"]["revenue"]]
    assert c["series"][1]["values"] == [round(v, 1) for v in f["quarter_sums"]["net_profit"]]
    assert f"{f['quarter_sums']['companies']} largest" in c["note"]
    same_numbers(c)


def test_quarters_chart_banks_says_interest_earned():
    f = facts_of("A-I-financial-services--banks")
    c, _ = charts.quarters_chart(f, "all")
    assert c["series"][0]["name"] == "Interest earned" and "interest earned" in c["title"]
    assert "other income" in c["note"]


def test_margins_chart_is_operating_and_net_profit_over_revenue():
    f = facts_of("A-I-construction-materials--cement-cement-products")
    c, why = charts.margins_chart(f, "")
    assert why is None and c["kind"] == "line" and c["unit"] == "%"
    qp = c["x"]
    same = [r for r in f["results_top"] if r["quarters"] == qp and all(v is not None for v in (r["operating_profit"] or [None]))]
    rev = sum(r["revenue"][-1] for r in same)
    assert c["series"][0]["values"][-1] == round(100 * sum(r["operating_profit"][-1] for r in same) / rev, 1)
    same_numbers(c)


def test_margins_chart_not_drawn_for_a_lender_with_the_reason():
    c, why = charts.margins_chart(facts_of("A-I-financial-services--banks"), "all")
    assert c is None and "total income" in why
    c, why = charts.margins_chart({"results_top": []}, "")
    assert c is None and why


def test_no_quarters_says_why():
    c, why = charts.quarters_chart({"quarter_sums": None}, "")
    assert c is None and "no five quarters" in why


def test_shares_chart_names_the_ten_largest_and_adds_up():
    cos = {f"S{i}": {"share_of_value_pct": p, "market_cap": p * 100} for i, p in enumerate([30, 20, 10, 8, 7, 6, 5, 4, 3, 2, 2, 1.5, 1.5])}
    cos["GONE"] = {"share_of_value_pct": None, "market_cap": 50}        # left out of the sums (an overlap): not a row
    c, why = charts.shares_chart({"as_of": "2026-12-18", "companies": cos, "group": {"total_value_cr": 10000}}, {"S0": "First Ltd"})
    assert why is None and c["kind"] == "share"
    assert c["x"][0] == "First Ltd" and c["x"][1] == "S1" and c["x"][-1] == "Other companies (3)"
    assert len(c["x"]) == charts.TOP_SHARES + 1
    assert abs(sum(c["series"][0]["values"]) - 100) < 0.05
    assert "₹10,000 Cr" in c["note"]
    same_numbers(c)


def test_shares_chart_without_figures_says_why():
    c, why = charts.shares_chart(None, {})
    assert c is None and "not held yet" in why


def _rows(n: int, start: float = 10.0):
    out, d = [], 0
    for i in range(n):
        y, m, day = 2022 + (i // 250), 1 + (i // 21) % 12, 1 + i % 21
        out.append({"d": f"{y}-{m:02d}-{day:02d}", "pe": start + (i % 50) / 10})
        d += 1
    return out


def test_valuation_chart_only_for_an_index_of_the_groups_own_companies():
    assert charts.valuation_chart("A-I-construction-materials--cement-cement-products", {"rows": _rows(400)}) == (None, None)
    c, why = charts.valuation_chart("A-I-financial-services--banks", {"rows": _rows(400)})
    assert why is None and c["kind"] == "line" and "Nifty Bank" in c["title"] and c["unit"] == "×"
    assert len(set(c["series"][1]["values"])) == 1                     # the median, one value
    assert c["asOf"] == _rows(400)[-1]["d"] and "NSE" in c["source"]
    assert "NSE's own basis" in c["note"]
    same_numbers(c)


def test_valuation_chart_waits_for_its_history_and_says_so():
    c, why = charts.valuation_chart("A-I-information-technology--it-software", {"rows": _rows(20)})
    assert c is None and "Nifty IT" in why
    c, why = charts.valuation_chart("A-I-information-technology--it-software", None)
    assert c is None and why


def test_every_index_doc_is_a_deep_report():
    assert set(charts.INDEX) <= set(pack.deep_ids())


def test_attach_skips_locked_unwritten_and_held_sections():
    secs = [{"key": "quarter", "locked": True}, {"key": "peer"}, {"key": "val", "writing": True}, {"key": "profit", "held": True}]
    got = {"by_section": {"quarter": [{"id": "q"}], "peer": [{"id": "s"}], "val": [{"id": "v"}], "profit": [{"id": "m"}]},
           "notes": {"peer": ["why"], "quarter": ["why"]}}
    assert charts.attach(secs, got) == 1
    assert "charts" not in secs[0] and "chart_notes" not in secs[0]
    assert secs[1]["charts"] == [{"id": "s"}] and secs[1]["chart_notes"] == ["why"]
    assert "charts" not in secs[2] and "charts" not in secs[3]


class FakeConn:
    def __init__(self, facts, figs):
        self.facts, self.figs = facts, figs

    async def fetchval(self, sql, *a):
        return json.dumps(self.facts) if "doc_facts" in sql else json.dumps(self.figs)

    async def fetch(self, sql, *a):
        return [{"symbol": s, "name": s.title() + " Ltd"} for s in a[0]]


def test_for_doc_builds_each_chart_on_its_section():
    doc_id = "A-I-construction-materials--cement-cement-products"
    figs = {"as_of": "2026-12-18", "companies": {"ULTRACEMCO": {"share_of_value_pct": 50, "market_cap": 5}, "ACC": {"share_of_value_pct": 50, "market_cap": 5}}}
    got = asyncio.run(charts.for_doc(FakeConn(facts_of(doc_id), figs), None, {"doc_id": doc_id, "industry": "Cement & Cement Products"}))
    assert [c["id"] for c in got["by_section"]["quarter"]] == ["quarters"]
    assert [c["id"] for c in got["by_section"]["profit"]] == ["margins"]
    assert got["by_section"]["peer"][0]["x"] == ["Ultracemco Ltd", "Acc Ltd"]
    assert "val" not in got["by_section"] and "val" not in got["notes"]  # cement has no NSE index of its own companies: no chart, nothing to explain
    assert set(got["notes"]) <= {"bs"}                                   # only the KPI trend may explain itself (its filings not read here)


def test_a_chart_whose_builder_fails_is_left_out_without_taking_the_others_with_it(monkeypatch):
    doc_id = "A-I-construction-materials--cement-cement-products"
    figs = {"as_of": "2026-12-18", "companies": {"ULTRACEMCO": {"share_of_value_pct": 50, "market_cap": 5}, "ACC": {"share_of_value_pct": 50, "market_cap": 5}}}

    def broken(*a, **k):
        raise ValueError("a store in a shape the builder does not expect")
    monkeypatch.setattr(charts, "margins_chart", broken)
    got = asyncio.run(charts.for_doc(FakeConn(facts_of(doc_id), figs), None, {"doc_id": doc_id, "industry": "Cement & Cement Products"}))
    assert "profit" not in got["by_section"] and "profit" not in got["notes"]                  # the failed one: out, with nothing claimed
    assert [c["id"] for c in got["by_section"]["quarter"]] == ["quarters"] and got["by_section"]["peer"]   # the others: still drawn


def test_for_doc_is_empty_for_a_doc_without_a_deep_report():
    got = asyncio.run(charts.for_doc(FakeConn({}, {}), None, {"doc_id": "A-I-something-else"}))
    assert got == {"by_section": {}, "notes": {}}


# ------------------------------------------------------------------------------------------------ the real route (Postgres, as in CI)
import uuid  # noqa: E402
from datetime import date  # noqa: E402

import pytest  # noqa: E402

from finlit.auth.service import Ctx  # noqa: E402
from finlit.learn import api as learn_api, figures, loader, tree  # noqa: E402
from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401

BANKS = "A-I-financial-services--banks"


@pytest.mark.integration
async def test_the_full_report_carries_its_charts_only_to_a_reader_its_sections_open_to(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    raw = json.loads((FACTS / f"{BANKS}.json").read_text())
    figs = {"as_of": raw["as_of"], "source": figures.SOURCE, "group": figures.group_of(raw["companies"]), "companies": figures.companies_of(raw["companies"])}
    async with pool.acquire() as conn:      # the night's two rows, as the learn-docs run writes them
        await conn.execute("INSERT INTO doc_figures (doc_id, industry, as_of, figures) VALUES ($1, 'Banks', $2, $3::jsonb) "
                           "ON CONFLICT (doc_id) DO UPDATE SET figures = EXCLUDED.figures", BANKS, date.fromisoformat(raw["as_of"]), json.dumps(figs))
        await conn.execute("INSERT INTO doc_facts (doc_id, level, grp, as_of, facts, fingerprint, digest) VALUES ($1, 'industry', 'Banks', $2, $3::jsonb, '{}', 'x') "
                           "ON CONFLICT (doc_id) DO UPDATE SET facts = EXCLUDED.facts", BANKS, date.fromisoformat(raw["as_of"]), json.dumps(facts_of(BANKS)))
        gold = await learn_api.doc_payload(conn, tree.by_id()[BANKS], "full", Ctx(user_id=str(uuid.uuid4()), plan="gold", plan_key="gold"), record=False)
        out = await learn_api.doc_payload(conn, tree.by_id()[BANKS], "full", Ctx(), record=False)
    by = {s["key"]: s for s in gold["sections"]}
    assert [c["id"] for c in by["quarter"]["charts"]] == ["quarters"]
    assert by["quarter"]["charts"][0]["series"][0]["name"] == "Interest earned"
    assert [c["id"] for c in by["peer"]["charts"]] == ["shares"]
    assert "total income" in by["profit"]["chart_notes"][0]
    assert not any(s.get("charts") or s.get("chart_notes") for s in out["sections"])      # signed out: those sections are locked stubs
