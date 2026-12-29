"""Task #887, the M6 gaps behind the nightly answer check (A12b, #873; the coordinator, 23 Dec 2026).

- M6-04 asks each named cement company's realisation and cost per tonne. Neither is comparable across companies (cement-only or cement and clinker
  tonnes, freight in or out, domestic grey cement or the whole group), so both stay comparable=False and are read against the company's own past.
  The registry now holds `cost_per_tonne`: as the company prints it, or, when it prints realisation and EBITDA per tonne in one document for one
  quarter, that realisation less that EBITDA per tonne, said so in its basis and quoting both lines.
- M6-11 asks the BFSI share of the large IT companies. TCS and Infosys report their Reg 33 segments by industry vertical, so the share is in their
  results filing's segment table, which the company-mix job (#889, segments.py) already keeps with its page and line. The registry's
  `vertical_bfsi` is that row's share, and a results filing counts as read for it only once the segment reader has read it.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import service as S
from test_integration import store  # noqa: F401

Q2, Q1 = date(2026, 9, 30), date(2026, 6, 30)
FILED = date(2026, 10, 20)


def _v(kpi, value, link="deck", page=7, quote=None, period_end=Q2, source="rules", unit="rs_t", symbol="ZZCEM", **kw):
    return {"id": 1, "symbol": symbol, "kpi": kpi, "period": S.quarter_label(period_end), "period_end": period_end, "value": value, "unit": unit,
            "basis": kw.get("basis", "consolidated"), "link": link, "kind": kw.get("kind", R.DECK), "filed": FILED, "page": page,
            "quote": quote or f"{kpi} {value}", "made_at": None, "source": source}


# ---------------------------------------------------------------------------------------------------- 1. the registry
def test_cost_per_tonne_and_bfsi_are_in_the_registry_on_their_own_basis():
    c = R.CEMENT.kpis[R.CEMENT.kpi_ids.index("cost_per_tonne")]
    assert c.unit == "rs_t" and c.comparable is False and c.sources == ("cost_per_tonne",) and not c.required
    assert "realisation" in c.definition.lower() and "ebitda per tonne" in c.definition.lower()
    r = R.CEMENT.kpis[R.CEMENT.kpi_ids.index("realisation")]
    assert r.comparable is False                                                 # still never ranked across companies
    b = R.IT.kpis[R.IT.kpi_ids.index("vertical_bfsi")]
    assert b.unit == "%" and b.comparable is False and b.filed == (R.RESULTS, R.DECK) and b.segment and b.segment[0] == "business"   # the deck reader too (A14, agreed)
    assert "segment" in b.not_filed.lower()
    for ind in (R.CEMENT, R.IT):                                                 # one vocabulary with ask/kpis.py
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        for k in ind.kpis:
            assert k.unit == K.ALL_KEYS[k.id].unit, k.id
    assert K.PROMPT_VERSION == "kpi-2"                                           # no re-read of what the model already read


# ---------------------------------------------------------------------------------------------------- 2. cost per tonne
def test_cost_per_tonne_is_realisation_less_ebitda_per_tonne_from_one_document():
    vals = [_v("realisation", 5400, quote="Realisation (Rs/t) 5,400 5,310", page=7),
            _v("ebitda_per_tonne", 1100, quote="EBITDA/t (Rs) 1,100 980", page=8)]
    out = S.derive_cost(vals)
    assert len(out) == 1
    c = out[0]
    assert c["kpi"] == "cost_per_tonne" and c["value"] == 4300 and c["unit"] == "rs_t" and c["source"] == "derived"
    assert c["link"] == "deck" and c["page"] == 7 and c["period_end"] == Q2 and c["kind"] == R.DECK
    assert "realisation less EBITDA per tonne" in c["basis"] and "consolidated" in c["basis"]
    assert "Realisation (Rs/t) 5,400 5,310" in c["quote"] and "EBITDA/t (Rs) 1,100 980" in c["quote"] and "p.8" in c["quote"]


def test_no_cost_per_tonne_is_made_up_across_documents_quarters_units_or_bases():
    assert S.derive_cost([_v("realisation", 5400, link="a"), _v("ebitda_per_tonne", 1100, link="b")]) == []
    assert S.derive_cost([_v("realisation", 5400), _v("ebitda_per_tonne", 1100, period_end=Q1)]) == []
    assert S.derive_cost([_v("realisation", 5400), _v("ebitda_per_tonne", 1100, unit="rs")]) == []
    assert S.derive_cost([_v("realisation", 5400), _v("ebitda_per_tonne", 1100, basis="standalone")]) == []
    assert S.derive_cost([_v("realisation", 5400), _v("ebitda_per_tonne", 1100, symbol="OTHER")]) == []
    assert S.derive_cost([_v("realisation", 1000), _v("ebitda_per_tonne", 1100)]) == []          # never zero or below
    # a model read and a rule read of one document are each the company's figure, but never mixed into one sum
    assert S.derive_cost([_v("realisation", 5400), _v("ebitda_per_tonne", 1100, source="filing")]) == []
    # two readings of one line in one document (two columns, a typo): no single answer, so none
    assert S.derive_cost([_v("realisation", 5400), _v("realisation", 5450), _v("ebitda_per_tonne", 1100)]) == []


def test_a_printed_cost_per_tonne_comes_before_the_derived_one():
    vals = [_v("realisation", 5400), _v("ebitda_per_tonne", 1100)]
    printed = _v("cost_per_tonne", 4250, quote="Total cost per tonne 4,250")
    assert S.derive_cost(vals + [printed]) == []                                 # the company's own figure for that document: nothing derived
    other_doc = _v("cost_per_tonne", 4250, link="press", kind=R.RESULTS, quote="Total cost per tonne 4,250")
    chosen = S.pick(vals + S.derive_cost(vals) + [other_doc])
    assert chosen[("ZZCEM", "cost_per_tonne", Q2)]["value"] == 4250 and chosen[("ZZCEM", "cost_per_tonne", Q2)]["source"] == "rules"
    chosen = S.pick(vals + S.derive_cost(vals))
    assert chosen[("ZZCEM", "cost_per_tonne", Q2)]["source"] == "derived"


def test_the_cement_table_shows_the_derived_cost_with_its_basis_and_both_lines():
    today = date(2026, 12, 20)
    vals = [_v("realisation", 5400, quote="Realisation (Rs/t) 5,400"), _v("ebitda_per_tonne", 1100, quote="EBITDA/t 1,100", page=8)]
    docs = [{"link": "deck", "symbol": "ZZCEM", "kind": R.DECK, "filed": FILED, "title": None}]
    t = S.table(R.CEMENT, [{"symbol": "ZZCEM", "name": "ZZ Cement"}], vals + S.derive_cost(vals), docs, {"deck": "rules"}, today)
    c = t["companies"][0]["kpis"]["cost_per_tonne"][0]
    assert c["value"] == 4300 and c["valueText"] and "4,300" in c["valueText"] and c["source"] == "derived" and c["checked"] is True
    assert "realisation less EBITDA per tonne" in c["basis"] and c["document"]["page"] == 7
    assert c["id"] and c["id"].startswith("derived:")
    assert "0.00" not in json.dumps(t, default=str)


# ---------------------------------------------------------------------------------------------------- 3. the BFSI share from the segment table
def _seg(segment, share, kind="business", annual=False, period_end=Q2, link="res", sid=11):
    return {"id": sid, "symbol": "ZZIT", "kind": kind, "segment": segment, "period": "FY26" if annual else S.quarter_label(period_end),
            "period_end": period_end, "annual": annual, "share": share, "basis": "consolidated", "link": link, "kind_doc": R.RESULTS,
            "filed": FILED, "page": 12, "quote": f"{segment} 12,345 11,900", "made_at": None}


@pytest.mark.parametrize("name", ["Banking, Financial Services and Insurance", "Banking, Financial Services & Insurance", "BFSI",
                                  "Financial Services", "Financial services and insurance", "Banking, Financial Services and Insurance (BFSI)",
                                  "  Financial Services  "])
def test_the_bfsi_segment_is_found_by_the_names_companies_print(name):
    out = S.segment_values(R.IT, [_seg(name, 31.2)])
    assert [(v["kpi"], v["value"]) for v in out] == [("vertical_bfsi", 31.2)]


@pytest.mark.parametrize("name", ["Retail and Consumer Business", "Communication, Media and Technology", "Manufacturing", "Non-financial services",
                                  "Financial Services Software", "Insurance", "Others", "Banking"])
def test_other_segments_are_never_taken_for_bfsi(name):
    assert S.segment_values(R.IT, [_seg(name, 20.0)]) == []


def test_a_bfsi_share_is_kept_with_its_segment_name_page_line_and_only_quarterly_business_rows():
    out = S.segment_values(R.IT, [_seg("Banking, Financial Services and Insurance", 31.2),
                                  _seg("Banking, Financial Services and Insurance", 31.0, annual=True, period_end=date(2026, 3, 31), sid=12),
                                  _seg("Financial Services", 40.0, kind="geography", sid=13)])
    assert len(out) == 1
    v = out[0]
    assert v["unit"] == "%" and v["period"] == "Q2 FY27" and v["period_end"] == Q2 and v["kind"] == R.RESULTS and v["page"] == 12
    assert v["quote"] == "Banking, Financial Services and Insurance 12,345 11,900" and v["source"] == "rules" and v["id"] == "seg-11"
    assert "Banking, Financial Services and Insurance" in v["basis"] and "consolidated" in v["basis"] and "segments" in v["basis"]


def test_two_segments_that_could_each_be_bfsi_in_one_filing_give_none():
    assert S.segment_values(R.IT, [_seg("BFSI", 20.0, sid=1), _seg("Financial Services", 11.0, sid=2)]) == []


def test_industries_with_no_segment_kpi_take_nothing_from_the_segment_table():
    assert S.segment_values(R.CEMENT, [_seg("Banking, Financial Services and Insurance", 31.2)]) == []
    assert S.segment_values(R.BANKS, [_seg("Financial Services", 31.2)]) == []


def test_a_results_filing_counts_as_read_for_bfsi_only_once_the_segment_reader_has_read_it():
    k = R.IT.kpis[R.IT.kpi_ids.index("vertical_bfsi")]
    res = {"link": "res", "symbol": "ZZIT", "kind": R.RESULTS, "filed": FILED, "title": None}
    today = date(2026, 12, 20)
    r = S.reason(k, "ZZ IT", Q2, today, [res], {"res": "rules"})                 # read by the IT deck reader, not by the segment reader
    assert r["reason"] == "not_read" and r["document"]["link"] == "res"
    r = S.reason(k, "ZZ IT", Q2, today, [res], {"res": "rules", "seg:res": "segments"})
    assert r["reason"] == "not_printed" and "segment" in r["why"].lower()
    # every other KPI still goes by its own readers only
    hc = R.IT.kpis[R.IT.kpi_ids.index("headcount")]
    assert S.reason(hc, "ZZ IT", Q2, today, [res], {"seg:res": "segments"})["reason"] == "not_read"


def test_the_it_table_shows_the_bfsi_share_from_the_segment_row():
    today = date(2026, 12, 20)
    docs = [{"link": "res", "symbol": "ZZIT", "kind": R.RESULTS, "filed": FILED, "title": "Q2 results"}]
    t = S.table(R.IT, [{"symbol": "ZZIT", "name": "ZZ IT"}], S.segment_values(R.IT, [_seg("BFSI", 31.2)]), docs,
                {"res": "rules", "seg:res": "segments"}, today, {"res": "Q2 results"})
    b = t["companies"][0]["kpis"]["vertical_bfsi"]
    assert b[0]["value"] == 31.2 and b[0]["valueText"] == "31.2%" and b[0]["id"] == "rules:seg-11" and b[0]["document"]["title"] == "Q2 results"
    assert b[1]["reason"] == "no_document"


# ---------------------------------------------------------------------------------------------------- 4. from the database
@pytest.fixture
async def unseed_m6(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("company_segment_values", "company_segment_reads", "kpi_rule_values", "kpi_rule_reads", "document_pages", "company_classification",
                  "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", ["ZZM6IT", "ZZM6CEM"])   # nosec B608 - constant table names


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_m6")
async def test_the_tables_read_the_segment_rows_and_derive_the_cost_from_the_database(store):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING",
                            [("ZZM6IT", "ZZ M6 IT"), ("ZZM6CEM", "ZZ M6 Cement")])
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'x', 'x', $2, $3, 'test', 1) ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, "
                            "basic_industry = EXCLUDED.basic_industry",
                            [("ZZM6IT", "IT - Software", "Computers - Software & Consulting"),
                             ("ZZM6CEM", "Cement & Cement Products", "Cement & Cement Products")])
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, $4, $5, '[]'::jsonb) "
                            "ON CONFLICT (link) DO NOTHING",
                            [("https://x/m6it-q2.pdf", "ZZM6IT", R.RESULTS, "Q2 results", FILED),
                             ("https://x/m6cem-deck.pdf", "ZZM6CEM", R.DECK, "Q2 presentation", FILED)])
        await c.execute("INSERT INTO company_segment_values (symbol, kind, segment, period, period_end, annual, revenue, unit, revenue_cr, share, "
                        "basis, total_basis, link, kind_doc, filed, page, quote, reader) VALUES ('ZZM6IT', 'business', "
                        "'Banking, Financial Services and Insurance', 'Q2 FY27', $1, false, 12345, 'crore', 12345, 31.2, 'consolidated', "
                        "'the printed total', 'https://x/m6it-q2.pdf', $2, $3, 12, 'Banking, Financial Services and Insurance 12,345', "
                        "'segments-results-1')", Q2, R.RESULTS, FILED)
        await c.execute("INSERT INTO company_segment_reads (link, symbol, reader, status) VALUES ('https://x/m6it-q2.pdf', 'ZZM6IT', "
                        "'segments-results-1', 'ok')")
        for kpi, val, page, quote in (("realisation", 5400, 7, "Realisation (Rs/t) 5,400"), ("ebitda_per_tonne", 1100, 8, "EBITDA/t 1,100")):
            await c.execute("INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                            "VALUES ('ZZM6CEM', $1, 'Q2 FY27', $2, $3, 'rs_t', 'consolidated', 'https://x/m6cem-deck.pdf', $4, $5, $6, $7, "
                            "'cement-deck-1')", kpi, Q2, val, R.DECK, FILED, page, quote)
        await c.execute("INSERT INTO kpi_rule_reads (link, symbol, reader, status) VALUES ('https://x/m6cem-deck.pdf', 'ZZM6CEM', 'cement-deck-1', 'ok')")
        it = await S.company_table(c, "ZZM6IT", date(2026, 12, 20))
        cem = await S.company_table(c, "ZZM6CEM", date(2026, 12, 20))
    b = it["company"]["kpis"]["vertical_bfsi"][0]
    assert b["value"] == 31.2 and b["document"]["page"] == 12 and "Banking, Financial Services and Insurance" in b["basis"]
    hc = it["company"]["kpis"]["headcount"][0]
    assert hc["value"] is None and hc["reason"] == "not_read"                    # the segment reader's read is not the IT reader's
    cost = cem["company"]["kpis"]["cost_per_tonne"][0]
    assert cost["value"] == 4300 and cost["source"] == "derived" and cost["document"]["page"] == 7
