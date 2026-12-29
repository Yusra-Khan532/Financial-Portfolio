"""Task #776 (FinLit AI plan A3): deep reports at every level of NSE's classification.

Before: the fact builder, the nightly live figures and the audit knew only industry docs. A macro sector or sector doc got no live figures and a
basic-industry ("sub") doc, such as Private Sector Bank, would have been filled with its whole parent industry's figures (`industry = $1`).
Now one rule (finlit/learn/groups.py) says which companies each of the 227 docs covers, and every part reads it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from finlit.learn import figures, groups, measures, pack, tree
from test_integration import store  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit  # noqa: E402
import deep_report_facts  # noqa: E402
import deep_report_rank  # noqa: E402

pg = pytest.mark.integration
PRIVATE = "A-B-financial-services--banks--private-sector-bank"
FS_MACRO = "A-M-financial-services"


def _team_full():
    """The docs with a Full report in the team's own pack. tree's full_report also counts a session's hand-written deep report (A3-even-2,
    ranks 228-245, an A3-extra doc's first), so the A3 counts (227 ranked, 63 extra) read the pack's own index."""
    return {k[0] for k in pack._index() if k[1] == "full"}


def _a3_docs():
    team = _team_full()
    return [d for d in tree.by_id().values() if d.get("family") == "A" and d["doc_id"] in team]


# ------------------------------------------------------------------------------------------------------------------------- 1. the groups
def test_the_227_docs_each_name_their_own_group():
    docs = _a3_docs()
    assert len(docs) == 227
    seen = {}
    for d in docs:
        g = groups.of(d)
        assert g["level"] in groups.LEVELS and g["value"], d["doc_id"]
        if g["level"] == "sub":
            assert g["industry"] and g["value"] == d["sub"], d["doc_id"]
        seen.setdefault(g["level"], 0)
        seen[g["level"]] += 1
    assert seen == {"macro": 12, "sector": 22, "industry": 57, "sub": 136}


def test_a_sub_industry_is_never_its_whole_parent_industry():
    g = groups.of(tree.by_id()[PRIVATE])
    cond, args = groups.where(g)
    assert cond == "k.industry = $1 AND k.basic_industry = $2" and args == ["Banks", "Private Sector Bank"]
    assert groups.member(g, {"industry": "Banks", "basic_industry": "Private Sector Bank"})
    assert not groups.member(g, {"industry": "Banks", "basic_industry": "Public Sector Bank"})
    assert not groups.member(g, None)
    m = groups.of(tree.by_id()[FS_MACRO])
    assert groups.where(m) == ("k.macro_sector = $1", ["Financial Services"])
    # an industry doc reads as before task #776, and keeps its doc_figures name
    b = groups.of(tree.by_id()["A-I-financial-services--banks"])
    assert groups.where(b) == ("k.industry = $1", ["Banks"]) and groups.key(b) == "Banks"
    assert groups.key(g) == "sub:Banks/Private Sector Bank" and groups.key(m) == "macro:Financial Services"


def test_a_group_splits_by_the_first_level_down_that_splits_it():
    assert groups.splits(groups.of(tree.by_id()[FS_MACRO])) == ["sector", "industry", "basic_industry"]
    assert groups.splits(groups.of(tree.by_id()[PRIVATE])) == []
    cos = [{"symbol": s, "market_cap": v, "cls_sector": "Financial Services", "cls_industry": i, "basic_industry": b, "pe_ttm": 10.0}
           for s, v, i, b in (("A", 500, "Banks", "Private Sector Bank"), ("B", 300, "Finance", "Non Banking Financial Company (NBFC)"),
                              ("C", 200, "Banks", ""))]
    assert deep_report_facts.split_of(cos, "Financial Services", "sector") is None          # one sector: no split
    sp = deep_report_facts.split_of(cos, "Financial Services", "industry")
    assert [(r["label"], r["companies"]) for r in sp["rows"]] == [("Banks", 2), ("Finance", 1)] and sp["total"] == 3
    sp = deep_report_facts.split_of(cos, "Banks", "basic_industry")
    assert [(r["label"], r["companies"]) for r in sp["rows"]] == [("Private Sector Bank", 1), ("Non Banking Financial Company (NBFC)", 1),
                                                                  ("Not classified", 1)]


def test_a_group_of_banks_and_others_names_both_measures():
    assert measures.of_group(["Banks"]) == measures.LENDER
    assert measures.of_group(["IT - Software", "Software"]) == measures.DEFAULT
    mixed = measures.of_group(["Banks", "Finance", "Insurance"])
    assert "interest earned" in mixed["revenue"] and mixed["lender"]["revenue"] == measures.LENDER["revenue"]
    assert mixed["lender_industries"] == ["Banks"]


def test_the_audit_asks_a_mixed_group_to_say_what_a_banks_revenue_is():
    facts = {"industry": "Financial Services", "measures": measures.of_group(["Banks", "Finance"]), "aggregate": {}, "companies": []}
    doc = {"sections": [{"key": "meth", "lead": "", "body_html": "<p>Net profit attributable to shareholders; P/E over the last four quarters.</p>"}]}
    assert any("interest earned" in e for e in deep_report_audit.bases(doc, facts))
    doc["sections"][0]["body_html"] += "<p>A bank's revenue is its interest earned.</p>"
    assert not any("interest earned" in e for e in deep_report_audit.bases(doc, facts))


def test_the_ranking_is_by_value_then_doc_id_and_counts_each_group_once():
    cls = {"HDFCBANK": {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Banks", "basic_industry": "Private Sector Bank"},
           "SBIN": {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Banks", "basic_industry": "Public Sector Bank"}}
    got = deep_report_rank.rank([{"symbol": "HDFCBANK", "market_cap": 1000}, {"symbol": "SBIN", "market_cap": 600}], cls)
    assert len(got) == 227 and [x["rank"] for x in got] == list(range(1, 228))
    top = [(x["doc_id"], x["value_cr"], x["companies"]) for x in got[:5]]
    assert top == [("A-I-financial-services--banks", 1600, 2), ("A-M-financial-services", 1600, 2), ("A-S-financial-services", 1600, 2),
                   (PRIVATE, 1000, 1), ("A-B-financial-services--banks--public-sector-bank", 600, 1)]
    assert next(x for x in got if x["doc_id"] == "A-I-financial-services--banks")["deep"]


def test_the_ranking_file_is_in_the_repository_and_names_every_doc_once():
    text = (Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "A3-RANKING.md").read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| ") and "`" in line]
    ids = [line.split("`")[1] for line in rows if line.split("|")[2].strip() in ("odd", "even")]
    assert len(ids) == 227 and set(ids) == {d["doc_id"] for d in _a3_docs()}
    # task #862: A3-extra, the family-A docs with no Full report yet, ranked 228 and up for the pipeline (queue "auto"), each once
    extra = [line.split("`")[1] for line in rows if line.split("|")[2].strip() == "auto"]
    assert len(extra) == len(set(extra)) and not set(extra) & set(ids)
    # each had no Full report in the team's pack (a session's hand-written deep report is its first)
    team = _team_full()
    assert set(extra) <= {d["doc_id"] for d in tree.by_id().values() if d.get("family") == "A" and d["doc_id"] not in team}


# ---------------------------------------------------------------------------------------------------------- 2. the night, by level
async def _seed(conn):
    rows = [("T776HDFC", 1000.0, "Banks", "Private Sector Bank", 10.0), ("T776SBI", 600.0, "Banks", "Public Sector Bank", 8.0),
            ("T776NBFC", 400.0, "Finance", "Non Banking Financial Company (NBFC)", 20.0)]
    for sym, cap, ind, basic, pe in rows:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
        await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                              VALUES ($1, 'T776 Macro', 'T776 Sector', $2, $3, 'test', 1)
                              ON CONFLICT (symbol) DO UPDATE SET macro_sector = EXCLUDED.macro_sector, sector = EXCLUDED.sector,
                              industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry""", sym, "T776 " + ind, basic)
        await conn.execute("""INSERT INTO scores (symbol, statement, model, name, market_cap, pe, pb, dividend_yield, return_1y, metrics, updated_at)
                              VALUES ($1, 'consolidated', 'v1', $1, $2, $3, 2.0, 1.0, 5.0, '{}'::jsonb, '2026-12-18 10:00+00')
                              ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap, pe = EXCLUDED.pe""", sym, cap, pe)


@pg
async def test_the_night_counts_each_levels_own_companies(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        try:
            def grp(level, **kw):
                return groups.of(dict({"level": level}, **kw))
            macro = await figures.compute(conn, "", grp("macro", name="T776 Macro"))
            sector = await figures.compute(conn, "", grp("sector", name="T776 Sector"))
            ind = await figures.compute(conn, "T776 Banks")
            sub = await figures.compute(conn, "", grp("sub", industry="T776 Banks", sub="Private Sector Bank", name="Private Sector Bank"))
            other = await figures.compute(conn, "", grp("sub", industry="T776 Finance", sub="Private Sector Bank"))
            assert set(macro["companies"]) == set(sector["companies"]) == {"T776HDFC", "T776SBI", "T776NBFC"}
            assert macro["group"]["total_value_cr"] == 2000
            assert set(ind["companies"]) == {"T776HDFC", "T776SBI"} and ind["group"]["total_value_cr"] == 1600
            assert set(sub["companies"]) == {"T776HDFC"} and sub["group"]["total_value_cr"] == 1000
            assert sub["companies"]["T776HDFC"]["share_of_value_pct"] == 100.0
            assert other is None            # a basic industry under another industry is not this one
        finally:
            await conn.execute("DELETE FROM scores WHERE symbol LIKE 'T776%'")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'T776%'")


@pg
async def test_the_loader_reads_a_sub_docs_own_group(store, monkeypatch):  # noqa: F811
    from finlit.learn import loader
    seen = []

    async def fake(conn, industry, group=None):
        seen.append((industry, group))
        return None

    monkeypatch.setattr(figures, "compute", fake)
    async with store.pool.acquire() as conn:
        await loader._figures_for(conn, PRIVATE)
    assert seen[0][1]["level"] == "sub" and seen[0][1]["value"] == "Private Sector Bank" and seen[0][1]["industry"] == "Banks"


def test_a_fact_file_of_the_pilot_still_reads_with_its_own_basis():
    facts = json.loads((Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / "A-I-financial-services--banks.json").read_text("utf-8"))
    assert facts["measures"]["revenue"] == measures.LENDER["revenue"]


# ------------------------------------------------------------------------------------- 3. a company listed twice counts once
def test_a_company_under_its_bse_code_and_its_nse_symbol_counts_once():
    rows = [{"symbol": "543971", "isin": "INE0Q0001", "market_cap": 3127.0, "pe": 20.0, "return_1y": 5.0},
            {"symbol": "BONDADA", "isin": "INE0Q0001", "market_cap": 2657.0, "pe": 20.0, "return_1y": 5.0},
            {"symbol": "OTHER", "isin": "INE0Q0002", "market_cap": 1000.0, "pe": 10.0, "return_1y": -2.0},
            {"symbol": "NOISIN", "isin": None, "market_cap": 500.0}]
    assert measures.listed_twice(rows) == {"543971": "BONDADA"}          # the NSE symbol is kept, whatever the values say
    g = figures.group_of(rows)
    assert g["companies"] == 3 and g["total_value_cr"] == 4157 and g["rose_1y"] == 1 and g["fell_1y"] == 1
    c = figures.companies_of(rows)
    assert c["543971"]["share_of_value_pct"] is None and c["BONDADA"]["share_of_value_pct"] == 63.9


@pg
async def test_the_night_counts_a_company_listed_twice_once(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        try:
            for sym, cap in (("T776BSE1", 3127.0), ("T776NSE1", 2657.0)):
                await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
                await conn.execute("""INSERT INTO company_classification (symbol, isin, macro_sector, sector, industry, basic_industry, source, rule_version)
                                      VALUES ($1, 'INE776TWICE', 'T776 M', 'T776 S', 'T776 Twice', 'T776 B', 'test', 1)
                                      ON CONFLICT (symbol) DO UPDATE SET isin = EXCLUDED.isin, industry = EXCLUDED.industry""", sym)
                await conn.execute("""INSERT INTO scores (symbol, statement, model, name, market_cap, pe, metrics, updated_at)
                                      VALUES ($1, 'consolidated', 'v1', $1, $2, 15.0, '{}'::jsonb, '2026-12-18 10:00+00')
                                      ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap""", sym, cap)
            got = await figures.compute(conn, "T776 Twice")
            # neither symbol is all digits here, so the larger value is kept
            assert got["group"]["companies"] == 1 and got["group"]["total_value_cr"] == 3127
            assert got["companies"]["T776NSE1"]["share_of_value_pct"] is None
        finally:
            await conn.execute("DELETE FROM scores WHERE symbol LIKE 'T776%'")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'T776%'")


def test_a_splits_values_leave_out_a_company_inside_anothers_results():
    cos = [{"symbol": "ULTRACEMCO", "market_cap": 300, "cls_sector": "Construction Materials", "pe_ttm": 40.0},
           {"symbol": "GRASIM", "market_cap": 200, "cls_sector": "Construction Materials", "pe_ttm": 30.0},
           {"symbol": "TATASTEEL", "market_cap": 500, "cls_sector": "Metals & Mining", "pe_ttm": 20.0}]
    sp = deep_report_facts.split_of(cos, "Commodities", "sector")
    rows = {r["label"]: r for r in sp["rows"]}
    assert rows["Construction Materials"]["companies"] == 2 and rows["Construction Materials"]["value_cr"] == 300
    assert rows["Construction Materials"]["left_out_of_value"] == ["GRASIM"] and rows["Metals & Mining"]["share_of_value_pct"] == 62.5


# --------------------------------------------------------------------- 4. tool fixes found by the batch 1 writers
def test_the_converter_never_moves_the_day_a_kept_sentence_is_of_and_reads_ampersand_names():
    import deep_report_live as live
    h = "<p>The highest P/E is 90.1× (prices of 18 Dec 2026). Figures as of 18 Dec 2026.</p>"
    out = live.mark_date(h, "2026-12-18")
    assert "prices of 18 Dec 2026)" in out and out.count('data-lv="d"') == 1
    assert "Larsen &amp; Toubro" in live.Facts.names_of("Larsen & Toubro Ltd")


def test_the_audit_refuses_a_moving_date_in_a_kept_sentence():
    doc = {"sections": [{"key": "peer", "lead": "", "body_html": '<p>The highest is X (prices of <span class="lv" data-lv="d">18 Dec 2026</span>).</p>'}]}
    assert deep_report_audit.frozen_dates(doc)
    assert "worth" in deep_report_audit.GENERIC


def test_a_label_that_shares_another_levels_name_is_a_real_part_of_the_split():
    cos = [{"symbol": "LT", "market_cap": 500, "cls_sector": "Construction", "cls_industry": "Construction"},
           {"symbol": "SIEMENS", "market_cap": 300, "cls_sector": "Capital Goods", "cls_industry": "Electrical Equipment"},
           {"symbol": "X", "market_cap": 10, "cls_sector": None, "cls_industry": None}]
    sp = deep_report_facts.split_of(cos, "Industrials", "sector")
    assert [(r["label"], r["companies"]) for r in sp["rows"]] == [("Construction", 1), ("Capital Goods", 1), ("Not classified", 1)]


def test_a3_extra_ranks_the_groups_with_no_full_report_the_same_way():
    """Task #862: rank(..., extra=True) is the same rule over the 63 family-A docs with a Quick view only."""
    got = deep_report_rank.rank([{"symbol": "HDFCBANK", "market_cap": 1000}], {}, extra=True)
    team = _team_full()
    want = {d["doc_id"] for d in tree.by_id().values() if d.get("family") == "A" and d["doc_id"] not in team}
    assert {x["doc_id"] for x in got} == want and len(got) == 63 and [x["rank"] for x in got] == list(range(1, 64))
