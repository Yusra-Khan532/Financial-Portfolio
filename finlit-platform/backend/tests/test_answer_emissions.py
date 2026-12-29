"""One company's Scope 1 and 2 (ask/answeremissions.py), from the rows FinLit's rules read in its annual report (kpireg/esg.py)."""
from datetime import date

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answeremissions as E
from finlit.ask import answernone as N
from finlit.ask import answersend as S

ASK = "What are Tata Steel's carbon emissions (Scope 1, 2 and 3), and are they falling?"
AR26, AR25 = "https://example.test/ar26.pdf", "https://example.test/ar25.pdf"


def row(kpi, period, value, link=AR26, page=212):
    return {"kpi": kpi, "period": period, "period_end": date(2000 + int(period[2:]), 3, 31), "value": value, "basis": "", "link": link, "page": page,
            "filed": date(2026, 7, 1) if link == AR26 else date(2025, 7, 1)}


FULL = [row("scope1_t", "FY26", 28412345.0), row("scope1_t", "FY25", 29000000.0), row("scope2_t", "FY26", 3012345.0), row("scope2_t", "FY25", 2900000.0)]


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def test_the_two_scopes_added_up_stand_beside_the_year_before_with_their_page():
    doc = E.emissions("TATASTEEL", "Tata Steel", FULL, ASK)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc) == \
        "Tata Steel emitted 31.4 million tonnes of CO2 equivalent in FY26, Scope 1 and Scope 2 together: 1.5% less than in FY25. FinLit doesn't hold its Scope 3."
    assert "| Both together | 3,19,00,000 | 3,14,24,690 |" in text and "page 212 of the file" in text and "FinLit's reading of these reports doesn't take it" in text
    assert [s["link"] for s in block(doc, "sources")["items"]] == [AR26]
    for word in ("because", "improv", "good", "bad"):
        assert word not in first(doc).lower()


def test_a_rise_a_level_year_and_no_word_on_scope_three_when_it_is_not_asked():
    up = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope1_t", "FY25", 40000.0)], "How much does X emit?")
    assert D.validate(up) == [] and first(up) == "X Ltd emitted 45,000 tonnes of CO2 equivalent in FY26, Scope 1 alone: 12.5% more than in FY25."
    assert "| Scope 2 | not read | not read |" in D.to_text(up) and "found no clear Scope 2 figure" in D.to_text(up)
    level = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope1_t", "FY25", 44900.0)])
    assert "about the same as in FY25" in first(level)


def test_years_of_two_reports_are_never_set_beside_each_other():
    doc = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope2_t", "FY26", 5000.0), row("scope1_t", "FY25", 90000.0, AR25), row("scope2_t", "FY25", 5000.0, AR25)], ASK)
    assert D.validate(doc) == [] and "can't say whether they are falling" in first(doc) and "95,000" not in D.to_text(doc) and "FY25" not in D.to_text(doc)
    # one scope of the year before is missing: the two years' sums are not of the same things
    part = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope2_t", "FY26", 5000.0), row("scope1_t", "FY25", 90000.0)])
    assert D.validate(part) == [] and "FY25" not in D.to_text(part)
    assert E.emissions("X", "X Ltd", [], ASK) is None and E.emissions("X", "X Ltd", [row("energy_gj", "FY26", 1.0)], ASK) is None


@pytest.mark.parametrize("now,then,both", [(1000000.0, 120000.0, "1 million tonnes of CO2 equivalent in FY26, Scope 1 alone, and 1,20,000 tonnes in FY25"), (50000.0, 10.0, "50,000 tonnes of CO2 equivalent in FY26, Scope 1 alone, and 10 tonnes in FY25"),
                                           (40000.0, 90000.0, "40,000 tonnes of CO2 equivalent in FY26, Scope 1 alone, and 90,000 tonnes in FY25"), (500.0, 0.0, "500 tonnes of CO2 equivalent in FY26, Scope 1 alone, and 0 tonnes in FY25"),
                                           (151.0, 100.0, "151 tonnes")])
def test_a_change_above_half_is_given_as_two_figures_and_not_compared(now, then, both):
    doc = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", now), row("scope1_t", "FY25", then)], ASK)
    assert D.validate(doc) == [] and both in first(doc) and "may count more or fewer sites in one of the years, so the two aren't compared" in first(doc)
    assert "%" not in D.to_text(doc) and "chg" not in doc["cells"] and "FinLit holds no earlier year" not in D.to_text(doc)


@pytest.mark.parametrize("now,said", [(150.0, "50.0% more than in FY25"), (50.0, "50.0% less than in FY25")])
def test_a_change_of_half_is_still_told(now, said):
    assert said in first(E.emissions("X", "X Ltd", [row("scope1_t", "FY26", now), row("scope1_t", "FY25", 100.0)]))


def test_two_values_for_one_scope_and_year_in_one_report_are_both_left_out():
    twice = [row("scope1_t", "FY26", 45000.0), row("scope1_t", "FY26", 47000.0), row("scope2_t", "FY26", 5000.0), row("scope1_t", "FY25", 44000.0), row("scope2_t", "FY25", 5100.0)]
    doc = E.emissions("X", "X Ltd", twice, ASK)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc).startswith("X Ltd emitted 5,000 tonnes of CO2 equivalent in FY26, Scope 2 alone") and "45,000" not in text and "47,000" not in text and "found no clear Scope 1 figure" in text
    # nothing clear for the newest year: an older one is not passed off as the newest
    assert E.emissions("X", "X Ltd", [*twice[:2], row("scope1_t", "FY25", 44000.0)], ASK) is None
    # the earlier year unclear: no comparison
    past = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope1_t", "FY25", 44000.0), row("scope1_t", "FY25", 40000.0)])
    assert D.validate(past) == [] and "FY25" not in D.to_text(past)
    same = E.emissions("X", "X Ltd", [row("scope1_t", "FY26", 45000.0), row("scope1_t", "FY26", 45000.0)])
    assert "45,000 tonnes" in first(same)


@pytest.mark.parametrize("q,yes", [(ASK, True), ("How much CO2 does UltraTech emit?", True), ("How much carbon is emitted by UltraTech?", True), ("Does UltraTech emit a lot of greenhouse gases?", True), ("How much light do LEDs emit?", False),
                                   ("Why does UltraTech emit so much CO2?", False), ("How much CO2 emissions does Tata Steel make?", True), ("What is Tata Steel's carbon footprint?", True), ("Tata Steel Scope 1 emissions", True),
                                   ("How do BS-VI emission norms affect Tata Motors?", False), ("How will the EU's carbon border tax hit Tata Steel's emissions?", False), ("What is Tata Steel's net zero target for emissions?", False),
                                   ("Compare Tata Steel's emissions with its peers", False), ("Does Tata Steel trade in carbon credits?", False), ("How wide is the scope of Tata Steel's capex?", False), ("What is a carbon credit?", False),
                                   ("What is Tata Steel's emissions intensity?", False), ("How much CO2 emissions does Tata Steel make per tonne of steel?", False)])
def test_only_how_much_it_emits_is_answered_here(q, yes):
    assert E.asked(q) is yes


@pytest.mark.parametrize("text,fig", [("Scope 1 and Scope 2 together", None), ("Scope 3 is not read.", None), ("tonnes of CO2 equivalent", None), ("Scope 12 rose", "12"), ("Scope 1.5 rose", "1.5"),
                                      ("Scope 1,200 rose", "1,200"), ("Scope 2% rose", "2%"), ("CO2 fell 12", "12"), ("scope for 3 more", "3"), ("scope 1 of the work", "1"), ("a scope of 2", "2")])
def test_scopes_and_co2_are_names_in_their_exact_form_only(text, fig):
    assert D.typed_figure(text) == fig


class GW:
    app = None

    async def json(self, path, params=None, **k):
        if path.endswith("search-index"):
            return {"rows": [["TATASTEEL", "Tata Steel Ltd"]]}
        raise RuntimeError("not asked")


@pytest.mark.parametrize("levels,tier", [(("free",), "basic"), (("free", "paid"), "gold"), (("free", "paid"), "all")])
async def test_every_plan_gets_the_same_answer(monkeypatch, levels, tier):
    async def read(pool, sym):
        assert sym == "TATASTEEL"
        return FULL
    monkeypatch.setattr(E, "read", read)
    doc = await S.build(GW(), ASK, None, object(), levels, tier)
    assert first(doc).startswith("Tata Steel emitted 31.4 million tonnes") and block(doc, "plan") is None


@pytest.mark.parametrize("got,says", [([], "FinLit doesn't hold Tata Steel's carbon emissions."), (RuntimeError("late"), "FinLit couldn't read Tata Steel's carbon emissions just now.")])
async def test_not_held_is_said_only_after_the_rows_were_looked_for(monkeypatch, got, says):
    async def read(pool, sym):
        if isinstance(got, Exception):
            raise got
        return got
    monkeypatch.setattr(E, "read", read)
    token = S.READS.set({})
    try:
        assert await S.build(GW(), ASK, None, object(), ("free", "paid"), "gold") is None
        reads = dict(S.READS.get())
    finally:
        S.READS.reset(token)
    assert D.to_text(N.nothing("TATASTEEL", "Tata Steel", ASK, reads)).startswith(says)


# ------------------------------------------------------------------------------------------------ on a real database: the rows the ESG job writes
from test_integration import store  # noqa: E402,F401


@pytest.mark.integration
async def test_the_rows_are_read_as_the_job_keeps_them(store):  # noqa: F811
    from finlit.kpireg import brsr
    async with store.pool.acquire() as conn:
        for r in FULL + [row("energy_gj", "FY26", 5.0)]:
            await conn.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                               "VALUES ('EMITTEST', $1, $2, $3, $4, 'tCO2e', '', $5, 'Annual report', $6, $7, 'line', $8)", r["kpi"], r["period"], r["period_end"], r["value"], r["link"], r["filed"], r["page"], brsr.READER)
    try:
        got = await E.read(store.pool, "EMITTEST")
        assert len(got) == 4 and first(E.emissions("EMITTEST", "Tata Steel", got, ASK)).startswith("Tata Steel emitted 31.4 million tonnes")
        assert await E.read(store.pool, "NOSUCH") == []
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM kpi_rule_values WHERE symbol = 'EMITTEST'")
