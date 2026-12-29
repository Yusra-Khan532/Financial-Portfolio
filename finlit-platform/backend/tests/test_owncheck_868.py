"""22 Dec 2026 (the coordinator, for the owner's depth rule "nothing should be missed"; B3, grader owner): #868's reading order made measurable.
When FinLit holds what a question asks (its own industry report, or filed KPI registry values for the company) and the answer uses neither,
the answer check's code checks take points off and name the reason (ask/owncheck.py). The check reads the answer's own text; it changes no
answer."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import bankcheck, owncheck
from finlit.kpireg import registry as R
from test_integration import ingested, make_settings, store  # noqa: F401

TEXTILES = ("A-I-textiles--textiles-apparels", "Textiles & Apparels")
GNPA = {"symbol": "CENTRALBK", "kpi": "gnpa", "label": "Gross NPA", "values": ["2.39%", "2.92%"], "quarter": "Q2 FY27"}


def test_the_industry_report_is_held_for_a_sector_question_and_not_for_a_company_one():
    assert owncheck.report_held("Why did textile profits jump?") == TEXTILES
    assert owncheck.report_held("How is HDFC Bank doing?") is None
    assert owncheck.report_held("What is P/E?") is None


def test_an_answer_that_skips_the_held_report_is_named():
    held = {"report": TEXTILES, "kpis": []}
    press = "Textile profits rose on lower cotton prices, reports say [Free Press Journal, 12 Dec 2026]."
    assert owncheck.unused(press, held) == ["FinLit's own report on Textiles & Apparels was not used"]
    own = "Profits rose 18% on lower cotton costs [FinLit Learn: Textiles & Apparels › Key highlights · 17 Dec 2026]."
    assert owncheck.unused(own, held) == []


def test_an_answer_that_skips_the_filed_kpi_is_named():
    held = {"report": None, "kpis": [GNPA]}
    assert owncheck.unused("Central Bank's asset quality improved, with NPAs falling [news].", held) == [
        "FinLit's filed Gross NPA for CENTRALBK (2.39%, Q2 FY27) was not used"]
    assert owncheck.unused("Gross NPA was 2.39% in Q2 FY27 [Investor presentation, p.9].", held) == []
    assert owncheck.unused("Gross NPA fell to 2.92% in Q1 FY27 [results].", held) == []        # an earlier filed quarter counts too
    assert owncheck.unused("anything", {"report": None, "kpis": []}) == [] and owncheck.unused("", {"report": TEXTILES, "kpis": []}) == []


def test_the_bank_checks_mark_it_down_and_say_why():
    row = {"intent": "EXP", "freshness": "P", "refusal": None, "question": "Why did textile profits jump?"}
    held = {"report": TEXTILES, "kpis": []}
    text = "Textile profits rose on lower cotton prices [Free Press Journal · 12 Dec 2026]."
    without = bankcheck.fixed(text, None, row)
    with_held = owncheck.apply(without, text, held)
    assert with_held["score"] == without["score"] - 15 and owncheck.apply(without, text, None) == without
    assert "FinLit's own report on Textiles & Apparels was not used" in " ".join(with_held["notes"])


def test_the_fixed_set_checks_mark_it_down_too():
    from finlit.ask.check import fixed_score
    held = {"report": None, "kpis": [GNPA]}
    text = "- Central Bank's NPAs fell [news · Dec 2026]."
    from finlit.ask.check import own_apply
    b = fixed_score(text, None, "q", None, None, [], [])
    a = own_apply(b, text, held)
    assert a["score"] == b["score"] - 15 and any("filed Gross NPA" in n for n in a["notes"])
    two = own_apply(b, text, {"report": TEXTILES, "kpis": [GNPA, dict(GNPA, kpi="nnpa", label="Net NPA", values=["0.5%"])]})
    assert two["score"] == b["score"] - 30 and len(two["notes"]) == len(b["notes"]) + 2           # at most two reasons count


async def test_a_fixed_reply_is_never_marked_down_for_what_it_did_not_read():
    from finlit.ask.check import held_for
    for engine in ("guard", "refusal", "fixed"):
        assert await held_for(None, "Why did textile profits jump?", None, engine) is None      # no store is read for a fixed reply


# ------------------------------------------------------------------------------------------------ what FinLit holds, from the database
SYM = "ZZOBANK"


@pytest.fixture
async def unseed_own(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)   # nosec B608 - fixed names


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_own")
async def test_holds_reads_the_companys_filed_kpi_and_nothing_unfiled(store):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, 'ZZ O Bank') ON CONFLICT (symbol) DO NOTHING", SYM)
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1) ON CONFLICT (symbol) "
                        "DO UPDATE SET industry = 'Banks', basic_industry = 'Private Sector Bank'", SYM)
        await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, link, kind, filed, page, quote, reader) "
                        "VALUES ($1, 'gnpa', 'Q2 FY27', '2026-09-30', 1.24, '%', 'https://x/zzo.pdf', $2, '2026-10-18', 7, 'Gross NPA 1.24', "
                        "'bank-results-1')", SYM, R.RESULTS)
        h = await owncheck.holds(c, "What is the bank's gross NPA?", SYM, today=date(2026, 12, 21))
        assert h["kpis"] == [{"symbol": SYM, "kpi": "gnpa", "label": "Gross NPA", "values": ["1.24%"], "quarter": "Q2 FY27"}]
        assert (await owncheck.holds(c, "What is the bank's CASA ratio?", SYM, today=date(2026, 12, 21)))["kpis"] == []   # not filed: nothing held
        assert (await owncheck.holds(c, "What is the bank's gross NPA?", None, today=date(2026, 12, 21)))["kpis"] == []   # no company
