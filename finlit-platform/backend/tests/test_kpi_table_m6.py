"""M6 industry KPI tables (B3, 22 Dec 2026; ask/kpitable.py): a comparable KPI for several companies of one industry, or for an NSE group chosen
by size or by the KPI's newest filed figure, from FinLit's KPI registry. Only filed cells, each with its filing and page; a blank gives its reason;
a measure the registry does not hold sends the question to the written answer. The 20 Dec run's M6 prompts are the cases."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from finlit.ask import kpitable as KT
from finlit.kpireg import registry as R
from finlit.kpireg import service as KS

M6_04 = "What is the realisation per tonne and cost per tonne for UltraTech Cement, Ambuja Cements and Shree Cement in the latest quarter?"
M6_05 = "Which private banks have the highest CASA ratio, and how has it changed over the last four quarters?"
M6_06 = "Compare gross and net NPA of the five largest public sector banks over the last five quarters."
BANKS = next(i for i in R.INDUSTRIES if i.key == "banks")
TODAY = date(2026, 12, 22)
ENDS = [date(2026, 9, 30), date(2026, 6, 30), date(2026, 3, 31), date(2025, 12, 31), date(2025, 9, 30)]
LABEL = {date(2026, 9, 30): "Q2 FY27", date(2026, 6, 30): "Q1 FY27", date(2026, 3, 31): "Q4 FY26", date(2025, 12, 31): "Q3 FY26",
         date(2025, 9, 30): "Q2 FY26"}


def test_the_m6_prompts_are_read_as_tables():
    assert KT.asks_table(M6_05) and KT.group_of(M6_05)[:3] == ("basic_industry", "Private Sector Bank", "private sector banks")
    assert KT.quarters_asked(M6_05) == 4 and KT.order_asked(M6_05) == ("high", None)
    assert KT.asks_table(M6_06) and KT.group_of(M6_06)[:3] == ("basic_industry", "Public Sector Bank", "public sector banks")
    assert KT.quarters_asked(M6_06) == 5 and KT.order_asked(M6_06) == ("size", 5)
    assert KT.norm(M6_06).startswith("compare gross npa and net npa of")             # "gross and net NPA" is both KPIs


@pytest.mark.parametrize("q, n", [("CASA of HDFC Bank and ICICI Bank", 1), ("CASA of HDFC Bank and ICICI Bank in the latest quarter", 1),
                                  ("CASA of HDFC Bank and ICICI Bank over the last three quarters", 3),
                                  ("How has the CASA ratio of HDFC Bank and ICICI Bank changed?", 4)])
def test_quarters_asked(q, n):
    assert KT.quarters_asked(q) == n


@pytest.mark.parametrize("q", ["Why do private banks have a higher CASA ratio?", "Should I buy the bank with the highest CASA?",
                               "What will the CASA ratio of private banks be next year?", "What does CASA ratio mean for banks?",
                               "Which private banks are the best?"])
def test_anything_beyond_the_figures_is_not_a_table(q):
    assert not KT.asks_table(q)


def test_a_measure_the_registry_does_not_hold_leaves_a_word_unanswered():
    rest = KT.norm(M6_04).replace("ultratech cement", " ").replace("ambuja cements", " ").replace("shree cement", " ")
    assert "cost" in KT.leftover(M6_04, ["realisation"], rest)                        # cost per tonne: not in the registry, so no half card
    assert KT.leftover(M6_06, ["gnpa", "nnpa"], KT.norm(M6_06)) == []
    assert KT.leftover(M6_05, ["casa"], KT.norm(M6_05)) == []


def _v(sym, kpi, end, value, page=6, kind="Results filing"):
    return {"id": hash((sym, kpi, end)) % 10_000, "symbol": sym, "kpi": kpi, "period": LABEL[end], "period_end": end, "value": value, "unit": "%",
            "basis": None, "link": f"https://www.nseindia.com/{sym.lower()}-{end.isoformat()}.pdf", "kind": kind,
            "filed": date(end.year + (end.month == 12), end.month % 12 + 1, 18), "page": page, "quote": f"{kpi.upper()} {value}%",
            "made_at": datetime(2026, 12, 1, tzinfo=timezone.utc), "source": "rules"}


def _block(companies, values):
    return {"kpis": R.public(BANKS)["kpis"], **KS.table(BANKS, companies, values, [], {}, TODAY)}


PRIVATE = [{"symbol": s, "name": n, "basic_industry": "Private Sector Bank"} for s, n in
           (("HDFCBANK", "HDFC Bank Ltd"), ("ICICIBANK", "ICICI Bank Ltd"), ("AXISBANK", "Axis Bank Ltd"), ("KOTAKBANK", "Kotak Mahindra Bank Ltd"),
            ("IDFCFIRSTB", "IDFC First Bank Ltd"), ("YESBANK", "Yes Bank Ltd"), ("RBLBANK", "RBL Bank Ltd"))]
CASA = {"HDFCBANK": [34.0, 34.5, 35.1, 35.6], "ICICIBANK": [36.1, 36.5, 38.4, 38.7], "AXISBANK": [36.0, 37.0, 40.0, 40.5],
        "KOTAKBANK": [38.2, 39.6, 41.6, 42.3], "IDFCFIRSTB": [47.6, 46.9, 47.7, 46.8], "YESBANK": [32.0, 31.6, 34.3, 31.3]}   # RBLBANK: none filed


def test_m6_05_the_highest_casa_first_over_four_quarters_each_with_its_filing():
    vals = [_v(s, "casa", e, x) for s, xs in CASA.items() for e, x in zip(ENDS, xs)]
    c = KT.table_card(_block(PRIVATE, vals), ["casa"], 4, ("high", None), "private sector banks")
    lines = c["text"].splitlines()
    assert lines[0] == ("CASA ratio of private sector banks, highest first by CASA ratio, Q2 FY27 (Q2 FY27 back to Q3 FY26): each company's own "
                        "figures, copied from its filings (FinLit KPI registry):")
    # M9 task 2 (24 Dec 2026): a table, one row per company, a column per quarter, what changed, and each quarter's filing
    rows = [l for l in lines if l.startswith("| ") and not l.startswith("| Company")]
    order = [r.split(" | ")[0][2:] for r in rows]
    assert order == ["IDFC First Bank Ltd", "Kotak Mahindra Bank Ltd", "ICICI Bank Ltd", "Axis Bank Ltd", "HDFC Bank Ltd"]   # 47.6 > 38.2 > 36.1 > 36.0 > 34.0
    assert rows[0] == ("| IDFC First Bank Ltd | 47.6% | 46.9% | 47.7% | 46.8% | +0.8 pts | Results filing, filed 18 Oct 2026, p.6 (Q2 FY27); "
                       "18 Jul 2026, p.6 (Q1 FY27); 18 Apr 2026, p.6 (Q4 FY26); 18 Jan 2026, p.6 (Q3 FY26) |")
    assert rows[0].count(", p.6 (Q") == 4 and "RBL Bank" not in c["text"]           # no filed figure: not ranked, never 0
    assert lines[-1].startswith("- What CASA ratio measures: ") and lines[-1].endswith("[FinLit KPI registry]")
    assert c["kind"] == "kpi_table" and c["shared"] is False and c["subject"] == {"kind": "sector", "id": "private-sector-banks"}


PSU = [{"symbol": s, "name": n, "basic_industry": "Public Sector Bank"} for s, n in
       (("SBIN", "State Bank of India"), ("PNB", "Punjab National Bank"), ("BANKBARODA", "Bank of Baroda"), ("UNIONBANK", "Union Bank of India"),
        ("CANBK", "Canara Bank"), ("INDIANB", "Indian Bank"), ("UCOBANK", "UCO Bank"))]
CAPS = {"SBIN": 720000.0, "BANKBARODA": 130000.0, "PNB": 120000.0, "CANBK": 98000.0, "UNIONBANK": 95000.0, "INDIANB": 80000.0, "UCOBANK": 40000.0}


def test_m6_06_gnpa_and_nnpa_of_the_five_largest_over_five_quarters_a_blank_gives_its_reason():
    vals = [_v(s, k, e, round(base - i * 0.1, 2)) for s in CAPS for k, base in (("gnpa", 2.5), ("nnpa", 0.6)) for i, e in enumerate(ENDS)
            if not (s == "UNIONBANK" and k == "nnpa" and e == ENDS[4])]
    c = KT.table_card(_block(PSU, vals), ["gnpa", "nnpa"], 5, ("size", 5), "public sector banks", CAPS)
    lines = c["text"].splitlines()
    assert lines[0] == ("Gross NPA and Net NPA of public sector banks, the 5 largest by market value (FinLit's nightly listing quotes) (Q2 FY27 back "
                        "to Q2 FY26): each company's own figures, copied from its filings (FinLit KPI registry):")
    gross = lines[lines.index("Gross NPA:") + 3:lines.index("Net NPA:")]
    assert [r.split(" | ")[0][2:] for r in gross] == ["State Bank of India", "Bank of Baroda", "Punjab National Bank", "Canara Bank",
                                                      "Union Bank of India"]                    # by market value; Indian Bank, UCO left out
    union_nnpa = next(r for r in lines[lines.index("Net NPA:"):] if r.startswith("| Union Bank of India"))
    assert union_nnpa.split(" | ")[5] == "no filing kept yet" and union_nnpa.count(", p.6 (Q") == 4


def test_named_companies_keep_their_order_and_fewer_than_two_filed_gives_no_card():
    vals = [_v(s, "casa", ENDS[0], CASA[s][0]) for s in ("HDFCBANK", "ICICIBANK")]
    c = KT.table_card(_block(PRIVATE, vals), ["casa"], 1, ("named", None), "these companies", named=["ICICIBANK", "HDFCBANK"])
    assert [l.split(" | ")[0][2:] for l in c["text"].splitlines()[3:5]] == ["ICICI Bank Ltd", "HDFC Bank Ltd"]
    one = [_v("HDFCBANK", "casa", ENDS[0], 34.0)]
    assert KT.table_card(_block(PRIVATE, one), ["casa"], 1, ("named", None), "these companies", named=["HDFCBANK", "ICICIBANK"]) is None


# ------------------------------------------------------------------------------------------------ from the database, as the card ladder reads it
from finlit.ask import companies as C  # noqa: E402
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401

ZZ = {"ZZPSUA": ("ZZ Alpha Bank Ltd", 300000.0), "ZZPSUB": ("ZZ Beta Bank Ltd", 200000.0), "ZZPSUC": ("ZZ Gamma Bank Ltd", 100000.0),
      "ZZPSUD": ("ZZ Delta Bank Ltd", 50000.0)}


@pytest.fixture
async def seeded(store):  # noqa: F811
    async with store.pool.acquire() as c:
        for sym, (name, cap) in ZZ.items():
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = $2", sym, name)
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Public Sector Bank', 'test', 1) ON CONFLICT (symbol) "
                            "DO UPDATE SET industry = 'Banks', basic_industry = 'Public Sector Bank'", sym)
            await c.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2", sym, cap)
            for kpi, base in (("gnpa", 3.0), ("nnpa", 0.8)):
                for i, (end, filed) in enumerate(((date(2026, 9, 30), date(2026, 11, 5)), (date(2026, 6, 30), date(2026, 8, 5)))):
                    await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, link, kind, filed, page, quote, reader) "
                                    "VALUES ($1, $2, $3, $4, $5, '%', $6, $7, $8, 4, $9, 'bank-results-1')",
                                    sym, kpi, ("Q2 FY27", "Q1 FY27")[i], end, base - i * 0.2, f"https://www.nseindia.com/{sym.lower()}-{end.isoformat()}.pdf",
                                    R.RESULTS, filed, f"Gross NPA % {base - i * 0.2}" if kpi == "gnpa" else f"Net NPA % {base - i * 0.2}")
    yield store
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "listing_quotes", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - fixed names


@pg
async def test_the_three_largest_psu_banks_gnpa_and_nnpa_from_the_database(seeded):
    names, symbols = C.index_from([[s, n] for s, (n, _) in ZZ.items()])
    q = "Compare gross and net NPA of the three largest public sector banks over the last two quarters."
    async with seeded.pool.acquire() as c:
        card = await KT.kpi_table_card(c, q, names, symbols, today=TODAY)
        lines = card["text"].splitlines()
        assert lines[0].startswith("Gross NPA and Net NPA of public sector banks, the 3 largest by market value (FinLit's nightly listing quotes) "
                                   "(Q2 FY27 back to Q1 FY27):")
        gross = lines[lines.index("Gross NPA:") + 3:lines.index("Net NPA:")]
        assert [r.split(" | ")[0][2:] for r in gross] == ["ZZ Alpha Bank Ltd", "ZZ Beta Bank Ltd", "ZZ Gamma Bank Ltd"]
        assert gross[0] == ("| ZZ Alpha Bank Ltd | 3% | 2.8% | +0.2 pts | Results filing, filed 5 Nov 2026, p.4 (Q2 FY27); 5 Aug 2026, p.4 (Q1 FY27) |")
        named = await KT.kpi_table_card(c, "Gross NPA of ZZ Beta Bank and ZZ Alpha Bank", names, symbols, today=TODAY)
        assert [l.split(" | ")[0][2:] for l in named["text"].splitlines()[3:5]] == ["ZZ Beta Bank Ltd", "ZZ Alpha Bank Ltd"]   # in the order named
        assert await KT.kpi_table_card(c, "Gross NPA and cost to income of ZZ Beta Bank and ZZ Alpha Bank", names, symbols, today=TODAY) is None
        assert await KT.kpi_table_card(c, "NIM of ZZ Beta Bank and ZZ Alpha Bank", names, symbols, today=TODAY) is None          # not comparable
