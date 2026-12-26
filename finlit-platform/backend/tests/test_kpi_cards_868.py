"""Task #868 part 3: a company's KPI from FinLit's KPI registry, as a no-model card (finlit/ask/kpicards.py); filed cells only."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import companies as C
from finlit.ask import kpicards as KC
from finlit.kpireg import registry as R
from test_integration import ingested, make_settings, store  # noqa: F401


@pytest.fixture(autouse=True)
def _explain_off(monkeypatch):
    """These tests pin today's unshaped card text: the explain switch is held off here, whatever the environment says (B7's finding, 24 Dec
    2026: with ASK_EXPLAIN=on set, 11 of them read the shaped text). The shaped forms are pinned in tests/test_shaped_cards.py."""
    monkeypatch.setenv("ASK_EXPLAIN", "off")

BANK_IDS = R.find("banks")[0].kpi_ids
CEMENT_IDS = R.find("cement")[0].kpi_ids
AUTO_IDS = R.find("automobiles")[0].kpi_ids


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("unseed868k")(f))


# ------------------------------------------------------------------------------------------------ which questions (pure)
@pytest.mark.parametrize("q", ["HDFC Bank CASA ratio", "What is ICICI Bank's gross NPA?", "Infosys attrition", "UltraTech EBITDA per tonne",
                               "Latest NIM of Axis Bank", "Maruti volumes"])
def test_a_plain_kpi_lookup_is_a_kpi_ask(q):
    assert KC.asks_kpi(q)


@pytest.mark.parametrize("q", ["Why did HDFC Bank's NIM fall?", "Is ICICI Bank's GNPA good?", "Compare HDFC Bank and ICICI Bank CASA",
                               "What will Infosys attrition be next quarter?", "What does CASA mean?", "Should I buy UltraTech for its EBITDA per tonne?",
                               "HDFC Bank share price", ""])
def test_a_question_asking_more_than_the_figure_is_not(q):
    assert not KC.asks_kpi(q)


def test_the_kpis_are_matched_within_the_companys_industry_only():
    assert KC.kpis_asked("hdfc bank net npa", BANK_IDS) == ["nnpa"]                      # not also gross NPA
    assert KC.kpis_asked("gross npa and net npa", BANK_IDS) == ["gnpa", "nnpa"]
    assert KC.kpis_asked("volumes", CEMENT_IDS) == ["volume"]                            # tonnes for a cement company
    assert KC.kpis_asked("volumes", AUTO_IDS) == ["vol_total"]                           # vehicles for an automaker
    assert KC.kpis_asked("ebitda per tonne", BANK_IDS) == []                             # not a bank KPI
    assert KC.kpis_asked("casa nim gnpa", BANK_IDS) == []                                # more than two: the model answers


def test_the_companys_own_name_never_counts_as_a_kpi_word():
    names, symbols = C.index_from([["ZZCAP", "Capacity Cement Ltd"]])
    q = KC._without_names("Capacity Cement volumes", "ZZCAP", names)
    assert KC.kpis_asked("Capacity Cement volumes", CEMENT_IDS, q) == ["volume"]


# ------------------------------------------------------------------------------------------------ the card (pure)
def _cell(q, v, text, kind=R.DECK, filed="2026-10-18", page=12, quote=None):
    return {"quarter": q, "status": "filed", "value": v, "valueText": text, "label": "CASA ratio",
            "document": {"kind": kind, "filed": filed, "page": page, "link": "https://x/d.pdf"}, "quote": quote}


def _block(cells):
    return {"symbol": "ZZABANK", "industry": "Banks", "kpis": R.public(R.find("banks")[0])["kpis"],
            "company": {"symbol": "ZZABANK", "name": "ZZ A Bank", "kpis": {"casa": cells}}}


def test_the_card_prints_filed_values_with_their_document_page_and_date():
    cells = [_cell("Q2 FY27", 34.1, "34.1%", quote="CASA ratio 34.1%"), _cell("Q1 FY27", 35.0, "35.0%", filed="2026-07-19", page=11),
             {"quarter": "Q4 FY26", "status": "not_filed", "value": None, "reason": "no_document"},
             _cell("Q3 FY26", 36.2, "36.2%", filed="2026-01-17", page=10), _cell("Q2 FY26", 37.0, "37.0%", filed="2025-10-18")]
    c = KC.card(_block(cells), ["casa"])
    lines = c["text"].splitlines()
    assert lines[0] == "ZZ A Bank (ZZABANK), Banks: the company's own figures, copied from its filings (FinLit KPI registry):"
    assert lines[1] == '- CASA ratio, Q2 FY27: 34.1% [Investor presentation, filed 18 Oct 2026, p.12: "CASA ratio 34.1%"]'
    assert lines[2] == "- CASA ratio, Q1 FY27: 35.0% [Investor presentation, filed 19 Jul 2026, p.11]"
    assert lines[3].startswith("- CASA ratio, Q3 FY26: 36.2%")                     # the blank quarter is skipped, never printed as 0
    assert len([x for x in lines if x.startswith("- CASA ratio,")]) == KC.MOST
    assert lines[-1].startswith("- What it measures: Current and savings account deposits") and lines[-1].endswith("[FinLit KPI registry: CASA ratio]")
    assert all(x.endswith("]") for x in lines[1:]) and "0.0" not in c["text"]
    from finlit.ask.figcheck import filing_id
    assert c["kind"] == "kpi" and c["shared"] is False
    assert c["pages"] == [{"to": "/stocks/ZZABANK", "label": "ZZABANK company report"},                 # the document opens its filing page,
                          {"to": f"/filing/{filing_id('https://x/d.pdf')}/12?f=34.1", "label": "Investor presentation p.12 (Q2 FY27)"}]   # figure marked


def test_a_value_without_its_page_gets_no_document_link():
    cell = _cell("Q2 FY27", 34.1, "34.1%", page=None)
    assert KC.doc_links({"kpis": {"casa": [cell]}}, ["casa"]) == []


def test_a_bare_number_quote_is_left_out_and_the_document_and_page_stand():
    cell = dict(_cell("Q2 FY27", 44.65, "44.65%", page=11, quote="50.58 50.39 50.02 48.91 47.30 46.83 44.65"), quoteHasLabel=False)
    line = KC.card(_block([cell]), ["casa"])["text"].splitlines()[1]
    assert line == "- CASA ratio, Q2 FY27: 44.65% [Investor presentation, filed 18 Oct 2026, p.11]"
    labelled = dict(_cell("Q2 FY27", 34.1, "34.1%", quote="CASA ratio 34.1%"), quoteHasLabel=True)
    assert KC.card(_block([labelled]), ["casa"])["text"].splitlines()[1].endswith(': "CASA ratio 34.1%"]')


def test_no_filed_value_gives_no_card():
    assert KC.card(_block([{"quarter": "Q2 FY27", "status": "not_filed", "value": None, "reason": "not_read"}]), ["casa"]) is None
    assert KC.card(_block([]), ["casa"]) is None
    assert KC.card({"symbol": "RELIANCE", "industry": None}, ["casa"]) is None


# ------------------------------------------------------------------------------------------------ from the database
SYM = "ZZKBANK"


@pytest.fixture
async def unseed868k(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)   # nosec B608 - fixed names


@pg
async def test_a_banks_filed_gnpa_is_read_from_the_registry_and_its_blank_casa_is_not(store):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, 'ZZ K Bank') ON CONFLICT (symbol) DO NOTHING", SYM)
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1) ON CONFLICT (symbol) "
                        "DO UPDATE SET industry = 'Banks', basic_industry = 'Private Sector Bank'", SYM)
        await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, link, kind, filed, page, quote, reader) "
                        "VALUES ($1, 'gnpa', 'Q2 FY27', '2026-09-30', 1.24, '%', 'https://x/zzk-q2.pdf', $2, '2026-10-18', 7, "
                        "'(ii) % of Gross NPAs 1.24', 'bank-results-1')", SYM, R.RESULTS)
        names, symbols = C.index_from([[SYM, "ZZ K Bank Ltd"]])
        card = await KC.kpi_card(c, "What is ZZ K Bank's gross NPA?", names, symbols, today=date(2026, 12, 21))
        assert card is not None and card["subject"] == {"kind": "company", "id": SYM}
        assert "- Gross NPA, Q2 FY27: 1.24% [Results filing, filed 18 Oct 2026, p.7: \"(ii) % of Gross NPAs 1.24\"]" in card["text"]
        assert await KC.kpi_card(c, "ZZ K Bank CASA ratio", names, symbols, today=date(2026, 12, 21)) is None      # not filed: no card
        assert await KC.kpi_card(c, "Why did ZZ K Bank's gross NPA rise?", names, symbols, today=date(2026, 12, 21)) is None


# ------------------------------------------------------------------------------------------------ never ranked across companies (registry: comparable)
def test_the_registry_marks_the_own_base_kpis_not_comparable():
    banks = R.find("banks")[0]
    assert {k.id for k in banks.kpis if not k.comparable} == {"nim", "pcr", "credit_cost"}
    assert all(k["comparableAcrossCompanies"] is (k["id"] not in ("nim", "pcr", "credit_cost")) for k in R.public(banks)["kpis"])


@pytest.mark.parametrize("q,n", [("Which bank has the highest NIM?", 0), ("Top 5 banks by credit cost", 0), ("Rank banks by PCR", 0),
                                 ("Compare HDFC Bank and ICICI Bank NIM", 2), ("HDFC Bank and ICICI Bank net interest margin", 2),
                                 ("Is HDFC Bank's NIM the highest among banks?", 1), ("HDFC Bank NIM vs peers", 1)])
def test_a_ranking_of_an_own_base_kpi_gets_the_card_saying_why(q, n):
    c = KC.not_ranked_card(q, n)
    lines = c["text"].splitlines()
    assert " is not ranked or compared across companies on FinLit (" in lines[0] and "on its own base" in lines[0]
    assert "against the company's own past" in lines[0] and all(x.endswith("]") for x in lines)
    assert c["kind"] == "kpi_not_ranked" and c["shared"] is False
    assert "HDFC Bank (" not in c["text"] and "ICICI Bank (" not in c["text"]                    # no company's figure is printed


def test_the_card_gives_the_registrys_own_words_for_each_industry():
    c = KC.not_ranked_card("Which lender has the best provision coverage ratio?", 0)
    assert "(Banks and Finance (NBFC and housing finance))" in c["text"]
    assert "- Banks: How much of the bad loans is already covered by provisions; banks differ on whether written-off loans are counted." in c["text"]


@pytest.mark.parametrize("q,n", [("HDFC Bank NIM", 1), ("How has HDFC Bank's NIM compared with last year?", 1), ("What is NIM?", 0),
                                 ("Which bank has the lowest gross NPA?", 0), ("Compare HDFC Bank and ICICI Bank CASA", 2), ("", 0)])
def test_one_companys_own_past_or_a_comparable_kpi_gets_no_such_card(q, n):
    assert KC.not_ranked_card(q, n) is None


class _Gw:
    def __init__(self, rows):
        self.rows = rows

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        assert path == "/api/stocks/search-index"
        return {"rows": self.rows}


async def test_card_for_gives_the_why_card_before_any_company_card_and_reads_nothing_else():
    from finlit.ask import cards
    C._cache.update(at=float("-inf"), names=[], symbols=set())
    gw = _Gw([["HDFCBANK", "HDFC Bank Ltd"], ["ICICIBANK", "ICICI Bank Ltd"]])
    c = await cards.kpi_card(gw, None, "Compare HDFC Bank and ICICI Bank NIM")          # two companies: never read from the database (conn None)
    assert c["kind"] == "kpi_not_ranked" and c["text"].startswith("Net interest margin is not ranked")
    assert await cards.kpi_card(gw, None, "What is the weather today?") is None
    C._cache.update(at=float("-inf"), names=[], symbols=set())


# ------------------------------------------------------------------------------------------------ never half a card (B3's launch run, 22 Dec 2026)
# The bank's BNK-06, "What are ICICI Bank's gross and net NPAs, and its provision coverage?", read only net NPA and PCR, and "ICICI Bank gross
# and net NPA" only net NPA: the card left out the gross NPA asked for. "gross and net X" is both KPIs; with the provision coverage that is three,
# and more than two stays the written answer's (the rule above), never a card with one of them missing.
def test_gross_and_net_npa_is_both_and_never_a_card_with_one_left_out():
    banks = R.find("banks")[0]
    assert KC.kpis_asked("ICICI Bank gross and net NPA", banks.kpi_ids) == ["gnpa", "nnpa"]
    assert KC.kpis_asked("ICICI Bank gross & net NPAs", banks.kpi_ids) == ["gnpa", "nnpa"]
    assert KC.kpis_asked("What are ICICI Bank's gross and net NPAs, and its provision coverage?", banks.kpi_ids) == []   # three: the written answer
    assert KC.norm("gross and net stage 3 loans") == "gross stage 3 loans and net stage 3 loans"
