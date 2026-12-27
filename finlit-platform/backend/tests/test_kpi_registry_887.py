"""Task #887 (docs/finlit-ai/UPGRADE-PLAN.md L1a): the Industry KPI registry, Banks pilot (takes over task #870).

1. The registry: the ten bank KPIs the task names, each with its definition, unit, where filed, how read and the reason when not filed; the four
   bank levels. 2. The bank results reader (rules, no model): the column dates, the figures per column, the ranges and pairs, the basis.
3. The reasons a cell is blank (due, no document, not kept, not read, not printed): never 0.00. 4. The table and its coverage.
5. The job and the public routes on Postgres; no outside host is called.
"""
from __future__ import annotations

import json
import re
import socket
from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import bank_results as BR
from finlit.kpireg import registry as R
from finlit.kpireg import service as S
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("unseed887")(f))


# ---------------------------------------------------------------------------------------------------- 1. the registry
def test_the_bank_kpis_the_task_names_are_all_in_the_registry():
    ids = R.BANKS.kpi_ids
    assert {"casa", "nim", "gnpa", "nnpa", "pcr", "credit_cost", "car", "cet1", "roa", "roe"} == set(ids)
    for k in R.BANKS.kpis:
        assert k.name and k.definition and k.unit == "%" and k.filed and k.read and k.not_filed and k.sources
        assert set(k.filed) <= {R.RESULTS, R.DECK, R.CALL}
    required = {k.id for k in R.BANKS.kpis if k.required}
    assert required == {"gnpa", "nnpa", "car", "cet1", "roa"}                       # SEBI's results format for banks
    assert all(R.RESULTS in k.filed for k in R.BANKS.kpis if k.required)
    assert [n for _, n in R.BANKS.levels] == ["Banks", "Private Sector Bank", "Public Sector Bank", "Other Bank"]


def test_the_wording_describes_and_never_advises():
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for k in R.BANKS.kpis) + R.BANKS.note
    banned = re.compile(r"(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)", re.I)
    assert not banned.findall(words), banned.findall(words)     # whole words, as the site's other wording tests ("selling price" is a measure)


def test_an_industry_is_found_by_its_name_or_its_slug_at_each_level():
    assert R.find("banks")[1:] == ("industry", "Banks")
    assert R.find("Private Sector Bank")[1:] == ("basic_industry", "Private Sector Bank")
    assert R.find("public-sector-bank")[1:] == ("basic_industry", "Public Sector Bank")
    assert R.find("other-bank")[1:] == ("basic_industry", "Other Bank")
    assert R.find("textiles-apparels") is None
    assert R.for_classification("Banks", "Private Sector Bank") is R.BANKS and R.for_classification("Media", "x") is None


def test_one_vocabulary_every_bank_kpi_id_is_a_company_kpis_measure_key():
    # B3's answer cards (#868) and A3-odd's aspect (#871) read the rows by the measure keys of company_kpis (ask/kpis.py)
    assert set(R.BANKS.kpi_ids) <= {m.key for m in K.MEASURES["banks"]}
    assert all(k.sources[0] == k.id for k in R.BANKS.kpis)
    assert R.BANKS.key in K.INDUSTRY.values()


def test_every_registry_source_is_a_measure_a_reader_keeps():
    model = set(K.ALL_KEYS)
    rules = {k for k, _, _, _ in BR.LABELS}
    for k in R.BANKS.kpis:
        assert set(k.sources) & (model | rules), k.id
    assert {"cet1", "roa", "roe"} <= {m.key for m in K.MEASURES["banks"]} and K.PROMPT_VERSION == "kpi-2"


# ---------------------------------------------------------------------------------------------------- 2. the bank results reader
HEAD_Q2 = """ABC BANK LIMITED
STANDALONE UNAUDITED FINANCIAL RESULTS FOR THE QUARTER AND HALF YEAR ENDED 30 SEPTEMBER 2026
(Rs in crore)
Particulars Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Unaudited Unaudited Unaudited Unaudited Unaudited Audited
1 Interest earned (a)+(b)+(c)+(d) 76,123.45 74,000.10 70,111.00 1,50,123.55 1,39,000.00 2,90,000.00
"""
RATIOS_Q2 = """19 Analytical Ratios
(i) Percentage of shares held by Government of India NIL NIL NIL NIL NIL NIL
(ii) Capital Adequacy Ratio (Basel III) 19.68% 19.33% 19.83% 19.68% 19.83% 19.55%
(iii) Category I - CET1 Ratio 17.40% 17.10% 16.90% 17.40% 16.90% 17.25%
(iv) Additional Tier 1 Ratio 0.50% 0.50% 0.60% 0.50% 0.60% 0.55%
(v) NPA Ratios
(a) Gross NPAs 33,026.03 32,000.00 31,000.00 33,026.03 31,000.00 31,500.00
(b) Net NPAs 11,000.00 10,500.00 9,900.00 11,000.00 9,900.00 10,100.00
(c) % of Gross NPAs to
Gross Advances 1.24% 1.33% 1.36% 1.24% 1.36% 1.33%
(d) % of Net NPAs to Net Advances 0.42% 0.43% 0.41% 0.42% 0.41% 0.43%
(vi) Return on Assets (annualised) % 1.91 1.88 1.95 1.90 1.93 1.92
"""


def _by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_a_banks_results_table_gives_five_ratios_for_three_quarters():
    vals, checks = BR.read([HEAD_Q2 + RATIOS_Q2], date(2026, 10, 18))
    got = _by(vals)
    assert checks == {} and len(vals) == 15
    assert got[("car", "Q2 FY27")]["value"] == 19.68 and got[("car", "Q1 FY27")]["value"] == 19.33 and got[("car", "Q2 FY26")]["value"] == 19.83
    assert got[("cet1", "Q2 FY27")]["value"] == 17.40                                  # not the additional tier 1 line
    assert got[("gnpa", "Q2 FY27")]["value"] == 1.24 and got[("nnpa", "Q1 FY27")]["value"] == 0.43   # the %, not the amounts in crore
    assert got[("roa", "Q2 FY27")]["value"] == 1.91 and got[("roa", "Q2 FY27")]["basis"] == "standalone; annualised"
    g = got[("gnpa", "Q2 FY27")]
    assert g["page"] == 1 and g["period_end"] == date(2026, 9, 30) and g["quote"].startswith("% of Gross NPAs to Gross Advances 1.24%")


def test_a_table_running_over_two_pages_takes_its_column_dates_from_the_page_before():
    vals, _ = BR.read([HEAD_Q2, "(Rs in crore)\n" + RATIOS_Q2], date(2026, 10, 18))
    assert _by(vals)[("gnpa", "Q2 FY27")]["page"] == 2 and len(vals) == 15


@pytest.mark.parametrize("head, n, first", [
    ("Quarter ended Year ended\n30.06.2026 31.03.2026 30.06.2025 31.03.2026", 4, date(2026, 6, 30)),                         # Q1: no half year
    ("Quarter ended Year ended\n31.03.2026 31.12.2025 31.03.2025 31.03.2026 31.03.2025", 5, date(2026, 3, 31)),              # Q4: two years
    ("Quarter ended Nine months ended Year ended\n31/12/2026 30/09/2026 31/12/2025 31/12/2026 31/12/2025 31/03/2026", 6, date(2026, 12, 31)),
    ("Quarter ended\nSeptember 30, 2026 June 30, 2026 September 30, 2025", 3, date(2026, 9, 30)),
    ("Quarter ended\n30 Sep 2026 30 Jun 2026 30 Sep 2025 30 Sep 2026 30 Sep 2025 31 Mar 2026", 6, date(2026, 9, 30)),
])
def test_the_column_dates_follow_sebis_shape(head, n, first):
    cols = BR.columns([d for _, d in BR.dates_in(head)])
    assert cols is not None and len(cols) == n and cols[0] == first


def test_dates_that_do_not_make_the_shape_give_no_columns():
    assert BR.columns([date(2026, 9, 30), date(2026, 3, 31), date(2025, 9, 30)]) is None
    vals, checks = BR.read(["Results\nAs on 18.10.2026\n" + RATIOS_Q2], date(2026, 10, 18))
    assert vals == [] and checks == {"no column dates": 1}


def test_a_line_with_a_missing_column_is_never_guessed():
    page = HEAD_Q2 + "(ii) Capital Adequacy Ratio (Basel III) 19.68% 19.33% 19.68% 19.83% 19.55%\n"
    vals, checks = BR.read([page], date(2026, 10, 18))
    assert vals == [] and checks == {"car: 5 figures for 6 columns": 1}


def test_dashes_nil_and_brackets_keep_their_column():
    assert BR.tokens(" - 0.12 (0.30) NIL N.A. 1,234.5%") == [None, 0.12, -0.30, None, None, 1234.5]
    page = HEAD_Q2 + "(vi) Return on Assets (not annualised) % (0.12) 0.30 - 0.18 0.40 0.70\n"
    vals, _ = BR.read([page], date(2026, 10, 18))
    got = _by(vals)
    assert got[("roa", "Q2 FY27")]["value"] == -0.12 and got[("roa", "Q2 FY27")]["basis"] == "standalone; not annualised"
    assert ("roa", "Q2 FY26") not in got and got[("roa", "Q1 FY27")]["value"] == 0.30          # "-": no figure for that quarter, nothing shifted


def test_ranges_and_pairs_drop_what_cannot_be_a_ratio():
    page = HEAD_Q2 + ("(ii) Capital Adequacy Ratio (Basel III) 1,250.00 19.33 19.83 19.68 19.83 19.55\n"
                      "(c) % of Gross NPAs to Gross Advances 0.40 1.33 1.36 1.24 1.36 1.33\n"
                      "(d) % of Net NPAs to Net Advances 0.42 0.43 0.41 0.42 0.41 0.43\n")
    vals, checks = BR.read([page], date(2026, 10, 18))
    got = _by(vals)
    assert ("car", "Q2 FY27") not in got and checks["car: outside the plausible range"] == 1
    assert ("gnpa", "Q2 FY27") not in got and ("nnpa", "Q2 FY27") not in got and checks["nnpa above gnpa"] == 1
    assert got[("gnpa", "Q1 FY27")]["value"] == 1.33


def test_a_standalone_value_is_kept_before_a_consolidated_one():
    cons = HEAD_Q2.replace("STANDALONE", "CONSOLIDATED") + RATIOS_Q2.replace("19.68%", "18.00%")
    vals, _ = BR.read([cons, HEAD_Q2 + RATIOS_Q2], date(2026, 10, 18))
    v = _by(vals)[("car", "Q2 FY27")]
    assert v["value"] == 19.68 and v["basis"] == "standalone" and v["page"] == 2


def test_a_column_after_the_filing_date_is_dropped():
    vals, checks = BR.read([HEAD_Q2 + RATIOS_Q2], date(2026, 9, 1))
    assert all(v["period_end"] <= date(2026, 9, 1) for v in vals) and checks["car: a period after the filing"] == 1


# ---------------------------------------------------------------------------------------------------- 3. the reasons
CASA = next(k for k in R.BANKS.kpis if k.id == "casa")
GNPA = next(k for k in R.BANKS.kpis if k.id == "gnpa")
Q2 = date(2026, 9, 30)


def _d(link, kind, filed):
    return {"link": link, "symbol": "ABCBANK", "kind": kind, "filed": filed, "title": None}


def test_each_blank_says_why_and_never_zero():
    today = date(2026, 12, 20)
    assert S.reason(GNPA, "ABC Bank", date(2026, 12, 31), date(2027, 1, 20), [], {})["reason"] == "due"
    r = S.reason(GNPA, "ABC Bank", Q2, today, [], {})
    assert r["reason"] == "no_document" and "ABC Bank" in r["why"] and "Q2 FY27" in r["why"]
    res = _d("r", R.RESULTS, date(2026, 10, 18))
    r = S.reason(CASA, "ABC Bank", Q2, today, [res], {})
    assert r["reason"] == "not_kept" and "investor presentation" in r["why"] and "not in SEBI's format" in r["why"]
    r = S.reason(GNPA, "ABC Bank", Q2, today, [res], {})
    assert r["reason"] == "not_read" and r["document"]["link"] == "r"
    r = S.reason(GNPA, "ABC Bank", Q2, today, [res], {"r": "rules"})
    assert r["reason"] == "not_found" and "hasn't read this figure" in r["why"] and "requires this line, so the filing should hold it" in r["why"]       # a required ratio: the blank is FinLit's
    assert r["required"] is True                                                                     # the answers go by the field, not the words
    deck = _d("p", R.DECK, date(2026, 10, 19))
    r = S.reason(CASA, "ABC Bank", Q2, today, [res, deck], {"r": "rules", "p": "model"})
    assert r["reason"] == "not_found" and "investor presentation of 19 Oct 2026" in r["why"] and r["required"] is False
    for x in (r,):
        assert "0.00" not in json.dumps(x)
    for x in (S.reason(GNPA, "ABC Bank", Q2, today, [res], {"r": "rules"}), r):
        assert "not printed" not in json.dumps(x).lower() and "isn't printed" not in json.dumps(x).lower()   # a read that found nothing never says the line isn't there


def test_the_table_has_every_company_five_quarters_and_its_coverage():
    today = date(2026, 12, 20)
    companies = [{"symbol": "ABCBANK", "name": "ABC Bank", "basic_industry": "Private Sector Bank"},
                 {"symbol": "XYZBANK", "name": "XYZ Bank", "basic_industry": "Public Sector Bank"}]
    vals, _ = BR.read([HEAD_Q2 + RATIOS_Q2], date(2026, 10, 18))
    rows = [dict(v, symbol="ABCBANK", source="rules", link="r", kind=R.RESULTS, filed=date(2026, 10, 18)) for v in vals]
    rows.append({"symbol": "ABCBANK", "kpi": "gnpa", "period": "Q2 FY27", "period_end": Q2, "value": 9.9, "unit": "%", "basis": None,
                 "source": "filing", "link": "p", "kind": R.DECK, "filed": date(2026, 10, 19), "page": 3, "quote": "GNPA 9.9%"})
    docs = [_d("r", R.RESULTS, date(2026, 10, 18)), _d("p", R.DECK, date(2026, 10, 19))]
    t = S.table(R.BANKS, companies, rows, docs, {"r": "rules", "p": "model"}, today, {"r": "Q2 results"})
    assert [q["quarter"] for q in t["quarters"]] == ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26", "Q2 FY26"]
    abc = t["companies"][0]["kpis"]
    g = abc["gnpa"][0]
    assert g["value"] == 1.24 and g["source"] == "rules" and g["document"]["page"] == 1 and g["document"]["title"] == "Q2 results"  # the results filing first
    assert g["label"] == "Gross NPA" and g["valueText"] == "1.24%" and g["periodKind"] == "quarter" and g["checked"] is True and g["status"] == "filed"
    assert g["kpi"] == "gnpa" and g["period"] == "Q2 FY27"
    blank_cell = abc["casa"][0]
    assert blank_cell["status"] == "not_filed" and blank_cell["label"] == "CASA ratio" and blank_cell["kpi"] == "casa"
    assert abc["car"][1]["value"] == 19.33 and abc["car"][4]["value"] == 19.83 and abc["car"][2]["value"] is None
    assert abc["car"][2]["reason"] == "no_document"
    assert abc["casa"][0]["value"] is None and abc["casa"][0]["reason"] == "not_found"
    xyz = t["companies"][1]["kpis"]
    assert all(c["value"] is None and c["why"] for lst in xyz.values() for c in lst)
    cov = t["coverage"]
    assert cov["cells"] == 2 * 10 * 5 and cov["filled"] == 15 and cov["filled"] + cov["notFilled"] == cov["cells"]
    assert cov["companiesWithAValue"] == 1 and cov["byKpi"]["gnpa"]["filled"] == 3 and cov["byKpi"]["casa"]["filled"] == 0
    assert sum(cov["byReason"].values()) == cov["notFilled"]


def test_a_document_belongs_to_the_one_quarter_it_reports_on():
    assert S.reports_on(date(2026, 10, 18)) == date(2026, 9, 30) and S.reports_on(date(2026, 5, 20)) == date(2026, 3, 31)
    assert S.reports_on(date(2026, 10, 1)) == date(2026, 9, 30) and S.reports_on(date(2026, 9, 30)) == date(2026, 6, 30)
    # a presentation filed in October is Q2's: Q1's CASA cell has no document of its own (it was once counted for Q1 too)
    deck = _d("p", R.DECK, date(2026, 10, 19))
    t = S.table(R.BANKS, [{"symbol": "ABCBANK", "name": "ABC Bank"}], [], [deck], {"p": "model"}, date(2026, 12, 20))
    casa = t["companies"][0]["kpis"]["casa"]
    assert casa[0]["reason"] == "not_found" and casa[1]["reason"] == "no_document"


def test_value_text_is_the_house_format():
    assert S.value_text(1.2, "%") == "1.2%" and S.value_text(-0.125, "%") == "-0.12%" and S.value_text(19.0, "%") == "19%"
    assert S.value_text(260876.4, "cr") == "₹2,60,876 Cr" and S.value_text(950, "cr") == "₹950 Cr" and S.value_text(-12345678, "cr") == "-₹1,23,45,678 Cr"


def test_the_quarters_start_from_what_the_industry_has():
    assert S.quarters(date(2026, 12, 20), None)[0] == date(2026, 9, 30)                       # Q2 results were due by 14 Nov
    assert S.quarters(date(2026, 11, 1), None)[0] == date(2026, 6, 30)                        # Q2 not due everywhere yet, nothing seen
    assert S.quarters(date(2026, 11, 1), date(2026, 9, 30))[0] == date(2026, 9, 30)           # a bank has filed Q2
    assert S.due_by(date(2026, 3, 31)) == date(2026, 5, 30) and S.due_by(Q2) == date(2026, 11, 14)


# ---------------------------------------------------------------------------------------------------- 5. the job and the routes
BANKS = [("ZZABANK", "Private Sector Bank", "ZZ A Bank"), ("ZZBBANK", "Public Sector Bank", "ZZ B Bank"), ("ZZCBANK", "Other Bank", "ZZ C Bank")]


@pytest.fixture
async def unseed887(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        syms = [b[0] for b in BANKS]
        await c.execute("DELETE FROM kpi_rule_values WHERE symbol = ANY($1::text[])", syms)
        await c.execute("DELETE FROM kpi_rule_reads WHERE symbol = ANY($1::text[])", syms)
        await c.execute("DELETE FROM document_pages WHERE symbol = ANY($1::text[])", syms)
        await c.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[])", syms)
        await c.execute("DELETE FROM companies WHERE symbol = ANY($1::text[])", syms)


async def _seed(st):
    async with st.pool.acquire() as c:
        # only these banks: the test database's other bank documents would be read too
        await c.execute("DELETE FROM kpi_rule_reads WHERE symbol IN (SELECT symbol FROM company_classification WHERE industry = 'Banks')")
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING", [(s, n) for s, _, n in BANKS])
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', $2, 'test', 1) ON CONFLICT (symbol) DO UPDATE "
                            "SET industry = 'Banks', basic_industry = EXCLUDED.basic_industry", [(s, b) for s, b, _ in BANKS])
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, $4, $5, $6::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", [
                                ("https://x/zza-q2.pdf", "ZZABANK", R.RESULTS, "Q2 FY27 results", date(2026, 10, 18), json.dumps([HEAD_Q2 + RATIOS_Q2])),
                                ("https://x/zzb-q2.pdf", "ZZBBANK", R.RESULTS, "Q2 FY27 results", date(2026, 11, 5), json.dumps(["scanned"])),
                                ("https://x/zza-deck.pdf", "ZZABANK", R.DECK, "Q2 FY27 presentation", date(2026, 10, 18), json.dumps(["CASA 34.1%"])),
                            ])


@pg
async def test_the_job_reads_the_banks_results_filings_by_rules_and_never_calls_out(store, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    await _seed(store)
    assert await S.has_work(store) is True
    res = await S.run(store)
    assert res["read"] >= 2 and res["values"] >= 15 and res["withValues"] >= 1
    async with store.pool.acquire() as c:
        n = await c.fetchval("SELECT count(*) FROM kpi_rule_values WHERE symbol = 'ZZABANK'")
        st = dict(await c.fetch("SELECT link, status FROM kpi_rule_reads WHERE symbol LIKE 'ZZ%'"))
    # the 15 ratios of the results filing, and the CASA ratio of the presentation (the bank deck reader, 23 Dec; #873 M6-05)
    assert n == 16 and st == {"https://x/zza-q2.pdf": "ok", "https://x/zzb-q2.pdf": "none", "https://x/zza-deck.pdf": "ok"}
    async with store.pool.acquire() as c:
        casa = await c.fetchrow("SELECT value, reader, period, page FROM kpi_rule_values WHERE symbol = 'ZZABANK' AND kpi = 'casa'")
    assert dict(casa) == {"value": 34.1, "reader": "bank-deck-3", "period": "Q2 FY27", "page": 1}
    assert await S.has_work(store) is False                                                   # nothing read twice
    again = await S.run(store)
    assert again["read"] == 0


@pg
async def test_the_public_routes_give_the_table_and_a_banks_block(app):  # noqa: F811
    st = app.state.store
    await _seed(st)
    await S.run(st)
    async with new_client(app) as out:                                                         # a visitor: the filings are the same for everyone
        r = await out.get("/api/kpi-registry")
        assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
        assert r.json()["industries"][0]["key"] == "banks" and len(r.json()["industries"][0]["kpis"]) == 10
        t = (await out.get("/api/kpi-registry/industry/private-sector-bank")).json()
        assert t["nseName"] == "Private Sector Bank" and [c["symbol"] for c in t["companies"] if c["symbol"].startswith("ZZ")] == ["ZZABANK"]
        allb = (await out.get("/api/kpi-registry/industry/banks")).json()
        zz = {c["symbol"]: c for c in allb["companies"] if c["symbol"].startswith("ZZ")}
        assert set(zz) == {"ZZABANK", "ZZBBANK", "ZZCBANK"}                                     # every listed bank, filed or not
        assert allb["coverage"]["cells"] == allb["coverage"]["companies"] * 10 * 5
        b = (await out.get("/api/kpi-registry/company/ZZABANK")).json()
        assert b["industry"] == "Banks" and b["company"]["name"] == "ZZ A Bank"
        g = b["company"]["kpis"]["gnpa"]
        assert g[0]["quarter"] == "Q2 FY27" and g[0]["value"] == 1.24 and g[0]["document"]["link"] == "https://x/zza-q2.pdf"
        assert g[0]["id"].startswith("rules:") and g[0]["updatedAt"] and g[0]["checked"] is True
        casa = b["company"]["kpis"]["casa"][0]                                                  # the deck, read by the bank deck reader
        assert casa["value"] == 34.1 and casa["document"]["link"] == "https://x/zza-deck.pdf" and casa["id"].startswith("rules:")
        assert b["company"]["kpis"]["nim"][0]["reason"] == "not_found"                      # read, and it prints no margin
        zb = (await out.get("/api/kpi-registry/company/ZZBBANK")).json()["company"]["kpis"]["gnpa"][0]
        assert zb["value"] is None and zb["reason"] == "not_found"
        zc = (await out.get("/api/kpi-registry/company/ZZCBANK")).json()["company"]["kpis"]["gnpa"][0]
        assert zc["value"] is None and zc["reason"] == "no_document"
        rd = (await out.get("/api/kpi-registry/readers")).json()["readers"]             # what the rule readers read and dropped, counts only
        assert rd[BR.READER]["files"] == {"ok": 1, "none": 1} and rd[BR.READER]["values"]["rows"] == 15
        assert rd[__import__("finlit.kpireg.insurance_results", fromlist=["READER"]).READER]["values"]["rows"] == 0
        assert (await out.get("/api/kpi-registry/industry/textiles-apparels")).status_code == 404
        assert (await out.get("/api/kpi-registry/company/bad%20sym")).status_code == 400
        assert (await out.get("/api/kpi-registry/company/ZZNOTCLASSIFIED")).json()["industry"] is None           # no NSE industry kept
