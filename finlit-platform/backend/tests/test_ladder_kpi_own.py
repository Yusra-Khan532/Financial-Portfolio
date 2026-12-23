"""OWN-AI (the coordinator's go, 23 Dec 2026; #873): with no model, the Industry KPI registry (#763/#887: each company's KPIs from its
filings, each value with its filing, date and page) is read when the question names a registry measure and companies or one industry with a
registry table; the figures come first, cited. What the registry does not hold is said plainly (unheld). M6-05 is a must-pass fixture against
seeded rows (private banks' CASA ratios and how they changed), never live data."""
from __future__ import annotations

import time
from datetime import date

from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

from finlit.ask import ladder
from finlit.mcp.gateway import ToolError

M6_05 = "Which private banks have the highest CASA ratio, and how has it changed over the last four quarters?"
DECK = {"kind": "Investor presentation", "filed": "2026-10-20", "page": 12, "link": "https://example.invalid/deck.pdf"}
LATEST = {"HDFCBANK": (34.1, "Q2 FY27"), "ICICIBANK": (39.2, "Q2 FY27"), "KOTAKBANK": (42.3, "Q2 FY27"), "AXISBANK": (40.1, "Q1 FY27"),
          "SBIN": (39.9, "Q2 FY27")}                     # SBI is a public sector bank: never among "private banks"
SERIES = {"KOTAKBANK": [42.3, 42.9, 43.4, 44.1], "AXISBANK": [40.1, 40.6, 41.2, 41.5], "ICICIBANK": [39.2, 38.8, 38.4, 39.0],
          "HDFCBANK": [34.1, 34.8, 35.3, 36.0]}
QUARTERS = ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26"]


def _v(value, period):
    return {"value": value, "unit": "%", "period": period, "source": "filing", "asPrinted": f"{value} %", "document": DECK}


def _industry():
    return {"industry": "Banks", "key": "banks", "measures": [{"measure": "casa", "label": "CASA ratio", "unit": "%"}],
            "companies": [{"symbol": s, "values": {"casa": _v(v, p)}} for s, (v, p) in LATEST.items()]}


def _company(sym):
    qs = QUARTERS[1:] if sym == "AXISBANK" else QUARTERS
    return {"symbol": sym, "industry": "Banks", "measures": [{"measure": "casa", "label": "CASA ratio", "unit": "%",
                                                              "values": [_v(v, q) for v, q in zip(SERIES[sym], qs)]}]}


class GW:
    def __init__(self, held=True, signed_in=True):
        self.calls, self.held, self.signed_in = [], held, signed_in

    async def json(self, path, params=None, **k):
        self.calls.append(path)
        if path.startswith("/api/kpis/"):
            if not self.signed_in:
                raise ToolError("Sign in to see this.")
            if path == "/api/kpis/industry/banks":
                return _industry() if self.held else {"industry": "Banks", "key": "banks", "measures": [], "companies": []}
            return _company(path.rsplit("/", 1)[1]) if self.held else {"symbol": path.rsplit("/", 1)[1], "measures": []}
        if path == "/api/learn/ai":
            return {"found": False}
        return {"pieces": []}


# ------------------------------------------------------------------------------------------------ pure
def test_the_measures_and_periods_asked():
    assert ladder.kpi_measures(M6_05) == ["casa"] and ladder.kpi_periods(M6_05) == 4
    assert ladder.kpi_measures("What is HDFC Bank's net interest margin and gross NPA?") == ["nim", "gnpa"]
    assert ladder.kpi_periods("What is HDFC Bank's CASA ratio?") == 1 and ladder.kpi_periods("How has its CASA ratio changed?") == 4
    assert ladder.kpi_measures("What is ROE?") == [] and ladder.kpi_measures("Tell me about banks") == []


def test_a_ranking_is_sorted_among_the_sub_group_with_an_older_period_said_so():
    only = ladder.doc_symbols("/learn/sectors/financial-services/banks/private-sector-bank")
    assert {"HDFCBANK", "ICICIBANK", "KOTAKBANK", "AXISBANK", "J&KBANK"} <= set(only) and "SBIN" not in only
    lines, order = ladder.kpi_ranking_lines(_industry(), "casa", only=only)
    assert order == ["KOTAKBANK", "AXISBANK", "ICICIBANK", "HDFCBANK"]
    assert lines[0].startswith("- 1. KOTAKBANK, CASA ratio: 42.3% (Q2 FY27) [Investor presentation, 2026-10-20, p.12]")
    assert "(an earlier period than Q2 FY27)" in lines[1] and "earlier period" not in lines[0]
    assert ladder.kpi_ranking_lines(_industry(), "casa", low=True)[1][0] == "HDFCBANK"


# ------------------------------------------------------------------------------------------------ the ladder, with no model
async def test_m6_05_private_banks_casa_ranked_and_how_it_changed_from_seeded_rows():
    gw = GW()
    got = await ladder.no_model(gw, M6_05, intro=ladder.DATA_INTRO_NO_MODEL)
    t = got["text"]
    assert got["rung"] == "data" and "holds nothing on CASA ratio" not in t
    assert t.index("From FinLit's KPI registry") < t.index("1. KOTAKBANK")
    assert "Ranked by CASA ratio among Private Sector Bank, latest period each:" in t and "SBIN" not in t
    ranked = [x.split(".")[1].split(",")[0].strip() for x in t.splitlines() if x.startswith("- ") and ". " in x[:6]]
    assert ranked == ["KOTAKBANK", "AXISBANK", "ICICIBANK", "HDFCBANK"]
    series = next(x for x in t.splitlines() if x.startswith("- KOTAKBANK, CASA ratio:"))
    assert series.count("[Investor presentation, 2026-10-20, p.12]") == 4 and "44.1% (Q3 FY26)" in series   # four quarters, each cited
    assert sorted(p.rsplit("/", 1)[1] for p in gw.calls if p.startswith("/api/kpis/company/")) == ["AXISBANK", "ICICIBANK", "KOTAKBANK"]


async def test_nothing_held_or_not_signed_in_says_plainly_the_registry_holds_nothing_on_the_measure():
    for gw in (GW(held=False), GW(signed_in=False)):
        got = await ladder.no_model(gw, M6_05, intro=ladder.DATA_INTRO_NO_MODEL)
        assert "From FinLit's KPI registry" not in got["text"] and "CASA ratio: " not in got["text"]       # no figure, none invented
        assert got["rung"] == "have" or "holds nothing on CASA ratio" in got["text"]                    # said plainly


async def test_companies_named_read_their_own_tables_and_a_question_with_no_measure_reads_none():
    gw = GW()
    reads = await ladder._quick_reads(gw, "How has HDFC Bank's CASA ratio changed?", ["HDFCBANK"], until=time.monotonic() + 5)
    lines, _ = ladder.facts_of(reads, "How has HDFC Bank's CASA ratio changed?")
    assert "/api/kpis/company/HDFCBANK" in gw.calls and "/api/kpis/industry/banks" not in gw.calls
    assert any(x.startswith("- HDFCBANK, CASA ratio: 34.1% (Q2 FY27)") for x in lines)
    gw = GW()
    await ladder._quick_reads(gw, "Tell me about the banking industry", [], until=time.monotonic() + 5)
    assert not [p for p in gw.calls if p.startswith("/api/kpis/")]


# ------------------------------------------------------------------------------------------------ the whole route, as members
@pg
async def test_signed_in_members_get_the_registrys_ranking_with_filing_and_page(app, ingested):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        await c.execute("DELETE FROM company_kpis WHERE quote = 'own-ai-kpi-test'")
        for sym, vals in SERIES.items():
            qs = QUARTERS[1:] if sym == "AXISBANK" else QUARTERS
            for v, q, end in zip(vals, qs, (date(2026, 9, 30), date(2026, 6, 30), date(2026, 3, 31), date(2025, 12, 31))):
                if sym == "AXISBANK":
                    end = {"Q1 FY27": date(2026, 6, 30), "Q4 FY26": date(2026, 3, 31), "Q3 FY26": date(2025, 12, 31)}[q]
                await c.execute("INSERT INTO company_kpis (symbol, industry, measure, period, period_end, value, unit, value_std, unit_std, source, "
                                "link, kind, filed, page, quote) VALUES ($1, 'banks', 'casa', $2, $3, $4, '%', $4, '%', 'filing', $5, "
                                "'Investor presentation', $6, 12, 'own-ai-kpi-test')", sym, q, end, v, f"https://example.invalid/{sym}.pdf",
                                date(2026, 10, 20))
    try:
        texts = {}
        for plan in ("gold", "free"):
            m = await signed_in(app, f"kpi-{plan}@example.com", plan=plan)
            r, ev = await ask(m, M6_05)
            texts[plan] = "".join(d["text"] for e, d in ev if e == "text")
            assert r.status_code == 200, texts[plan][:300]
        for plan, t in texts.items():
            assert "1. KOTAKBANK, CASA ratio: 42.3% (Q2 FY27) [Investor presentation, 2026-10-20, p.12]" in t, (plan, t[:1500])
            assert "SBIN" not in t
        reg = [x for x in texts["gold"].splitlines() if "KPI registry" in x]
        assert reg == [x for x in texts["free"].splitlines() if "KPI registry" in x]          # the same for every plan (the route's rule)
    finally:
        async with app.state.store.pool.acquire() as c:
            await c.execute("DELETE FROM company_kpis WHERE quote = 'own-ai-kpi-test'")
