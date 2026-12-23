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


# ------------------------------------------------------------------------------------------------ the company-by-company charts (five a report)
CEMENT = "A-I-construction-materials--cement-cement-products"


def test_growth_chart_is_each_companys_revenue_on_the_same_quarter_a_year_earlier():
    f = facts_of(CEMENT)
    c, why = charts.growth_chart(f, {"ULTRACEMCO": "UltraTech Cement Ltd"}, "")
    assert why is None and c["kind"] == "rank" and c["id"] == "growth"
    first = f["results_top"][0]
    assert c["x"][0] == "UltraTech Cement Ltd" and first["symbol"] == "ULTRACEMCO"
    assert c["series"][0]["values"][0] == round(100 * (first["revenue"][4] / first["revenue"][0] - 1), 1)
    assert len(c["x"]) <= charts.TOP_RANK and c["title"] == "Revenue growth by company, Jul–Sep 2026 on Jul–Sep 2025"
    qs = f["quarter_sums"]
    assert c["ref"] == {"label": "The largest companies together", "value": round(100 * (qs["revenue"][4] / qs["revenue"][0] - 1), 1)}
    same_numbers(c)
    banks, _ = charts.growth_chart(facts_of("A-I-financial-services--banks"), {}, "all")
    assert banks["title"].startswith("Interest earned growth by company")


def test_growth_chart_leaves_out_a_company_whose_quarters_are_not_a_year_apart_or_included_in_another():
    f = facts_of(CEMENT)
    r0 = f["results_top"][0]
    f["results_top"][0] = dict(r0, quarters=["Jun 2025"] + r0["quarters"][1:])     # not a year apart: left out, never a wrong growth rate
    f["left_out"] = [f["results_top"][1]["symbol"]]                                 # inside another listed company's figures: left out
    c, _ = charts.growth_chart(f, {}, "")
    assert r0["symbol"] not in c["x"] and f["results_top"][1]["symbol"] not in c["x"]
    c, why = charts.growth_chart({"results_top": f["results_top"][:2]}, {}, "")
    assert c is None and "fewer than three" in why


def test_company_margins_chart_is_operating_profit_over_revenue_and_not_for_a_lender():
    f = facts_of(CEMENT)
    c, why = charts.company_margins_chart(f, {}, "")
    assert why is None and c["id"] == "company_margins" and c["title"] == "Operating margin by company, Jul–Sep 2026"
    assert charts._qwords("Dec 2025") == "Oct–Dec 2025" and charts._qwords("Mar 2026") == "Jan–Mar 2026" and charts._qwords("FY26") == "FY26"
    r = f["results_top"][0]
    assert c["series"][0]["values"][0] == round(100 * r["operating_profit"][4] / r["revenue"][4], 1)
    drawn = [x for x in f["results_top"] if x["symbol"] in c["x"]]
    assert c["ref"]["value"] == round(100 * sum(x["operating_profit"][4] for x in drawn) / sum(x["revenue"][4] for x in drawn), 1)
    same_numbers(c)
    assert charts.company_margins_chart(facts_of("A-I-financial-services--banks"), {}, "all") == (None, None)   # the margins note says why


def test_a_non_bank_lender_group_draws_no_margin_chart_and_says_why():
    """The coordinator, 22 Dec 2026: NBFCs, housing finance, microfinance and financial institutions would show 70-99% operating margins on
    the before-interest quarters still stored for them (IRFC 99.4%, a withheld margin): no margin chart, the reason once."""
    for doc_id in ("A-B-financial-services--finance--non-banking-financial-company", "A-B-financial-services--finance--housing-finance-company",
                   "A-B-financial-services--finance--financial-institution", "A-B-financial-services--finance--microfinance-institutions",
                   "A-I-financial-services--finance"):
        d = tree.by_id()[doc_id]
        got = asyncio.run(charts.for_doc(FakeConn(facts_of(doc_id), FIGS3), None, {"doc_id": doc_id, "industry": d.get("industry"), "name": d.get("name")}))
        assert "profit" not in got["by_section"], doc_id                       # neither the five quarters nor the company chart
        assert got["notes"]["profit"] == [charts.FINANCE_MARGINS], doc_id      # one reason, never repeated
        assert "after interest" in charts.FINANCE_MARGINS
        assert [c["id"] for c in got["by_section"]["quarter"]][0] == "quarters"   # the other charts stay


def test_pe_chart_is_the_reports_basis_and_a_loss_or_tiny_profit_is_nm_never_a_bar():
    figs = {"as_of": "2026-12-18", "group": {"median_pe_ttm": 9.4},
            "companies": {"A": {"market_cap": 900000, "pe_ttm": 16.8}, "B": {"market_cap": 800000, "pe_ttm": 20.2},
                          "C": {"market_cap": 700000, "pe_ttm": None},             # a loss over the four quarters
                          "D": {"market_cap": 600000, "pe_ttm": -4.0},
                          "T": {"market_cap": 500, "pe_ttm": 900.0},                # profit ₹0.56 Cr: under ₹1 Cr, n.m.
                          "E": {"market_cap": 400000, "pe_ttm": 11.1}}}
    c, why = charts.pe_chart(figs, {"C": "Loss Ltd", "T": "Tiny Ltd"})
    assert why is None and c["x"] == ["A", "B", "E"] and c["series"][0]["values"] == [16.8, 20.2, 11.1] and c["unit"] == "×"
    assert c["ref"] == {"label": "The group's median", "value": 9.4}
    assert "n.m. (not meaningful, so not drawn): Loss Ltd, D, Tiny Ltd" in c["note"] and "under ₹1 Cr" in c["note"]
    assert "Market value over the last four quarters' profit attributable to shareholders" in c["note"]
    same_numbers(c)
    c, why = charts.pe_chart({"companies": {"A": {"market_cap": 1000, "pe_ttm": 5}}}, {})
    assert c is None and "fewer than three" in why


def test_a_quarter_blanked_as_a_provider_copy_is_never_drawn_and_is_named():
    f = facts_of(CEMENT)
    r1 = f["results_top"][1]
    rev = list(r1["revenue"]); rev[0] = None                     # #907: the store blanks a quarter that copies another (results_of)
    op = list(r1["operating_profit"]); op[4] = None
    f["results_top"][1] = dict(r1, revenue=rev, operating_profit=op)
    g, _ = charts.growth_chart(f, {r1["symbol"]: "Copied Ltd"}, "")
    m, _ = charts.company_margins_chart(f, {r1["symbol"]: "Copied Ltd"}, "")
    for c in (g, m):
        assert "Copied Ltd" not in c["x"] and None not in c["series"][0]["values"]      # dropped, never interpolated
        assert "Left out" in c["note"] and "Copied Ltd" in c["note"] and "repeated another quarter's figures" in c["note"]
        assert len(c["x"]) == charts.TOP_RANK                                           # the next company takes its place
        same_numbers(c)


def test_one_bar_of_each_new_chart_recomputed_from_the_stores_matches_its_table_and_label():
    f = facts_of(CEMENT)
    raw = json.loads((FACTS / f"{CEMENT}.json").read_text())
    from finlit.learn import figures as F
    figs = {"as_of": raw["as_of"], "group": F.group_of(raw["companies"]), "companies": F.companies_of(raw["companies"])}
    names = {c["symbol"]: c["name"] for c in raw["companies"]}
    r = next(x for x in f["results_top"] if x["symbol"] == "SHREECEM")
    co = next(c for c in raw["companies"] if c["symbol"] == "SHREECEM")
    want = {"growth": round(100 * (r["revenue"][4] / r["revenue"][0] - 1), 1),
            "company_margins": round(100 * r["operating_profit"][4] / r["revenue"][4], 1),
            "pe": round(co["market_cap"] / co["ttm_net_profit"], 1),
            "returns": round(co["return_1y"], 1)}
    built = {"growth": charts.growth_chart(f, names, "")[0], "company_margins": charts.company_margins_chart(f, names, "")[0],
             "pe": charts.pe_chart(figs, names)[0], "returns": charts.returns_chart(figs, names)[0]}
    for cid, c in built.items():
        i = c["x"].index(names["SHREECEM"])                       # the label is the company's own name
        assert c["series"][0]["values"][i] == want[cid], cid       # the bar
        assert c["table"]["rows"][i] == [names["SHREECEM"], want[cid]], cid   # its table row, the same number beside the same label
        assert c["asOf"] == raw["as_of"], cid                     # the source date is the figures' own date


def test_returns_chart_keeps_the_sign_and_the_median():
    c, why = charts.returns_chart(FIGS3, {"ULTRACEMCO": "UltraTech Cement Ltd"})
    assert why is None and c["x"][0] == "UltraTech Cement Ltd" and c["series"][0]["values"] == [4.4, -36.3, -33.9]
    assert c["ref"]["value"] == -25.4 and c["source"] and c["asOf"] == "2026-12-18"
    same_numbers(c)
    c, why = charts.returns_chart(None, {})
    assert c is None and why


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


FIGS3 = {"as_of": "2026-12-18", "group": {"median_pe_ttm": 24.5, "median_return_1y": -25.4},
         "companies": {"ULTRACEMCO": {"share_of_value_pct": 50, "market_cap": 350000, "pe_ttm": 40.4, "return_1y": 4.4},
                       "ACC": {"share_of_value_pct": 30, "market_cap": 34000, "pe_ttm": 23.6, "return_1y": -33.9},
                       "AMBUJACEM": {"share_of_value_pct": 20, "market_cap": 120000, "pe_ttm": 30.5, "return_1y": -36.3}}}


def test_for_doc_builds_each_chart_on_its_section():
    doc_id = "A-I-construction-materials--cement-cement-products"
    got = asyncio.run(charts.for_doc(FakeConn(facts_of(doc_id), FIGS3), None, {"doc_id": doc_id, "industry": "Cement & Cement Products"}))
    assert [c["id"] for c in got["by_section"]["quarter"]] == ["quarters", "growth"]
    assert [c["id"] for c in got["by_section"]["profit"]] == ["margins", "company_margins"]
    assert [c["id"] for c in got["by_section"]["peer"]] == ["shares", "returns"]
    assert got["by_section"]["peer"][0]["x"] == ["Ultracemco Ltd", "Acc Ltd", "Ambujacem Ltd"]
    assert [c["id"] for c in got["by_section"]["val"]] == ["pe"]       # cement has no NSE index of its own companies: no valuation chart,
    assert "val" not in got["notes"]                                   # and nothing to explain about it
    assert set(got["notes"]) <= {"bs"}                                 # only the KPI trend may explain itself (its filings not read here)
    assert sum(len(v) for v in got["by_section"].values()) >= 5        # the plan's row: five charts or more a report


def test_a_chart_whose_builder_fails_is_left_out_without_taking_the_others_with_it(monkeypatch):
    doc_id = "A-I-construction-materials--cement-cement-products"
    figs = {"as_of": "2026-12-18", "companies": {"ULTRACEMCO": {"share_of_value_pct": 50, "market_cap": 5}, "ACC": {"share_of_value_pct": 50, "market_cap": 5}}}

    def broken(*a, **k):
        raise ValueError("a store in a shape the builder does not expect")
    monkeypatch.setattr(charts, "margins_chart", broken)
    got = asyncio.run(charts.for_doc(FakeConn(facts_of(doc_id), figs), None, {"doc_id": doc_id, "industry": "Cement & Cement Products"}))
    assert [c["id"] for c in got["by_section"]["profit"]] == ["company_margins"] and "profit" not in got["notes"]   # the failed one: out, nothing claimed
    assert [c["id"] for c in got["by_section"]["quarter"]] == ["quarters", "growth"] and got["by_section"]["peer"]   # the others: still drawn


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
    assert [c["id"] for c in by["quarter"]["charts"]] == ["quarters", "growth"]
    assert by["quarter"]["charts"][0]["series"][0]["name"] == "Interest earned"
    assert by["quarter"]["charts"][1]["title"].startswith("Interest earned growth by company")
    assert [c["id"] for c in by["peer"]["charts"]] == ["shares", "returns"]
    assert [c["id"] for c in by["val"]["charts"]] == ["pe"]       # no saved index valuation in a test: the P/E chart only
    assert "total income" in by["profit"]["chart_notes"][0] and not by["profit"].get("charts")   # a bank: no margin charts, the reason once
    assert sum(len(s.get("charts") or []) for s in gold["sections"]) >= 5
    assert not any(s.get("charts") or s.get("chart_notes") for s in out["sections"])      # signed out: those sections are locked stubs
