"""Task #797 (FinLit AI plan A12b part 2, part of #790): more readers of unlisted companies' reported figures.

The General Insurance Council's monthly flash report (non-life insurers; IRDAI's robots.txt keeps every automated reader off its site) and FADA's
monthly vehicle retail release (makers; SIAM's maker-wise detail is sold). Each reader is proved on the real releases of several months
(GI Council: September, October and November 2026; FADA: October and November 2026), recorded on 18 Dec 2026, with the checks that refuse a
table that does not add up.
"""
from __future__ import annotations

import io
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from finlit.unlisted import job as J
from finlit.unlisted import store as S
from finlit.unlisted.readers import fada, gic
from finlit.world.adapters.base import BadAnswer
from finlit.world.adapters.http import Http
from test_integration import store  # noqa: F401
from test_unlisted_791 import _fresh

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "unlisted"
GIC = {m: (FIX / f"gic_flash_{m}_2026.txt").read_text() for m in ("september", "october", "november")}
FADA = {m: (FIX / f"fada_{m}_2026_pages.txt").read_text().split("\n\f\n") for m in ("oct", "nov")}
LISTED = {S.norm(n): "X" for n in ("ICICI Lombard General Insurance Company Ltd", "Go Digit General Insurance Ltd", "The New India Assurance Company Ltd",
                                    "Niva Bupa Health Insurance Company Ltd", "Star Health and Allied Insurance Company Ltd", "Maruti Suzuki India Ltd",
                                    "Tata Motors Ltd", "Mahindra & Mahindra Ltd", "Hyundai Motor India Ltd", "Hero MotoCorp Ltd", "TVS Motor Company Ltd",
                                    "Bajaj Auto Ltd", "Eicher Motors Ltd", "Ashok Leyland Ltd", "Escorts Kubota Ltd", "Ather Energy Ltd")}
GIC_PDF = "https://www.gicouncil.in/Industry%20Statistics/Flash%20Figures/Year_2026/flash-report-november-2026.pdf"
FADA_PDF = "https://www.fada.in/images/press-release/16b1629a8e2526FADA%20Releases%20November%202026%20Vehicle%20Retail%20Data.pdf"


def _gic(month: str, text: str = None):
    reg = S.load_register()
    return gic.parse(text if text is not None else GIC[month], f"{month.capitalize()} 2026", GIC_PDF, S.source_names(reg, "gic"),
                     S.listed_for(reg, "gic", LISTED))


def _fada(m: str, pages=None):
    reg = S.load_register()
    return fada.parse(pages if pages is not None else FADA[m], FADA_PDF, S.source_names(reg, "fada"), S.listed_for(reg, "fada", LISTED))


# ---------- GI Council ----------
def test_gic_finds_the_newest_report():
    assert gic.newest((FIX / "gic_flash_list.html").read_text()) == ("November 2026", GIC_PDF)
    with pytest.raises(BadAnswer):
        gic.newest("<html></html>")


@pytest.mark.parametrize("month", ["september", "october", "november"])
def test_gic_reads_every_month_the_same_way(month):
    figs, totals, unmatched, seen_listed, refused = _gic(month)
    assert refused == []
    assert len({f.company for f in figs}) == 29 and len(figs) == 87
    assert {"ICICI Lombard General Insurance Co Ltd", "Go Digit General Insurance Ltd", "The New India Assurance Co Ltd"} <= set(seen_listed)
    assert "Prudential HCL Health Insurance Limited" in unmatched
    assert {t.measure for t in totals} == {"non_life_gross_direct_premium_month", "non_life_gross_direct_premium_ytd"}
    assert all(S.refusal(f, {"status": "unlisted"}) is None for f in figs)
    assert all(f.unit in ("rupees crore", "percent") and f.page == 1 and "(Rs. In Crs.)" in f.quote for f in figs)


def test_gic_values_are_the_printed_ones():
    figs, totals, *_ = _gic("november")
    by = {(f.company, f.measure): f for f in figs}
    tata = by[("tata-aig-general-insurance", "gross_direct_premium_month")]
    assert tata.value == Decimal("1777.10") and tata.period == "November 2026" and tata.period_end == date(2026, 11, 30)
    assert by[("tata-aig-general-insurance", "gross_direct_premium_ytd")].period == "April - November 2026"
    assert by[("tata-aig-general-insurance", "market_share_gdp_ytd")].value == Decimal("6.68")
    assert by[("sbi-general-insurance", "gross_direct_premium_ytd")].value == Decimal("11578.20")
    assert by[("care-health-insurance", "gross_direct_premium_month")].value == Decimal("1010.93")
    assert ("kshema-general-insurance", "gross_direct_premium_month") in by                    # its growth printed without a % sign
    assert {t.measure: t.value for t in totals}["non_life_gross_direct_premium_ytd"] == Decimal("243122.92")
    # September: a new insurer's empty cells stay empty (layout mode places every number in its column)
    sep, *_ = _gic("september")
    assert {(f.company, f.measure): f.value for f in sep}[("tata-aig-general-insurance", "gross_direct_premium_month")] == Decimal("2117.03")


def test_gic_refuses_a_group_that_does_not_add_up_and_a_wrong_month():
    text = GIC["november"].replace("1,777.10", "1,787.10", 1)          # Tata AIG's month changed: the General Insurers no longer add up
    figs, _, _, _, refused = _gic("november", text)
    assert any("add up" in r for r in refused)
    assert not any(f.company == "tata-aig-general-insurance" for f in figs)
    assert any(f.company == "care-health-insurance" for f in figs)                          # the other groups still count
    with pytest.raises(BadAnswer):
        gic.parse(GIC["november"], "October 2026", GIC_PDF, {}, {})
    with pytest.raises(BadAnswer):
        gic.parse("nothing here", "November 2026", GIC_PDF, {}, {})


# ---------- FADA ----------
def test_fada_finds_the_newest_monthly_release_not_a_festive_one():
    assert fada.newest((FIX / "fada_home.html").read_text()) == FADA_PDF
    with pytest.raises(BadAnswer):
        fada.newest('<a href="images/press-release/x_42 Days Festive Vehicle Retail Data 2026.pdf">x</a>')


@pytest.mark.parametrize("m,month", [("oct", "October 2026"), ("nov", "November 2026")])
def test_fada_reads_all_six_classes_every_month(m, month):
    got, figs, totals, unmatched, seen_listed, refused = _fada(m)
    assert got == month and refused == []
    assert {t.measure for t in totals} == {f"retail_units_{c}_all" for c in ("2w", "3w", "cv", "ce", "pv", "tractor")}
    assert len({f.company for f in figs}) == 34 and len(figs) == 70
    assert "HYUNDAI MOTOR INDIA LTD" in seen_listed and not any(u.lower().startswith("others") for u in unmatched)
    assert all(S.refusal(f, {"status": "unlisted"}) is None for f in figs)


def test_fada_values_names_and_the_first_row_of_a_name_printed_twice():
    _, figs, totals, *_ = _fada("nov")
    by = {(f.company, f.measure): f for f in figs}
    kia = by[("kia-india", "retail_units_pv")]
    assert kia.value == Decimal("31600") and kia.page == 12 and kia.unit == "vehicles" and kia.period_end == date(2026, 11, 30)
    assert "KIA INDIA PRIVATE LIMITED 31,600 6.67%" in kia.quote
    assert by[("kia-india", "retail_share_pv")].value == Decimal("6.67")
    assert by[("honda-motorcycle-and-scooter-india", "retail_units_2w")].value > 0
    assert {t.measure: t.value for t in totals}["retail_units_pv_all"] == Decimal("473673")
    # VE Commercial Vehicles is printed twice (the group line, then a division): its first row, the company's total, is read
    pv_rows = [f for f in figs if f.company == "ve-commercial-vehicles" and f.measure == "retail_units_cv"]
    assert len(pv_rows) == 1
    # October: names that wrap onto a second line are joined ("TATA HITACHI ... PVT" + "LTD 200 2.69% ...")
    _, octf, *_ = _fada("oct")
    assert {(f.company, f.measure): f.value for f in octf}[("tata-hitachi-construction-machinery", "retail_units_ce")] == Decimal("200")


def test_fada_refuses_a_table_whose_shares_do_not_check():
    pages = [p.replace("KIA INDIA PRIVATE LIMITED 31,600", "KIA INDIA PRIVATE LIMITED 41,600") for p in FADA["nov"]]
    _, figs, _, _, _, refused = _fada("nov", pages)
    assert any(r.startswith("pv:") for r in refused)
    assert not any(f.measure.endswith("_pv") for f in figs) and any(f.measure.endswith("_2w") for f in figs)


def test_the_job_reads_the_new_families_and_records_the_second_routes():
    assert {"amfi", "trai", "gic", "fada"} <= {f.name for f in J.BUILT}
    assert "fada" not in J.NOT_BUILT and "gic" not in J.NOT_BUILT
    for fam in ("listed_debt_results", "mca_master", "rbi_bank_tables", "irdai", "siam"):
        why = J.NOT_BUILT[fam][1]
        assert "route" in why.lower(), fam                                                 # the owner's rule: two free routes for every need
    assert "robots.txt" in J.NOT_BUILT["irdai"][1] and "418" in J.NOT_BUILT["rbi_bank_tables"][1]


# ---------- the job, end to end (Postgres) ----------
def _pdf(pages):
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A3))
    for text in pages:
        c.setFont("Courier", 6)
        y = 820
        for line in text.splitlines():
            c.drawString(10, y, line[:330])
            y -= 7
            if y < 10:
                break
        c.showPage()
    c.save()
    return buf.getvalue()


@pg
async def test_the_job_stores_insurers_makers_and_the_industry_totals(store, monkeypatch):  # noqa: F811
    await _fresh(store)
    gic_pdf, fada_pdf = _pdf([GIC["november"]]), _pdf(FADA["nov"])
    calls: list = []

    def handler(req: httpx.Request) -> httpx.Response:
        u = str(req.url)
        calls.append(u)
        if u.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")
        if u == gic.LIST:
            return httpx.Response(200, text=(FIX / "gic_flash_list.html").read_text())
        if u == GIC_PDF:
            return httpx.Response(200, content=gic_pdf)
        if u == fada.HOME:
            return httpx.Response(200, text=(FIX / "fada_home.html").read_text())
        if u == FADA_PDF:
            return httpx.Response(200, content=fada_pdf)
        return httpx.Response(404)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    out = await J.run(store, http=Http(client=client, redis=None, gap_s=0, per_run=50), families=["gic", "fada"])
    await client.aclose()
    g, f = out["families"]["gic"], out["families"]["fada"]
    assert g["state"] == "ok" and g["stored"] > 50 and g["totals"] == 2, g
    assert f["state"] == "ok" and f["stored"] > 50 and f["totals"] == 6, f
    # the two families' own totals, exactly; the coverage count is those plus the official totals of the checked per-industry files
    # (docs/learn-deep/unlisted, reader "file:<doc_id>"), which grow as reports are written (Non-Ferrous Metals: IBM's mineral statistics)
    async with store.pool.acquire() as conn:
        mine = await conn.fetchval("SELECT count(*) FROM unlisted_industry_total WHERE superseded_at IS NULL AND reader IN ('gic', 'fada')")
        files = await conn.fetchval("SELECT count(*) FROM unlisted_industry_total WHERE superseded_at IS NULL AND reader LIKE 'file:%'")
    assert mine == 8
    assert out["coverage"]["industry_totals"] == mine + files
    ins = {c["key"]: c for c in await S.figures_for_doc(store.pool, "A-I-financial-services--insurance")}
    assert "tata-aig-general-insurance" in ins and "icici-lombard-general-insurance" not in ins
    assert any(x["measure"] == "gross_direct_premium_ytd" for x in ins["tata-aig-general-insurance"]["figures"])
    tot = await S.totals_for_doc(store.pool, "A-I-automobile-and-auto-components--automobiles")
    assert {t["measure"] for t in tot} >= {"retail_units_pv_all", "retail_units_2w_all"}
    autos = {c["key"] for c in await S.figures_for_doc(store.pool, "A-I-automobile-and-auto-components--automobiles")}
    assert {"kia-india", "toyota-kirloskar-motor", "honda-motorcycle-and-scooter-india"} <= autos
