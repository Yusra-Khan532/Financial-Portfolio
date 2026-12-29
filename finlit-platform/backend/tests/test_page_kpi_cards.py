"""The page company's own KPIs from FinLit's KPI registry (B3, 22 Dec 2026, item 1 of B3's no-card list): a question that names no company, asked
on a company's page, about a KPI the registry holds for the page company's industry, gets the KPI card for the page's company (the filed values,
each with its document, page and date). BNK-08 "What is the bank's CASA ratio, and why does it matter?" adds the registry's own words on how the
KPI is read; BNK-09 "How much capital does the bank hold above the minimum (CRAR, CET1)?" gives the filed ratios and says plainly that the
minimum is quoted from the FinLit Glossary where it holds it (the margin a plain subtraction), else said plainly not held. Never a verdict; nothing for a KPI with no filed value (the ladder goes on)."""
from __future__ import annotations

import pytest

from finlit.ask import cards, pagecards as PG
from finlit.kpireg import registry as R
from test_ask import FakeGateway


@pytest.fixture(autouse=True)
def _explain_off(monkeypatch):
    """These tests pin today's unshaped card text: the explain switch is held off here, whatever the environment says (B7's finding, 24 Dec
    2026: with ASK_EXPLAIN=on set, 11 of them read the shaped text). The shaped forms are pinned in tests/test_shaped_cards.py."""
    monkeypatch.setenv("ASK_EXPLAIN", "off")


@pytest.mark.parametrize("q, why, minimum", [("What is the bank's CASA ratio, and why does it matter?", True, False),
                                             ("How much capital does the bank hold above the minimum (CRAR, CET1)?", False, True),
                                             ("What is the bank's CASA ratio?", False, False), ("What are its gross NPA and net NPA?", False, False),
                                             ("What is the bank's net interest margin, and why is it important?", True, False)])
def test_page_kpi_questions_are_read(q, why, minimum):
    got = PG.asks_page_kpi(q)
    assert got is not None and (got[1], got[2]) == (why, minimum)


@pytest.mark.parametrize("q", ["Which bank has the highest CASA ratio?", "Compare the CASA ratio with peers", "Why did the CASA ratio fall?",
                               "Should I buy the bank for its CASA ratio?", "What is a CASA ratio?", "What will the NIM be next quarter?",
                               "What is the dividend yield?", "Which banks hold the most capital above the minimum?",
                               "What is the CASA ratio?",                                                   # points at no company
                               # the bank's other questions with a KPI word, asked on a company's page, are not about its KPIs
                               "What is the bank's credit cost trend, and what is management guiding?",     # BNK-10: guidance too
                               "Is the company's growth coming from volume, price or acquisitions?",          # COM-10: an attribution
                               "How did India's services exports grow this year?", "What is this fund's expense ratio, and what does it cost me over 20 years?",
                               "What does the company's BRSR report disclose on water, waste and employees?", "What is the DuPont breakdown of ROE?",
                               "What is the market cap to GDP ratio for India and the US?"])
def test_rankings_views_definitions_and_other_asks_are_not_the_page_kpi_card(q):
    assert PG.asks_page_kpi(q) is None


def _cell(q, v, text, label, filed="2026-10-18", page=12, quote=None):
    return {"quarter": q, "status": "filed", "value": v, "valueText": text, "label": label,
            "document": {"kind": R.RESULTS, "filed": filed, "page": page, "link": "https://x/d.pdf"}, "quote": quote}


def _block(**kpis):
    return {"symbol": "ZZABANK", "industry": "Banks", "kpis": R.public(R.find("banks")[0])["kpis"],
            "company": {"symbol": "ZZABANK", "name": "ZZ A Bank", "kpis": kpis}}


class Conn:
    def __init__(self, cls):
        self.cls = cls

    async def fetchrow(self, sql, *a):
        assert "company_classification" in sql and a == ("ZZABANK",)
        return self.cls


class Store:
    def __init__(self, conn):
        self.conn, self.pool = conn, self

    def acquire(self):
        return self

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


def gw():
    return FakeGateway({"/api/stocks/search-index": {"rows": [["ZZABANK", "ZZ A Bank Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
                        "/api/stocks/ZZABANK": {"profile": {"name": "ZZ A Bank Ltd"}}})


BANK = {"industry": "Banks", "basic_industry": "Private Sector Bank"}


async def test_casa_and_why_it_matters_in_the_registry_words(monkeypatch):
    from finlit.kpireg import service as KS
    blk = _block(casa=[_cell("Q2 FY27", 34.1, "34.1%", "CASA ratio"), _cell("Q1 FY27", 35.0, "35.0%", "CASA ratio", filed="2026-07-19", page=11)])

    async def table(conn, sym, today=None):
        assert sym == "ZZABANK"
        return blk
    monkeypatch.setattr(KS, "company_table", table)
    c = await PG.page_card(gw(), "What is the bank's CASA ratio, and why does it matter?", "ZZABANK", Store(Conn(BANK)))
    lines = c["text"].splitlines()
    assert lines[0] == "ZZ A Bank (ZZABANK), Banks: the company's own figures, copied from its filings (FinLit KPI registry):"
    assert lines[1].startswith("- CASA ratio, Q2 FY27: 34.1% [Results filing, filed 18 Oct 2026, p.12")
    casa = next(k for k in R.find("banks")[0].kpis if k.id == "casa")
    assert lines[-1] == f"- Why it matters, as FinLit reads it: {casa.read} [FinLit KPI registry: CASA ratio]"
    assert c["kind"] == "kpi" and c["subject"] == {"kind": "company", "id": "ZZABANK"}


async def test_capital_above_the_minimum_gives_the_ratios_and_says_the_minimum_is_not_held(monkeypatch):
    from finlit.kpireg import service as KS
    blk = _block(car=[_cell("Q2 FY27", 18.2, "18.2%", "Capital adequacy ratio (CRAR)")], cet1=[_cell("Q2 FY27", 16.1, "16.1%", "CET1 ratio")])

    async def table(conn, sym, today=None):
        return blk
    monkeypatch.setattr(KS, "company_table", table)
    c = await PG.page_card(gw(), "How much capital does the bank hold above the minimum (CRAR, CET1)?", "ZZABANK", Store(Conn(BANK)))
    text = c["text"]
    assert "- Capital adequacy ratio (CRAR), Q2 FY27: 18.2%" in text and "- CET1 ratio, Q2 FY27: 16.1%" in text
    lines = text.splitlines()
    # CRAR: the Glossary holds RBI's minimum; quoted with its source (its judging words left out) and the margin a plain subtraction
    assert lines[-2] == ("- Capital adequacy ratio (CRAR), the minimum: “RBI requires most banks to hold at least about 11.5% including buffers” "
                         "[FinLit Glossary: Capital adequacy ratio (CAR)]; Q2 FY27's 18.2% less that about 11.5% is about +6.7 percentage points, a plain "
                         "subtraction "
                         "[FinLit KPI registry; FinLit Glossary]")
    assert "safer" not in text
    # CET1: no minimum held: said plainly, nothing from memory
    assert lines[-1] == ("- CET1 ratio, the minimum: not held in FinLit's Glossary or KPI registry, so how far the ratio is above it is not worked out "
                         "here [FinLit KPI registry]")


async def test_no_card_without_a_filed_value_another_industry_or_a_named_company(monkeypatch):
    from finlit.kpireg import service as KS

    async def table(conn, sym, today=None):
        return _block(casa=[{"quarter": "Q2 FY27", "status": "not_filed", "value": None, "reason": "no_document"}])
    monkeypatch.setattr(KS, "company_table", table)
    assert await PG.page_card(gw(), "What is the bank's CASA ratio?", "ZZABANK", Store(Conn(BANK))) is None       # no filed value
    assert await PG.page_card(gw(), "What is the bank's CASA ratio?", "ZZABANK", Store(Conn({"industry": "IT - Software", "basic_industry": "x"}))) is None
    assert await PG.page_card(gw(), "What is the bank's CASA ratio?", "ZZABANK", Store(Conn(None))) is None      # not classified
    assert await PG.page_card(gw(), "What is TCS's CASA ratio?", "ZZABANK", Store(Conn(BANK))) is None           # another company named
    assert await PG.page_card(gw(), "What is the bank's CASA ratio?", "ZZABANK") is None                         # no store


async def test_card_for_gives_the_page_bank_kpi(monkeypatch):
    from finlit.ask import companies
    from finlit.kpireg import service as KS
    monkeypatch.setenv("ASK_CARDS", "on")
    companies._cache.update(at=0.0, names=[], symbols=set())

    async def table(conn, sym, today=None):
        return _block(casa=[_cell("Q2 FY27", 34.1, "34.1%", "CASA ratio")])
    monkeypatch.setattr(KS, "company_table", table)

    class R_:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True
    s = Store(Conn(BANK))
    s.redis = R_()
    c = await cards.card_for(s, gw(), "What is the bank's CASA ratio, and why does it matter?", ["free"], page_symbol="ZZABANK")
    assert c["kind"] == "kpi" and "34.1%" in c["text"] and "Why it matters" in c["text"]
