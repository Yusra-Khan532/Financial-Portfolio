"""Task #887 (UPGRADE-PLAN.md L1a), group 2: IT, Pharma, Cement and Autos in the Industry KPI registry.

1. Each industry's KPIs are the measures task #763 reads (one vocabulary), each with definition, unit, where filed, how read and the reason when
   not filed; the NSE levels. 2. The house format of every unit. 3. The table: a company's figure from its presentation (company_kpis), the
   others with their reasons; the public routes for an IT company and the IT table.
"""
from __future__ import annotations

import json
import re
from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import service as S
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

FOUR = (R.IT, R.PHARMA, R.CEMENT, R.AUTOS)


def test_the_four_industries_use_the_measures_task_763_reads():
    for ind in FOUR:
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        assert ind.key in K.INDUSTRY.values() and ind.levels[0] == ("industry", K.INDUSTRY_NAME[ind.key])
        for k in ind.kpis:
            assert k.name and k.definition and k.read and k.not_filed and k.filed and k.sources == (k.id,) and not k.required
            assert k.unit == K.ALL_KEYS[k.id].unit, k.id                                     # the unit the reader keeps it in
    assert R.find("it-software")[0] is R.IT and R.find("2-3-wheelers")[1:] == ("basic_industry", "2/3 Wheelers")
    assert R.find("computers-software-consulting")[0] is R.IT and R.find("biotechnology")[0] is R.PHARMA
    assert R.for_classification("Cement & Cement Products", None) is R.CEMENT
    assert not {"IT - Software", "Automobiles"} & set(R.PLANNED)


def test_their_wording_describes_and_never_advises():
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for i in FOUR for k in i.kpis) + " ".join(i.note for i in FOUR)
    banned = re.compile(r"(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)", re.I)
    assert not banned.findall(words), banned.findall(words)     # whole words, as the site's other wording tests ("selling price" is a measure)


@pytest.mark.parametrize("value, unit, text", [
    (1.24, "%", "1.24%"), (260876.4, "cr", "₹2,60,876 Cr"), (-950, "cr", "-₹950 Cr"), (1520.5, "usd_mn", "US$ 1,520.5 mn"),
    (342000, "count", "3,42,000"), (1234567, "units", "12,34,567"), (9.1, "mt", "9.1 mn t"), (154.86, "mtpa", "154.86 MTPA"),
    (5320, "rs_t", "₹5,320/t"), (812345, "rs", "₹8,12,345"),
])
def test_every_unit_has_its_house_format(value, unit, text):
    assert S.value_text(value, unit) == text


def test_an_it_companys_presentation_figure_fills_its_cell_and_the_rest_say_why():
    today = date(2026, 12, 20)
    deck = {"link": "https://x/infy-q2.pdf", "symbol": "ZZIT", "kind": R.DECK, "filed": date(2026, 10, 16), "title": "Q2 FY27 fact sheet"}
    row = {"id": 7, "symbol": "ZZIT", "kpi": "attrition", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 14.1, "unit": "%",
           "basis": None, "source": "filing", "link": deck["link"], "kind": R.DECK, "filed": deck["filed"], "page": 4,
           "quote": "Attrition (LTM) 14.1%", "made_at": "2026-12-20T10:00:00+00:00"}
    t = S.table(R.IT, [{"symbol": "ZZIT", "name": "ZZ IT", "basic_industry": "Computers - Software & Consulting"}], [row], [deck],
                {deck["link"]: "model"}, today)
    k = t["companies"][0]["kpis"]
    a = k["attrition"][0]
    assert a["value"] == 14.1 and a["valueText"] == "14.1%" and a["id"] == "filing:7" and a["document"]["page"] == 4 and a["label"] == "Attrition"
    u = k["utilisation"][0]
    assert u["value"] is None and u["reason"] == "not_printed" and "Many companies stopped printing it" in u["why"]
    assert k["headcount"][1]["reason"] == "no_document"
    assert t["coverage"]["cells"] == 10 * 5 and t["coverage"]["filled"] == 1          # 10 IT KPIs: the BFSI share (M6-11), the employee cost share (results_derived)


# ---------------------------------------------------------------------------------------------------- the routes
@pytest.fixture
async def unseed_four(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        await c.execute("DELETE FROM company_kpis WHERE symbol = 'ZZIT'")
        await c.execute("DELETE FROM document_pages WHERE symbol = 'ZZIT'")
        await c.execute("DELETE FROM company_classification WHERE symbol = 'ZZIT'")
        await c.execute("DELETE FROM companies WHERE symbol = 'ZZIT'")


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_four")
async def test_the_routes_give_an_it_companys_block_and_the_it_table(app):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ('ZZIT', 'ZZ IT') ON CONFLICT (symbol) DO NOTHING")
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ('ZZIT', 'Information Technology', 'Information Technology', 'IT - Software', 'Computers - Software & Consulting', 'test', 1) "
                        "ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry")
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ('https://x/zzit-q2.pdf', 'ZZIT', $1, 'Q2', $2, $3::jsonb) "
                        "ON CONFLICT (link) DO NOTHING", R.DECK, date(2026, 10, 16), json.dumps(["Attrition (LTM) 14.1%"]))
        await c.execute("INSERT INTO company_kpis (symbol, industry, measure, period, period_end, value, unit, value_std, unit_std, source, link, kind, filed, page, quote) "
                        "VALUES ('ZZIT', 'it', 'attrition', 'Q2 FY27', $1, 14.1, '%', 14.1, '%', 'filing', 'https://x/zzit-q2.pdf', $2, $3, 1, 'Attrition (LTM) 14.1%')",
                        date(2026, 9, 30), R.DECK, date(2026, 10, 16))
    async with new_client(app) as out:
        b = (await out.get("/api/kpi-registry/company/ZZIT")).json()
        assert b["industry"] == "IT - Software" and b["company"]["kpis"]["attrition"][0]["valueText"] == "14.1%"
        assert len(b["kpis"]) == 10                                                  # with the BFSI share (M6-11) and the employee cost share
        t = (await out.get("/api/kpi-registry/industry/it-software")).json()
        assert "ZZIT" in [c["symbol"] for c in t["companies"]] and t["coverage"]["kpis"] == 10
        reg = (await out.get("/api/kpi-registry")).json()
        assert [i["key"] for i in reg["industries"]][:5] == ["banks", "it", "pharma", "cement", "autos"]
