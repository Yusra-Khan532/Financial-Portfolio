"""Task #890 (FinLit AI A14, step a, the fourth chart): a deep report's KPI trend, from the Industry KPI registry's per-company table (A13, #887).
Five quarters of one KPI every company files on one base (a bank's gross NPA), for the largest companies with three filed quarters or more, each
line's newest figure linked to its filing page. A KPI each company prints on its own base is never put side by side."""
import json
import uuid
from datetime import date
from pathlib import Path

import pytest

from finlit.auth.service import Ctx
from finlit.kpireg import registry as KR, service as KS
from finlit.learn import api as learn_api, charts, figures, loader, tree

PDF = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/{}.pdf"


def test_the_kpi_drawn_is_filed_by_every_company_on_one_base():
    assert charts.kpi_pick(KR.BANKS).id == "gnpa"
    for ind in KR.INDUSTRIES:
        k = charts.kpi_pick(ind)
        assert k is None or k.comparable, ind.key                         # never NIM, PCR or credit cost side by side


def _cell(q, v, sym):
    return {"periodEnd": q, "quarter": q, "value": v, "src": None if v is None else
            {"doc": f"{sym}, results for the quarter", "url": PDF.format(sym + q), "page": 7, "date": "2026-10-18", "kind": "results"}}


QS = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]     # the registry table is newest first


def _table(rows):
    return {"asOf": "2026-12-21", "quarters": [{"quarter": f"Q{i}", "periodEnd": q} for i, q in enumerate(QS)],
            "companies": [{"symbol": s, "name": s.title() + " Bank", "kpis": {"gnpa": [_cell(q, v, s) for q, v in zip(QS, vals)]}} for s, vals in rows]}


def test_kpi_chart_draws_the_largest_with_three_filed_quarters_oldest_first_and_links_each_newest_figure():
    t = _table([("AAA", [1.2, 1.3, None, 1.4, 1.5]), ("BBB", [2.0, None, None, None, 2.4]), ("CCC", [3.1, 3.2, 3.3, 3.4, 3.5]),
                ("DDD", [0.5, 0.6, 0.7, 0.8, 0.9]), ("EEE", [4.0, 4.1, 4.2, 4.3, 4.4])])
    c, why = charts.kpi_chart(t, KR.BANKS.kpis[2], ["BBB", "AAA", "CCC", "DDD", "EEE"], "Banks")
    assert why is None and c["id"] == "kpi" and c["kind"] == "line" and c["unit"] == "%"
    assert [s["name"] for s in c["series"]] == ["Aaa Bank", "Ccc Bank", "Ddd Bank"]          # BBB has two quarters: left out; three lines at most
    assert c["x"] == ["Q4", "Q3", "Q2", "Q1", "Q0"]                                         # oldest first
    assert c["series"][0]["values"] == [1.5, 1.4, None, 1.3, 1.2]
    assert [l["href"] for l in c["links"]] == [PDF.format("AAA2026-09-30") + "#page=7", PDF.format("CCC2026-09-30") + "#page=7",
                                                PDF.format("DDD2026-09-30") + "#page=7"]
    assert c["links"][0]["label"].startswith("AAA, results for the quarter, 18 Oct 2026, page 7")
    assert "never worked out by FinLit" in c["note"] and c["source"] and c["asOf"] == "2026-12-21"
    assert [r[0] for r in c["table"]["rows"]] == c["x"]


def test_a_kpi_cell_whose_src_names_another_file_than_its_document_is_drawn_but_not_linked():
    t = _table([("AAA", [1.2, 1.3, 1.4, 1.5, 1.6]), ("BBB", [2.0, 2.1, 2.2, 2.3, 2.4])])
    for r in t["companies"]:
        for c in r["kpis"]["gnpa"]:
            c["document"] = {"link": c["src"]["url"] if r["symbol"] == "AAA" else "https://www.bseindia.com/x/elsewhere.pdf"}
    c, _ = charts.kpi_chart(t, KR.BANKS.kpis[2], ["AAA", "BBB"], "Banks")
    assert [s["name"] for s in c["series"]] == ["Aaa Bank", "Bbb Bank"]                    # both lines drawn
    assert [l["href"] for l in c["links"]] == [PDF.format("AAA2026-09-30") + "#page=7"]     # only the one whose src is its document


def test_kpi_chart_without_three_filed_quarters_says_why_and_without_a_registry_draws_nothing():
    c, why = charts.kpi_chart(_table([("AAA", [1.2, None, None, None, None])]), KR.BANKS.kpis[2], ["AAA"], "Banks")
    assert c is None and "not read yet" in why
    assert charts.kpi_chart(None, KR.BANKS.kpis[2], ["AAA"], "Banks") == (None, None)


BANKS = "A-I-financial-services--banks"
FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"


@pytest.mark.integration
async def test_the_bank_report_carries_the_gross_npa_trend_with_its_filing_links(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    raw = json.loads((FACTS / f"{BANKS}.json").read_text())
    figs = {"as_of": raw["as_of"], "source": figures.SOURCE, "group": figures.group_of(raw["companies"]), "companies": figures.companies_of(raw["companies"])}
    top = [s for s, _ in sorted(((s, c.get("share_of_value_pct") or -1) for s, c in figs["companies"].items()), key=lambda t: -t[1])[:3]]
    async with pool.acquire() as conn:
        # Another file in the same CI shard may have classified these banks otherwise and left the rows (test_portfolio_page_api stores HDFCBANK,
        # ICICIBANK and SBIN as industry "Financial Services"; seen 21 Dec 2026 when the shards were rebalanced): the test sets the Banks rows it
        # needs and puts back whatever was there, so it reads the same with any neighbours.
        had = {r["symbol"]: dict(r) for r in await conn.fetch("SELECT * FROM company_classification WHERE symbol = ANY($1::text[])", top)}
        try:
            await conn.execute("INSERT INTO doc_figures (doc_id, industry, as_of, figures) VALUES ($1, 'Banks', $2, $3::jsonb) "
                               "ON CONFLICT (doc_id) DO UPDATE SET figures = EXCLUDED.figures", BANKS, date.fromisoformat(raw["as_of"]), json.dumps(figs))
            for sym in top:
                await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
                await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, rule_version) "
                                   "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 1)", sym)
                for i, end in enumerate((date(2026, 9, 30), date(2026, 6, 30), date(2026, 3, 31))):
                    await conn.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, link, kind, filed, page, quote, reader) "
                                       "VALUES ($1, 'gnpa', $2, $3, $4, '%', $5, 'Results filing', $6, 9, 'Gross NPA (%) 1.2', 'test-a14-890')",
                                       sym, f"Q{2 - i} FY27", end, 1.0 + i / 10, PDF.format(sym + str(i)), date(2026, 10, 18))
            gold = await learn_api.doc_payload(conn, tree.by_id()[BANKS], "full", Ctx(user_id=str(uuid.uuid4()), plan="gold", plan_key="gold"),
                                               record=False)
            # what the chart code saw, read while the rows are there: a failure then says why the chart is missing instead of "StopIteration"
            ind, level, nse = KR.find("Banks")
            table = await KS.industry_table(conn, ind, level, nse, symbols=top)
            seen = {"quarters": [q["periodEnd"] for q in table.get("quarters") or []],
                    "cells": {r["symbol"]: [(c["periodEnd"], c.get("value")) for c in (r.get("kpis") or {}).get("gnpa", [])]
                              for r in table.get("companies") or []},
                    "direct": await charts.for_doc(conn, None, tree.by_id()[BANKS])}
        finally:        # other tests count the KPI rows and the banks: leave the tables as they were
            await conn.execute("DELETE FROM kpi_rule_values WHERE reader = 'test-a14-890'")
            await conn.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[])", top)
            for row in had.values():                                       # the rows that were there before, exactly as they were
                cols = list(row)
                await conn.execute(f"INSERT INTO company_classification ({', '.join(cols)}) "   # nosec B608 - the table's own column names
                                   f"VALUES ({', '.join(f'${i + 1}' for i in range(len(cols)))})", *row.values())
            await conn.execute("DELETE FROM doc_figures WHERE doc_id = $1", BANKS)
    bs = next((s for s in gold["sections"] if s["key"] == "bs"), None)
    assert bs, f"the bank report has no balance-sheet section: {[s['key'] for s in gold['sections']]}"
    kc = next((c for c in bs.get("charts") or [] if c["id"] == "kpi"), None)
    assert kc, (f"no KPI chart: section {({k: bs.get(k) for k in ('locked', 'writing', 'held')})}, charts {[c['id'] for c in bs.get('charts') or []]}, "
                f"notes {bs.get('chart_notes')}, top {top}, registry {seen}")
    assert kc["title"] == "Gross NPA, five quarters" and len(kc["series"]) == len(top)
    assert all(l["href"].endswith("#page=9") for l in kc["links"]) and len(kc["links"]) == len(top)


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401
