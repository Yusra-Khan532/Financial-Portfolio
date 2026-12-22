"""Task #893: FADA's tractor category and the listed makers' retail shares in alt-data's vehicles family (FinLit AI plan A9).

Fixtures are the real FADA releases already in the repository: tests/fixtures/unlisted/fada_nov_2026_pages.txt and fada_oct_2026_pages.txt
(the text of FADA's November and October 2026 releases as pypdf reads them, recorded for A12b on 18 Dec 2026) and
tests/fixtures/altdata/fada_nov2026.json (the first three pages of the November release). No test makes a network request."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from finlit.altdata import job, makers, series, store
from finlit.altdata.readers import vehicles
from finlit.unlisted import store as unlisted_store
from finlit.unlisted.readers import fada as unlisted_fada
from test_integration import make_settings, store as pgstore  # noqa: F401

pg = pytest.mark.integration
ROOT = Path(__file__).parent / "fixtures"
NOV = (ROOT / "unlisted" / "fada_nov_2026_pages.txt").read_text().split("\n\f\n")
OCT = (ROOT / "unlisted" / "fada_oct_2026_pages.txt").read_text().split("\n\f\n")
LINK = "https://www.fada.in/images/press-release/16b1629a8e2526FADA%20Releases%20November%202026%20Vehicle%20Retail%20Data.pdf"
KNOWN = list(unlisted_store.source_names(unlisted_store.load_register(), "fada"))


def _read(pages=NOV):
    pts, bad, notes = vehicles.read_release(pages, LINK, KNOWN)
    return {p.series: p for p in pts}, bad, notes or ""


def test_tractors_total_and_growth_on_last_year_kept_when_the_release_agrees():
    got, bad, notes = _read()
    assert bad is None
    t, g = got["veh_tractor"], got["veh_tractor_yoy"]
    assert t.value == 78226 and g.value == -39.68 and t.month == g.month == date(2026, 11, 1)
    assert t.link == g.link == LINK and t.published == g.published == date(2026, 12, 7)     # "07th December'26, New Delhi"
    assert "-39.6753%" in g.checked                                                       # 78,226 against last year's 1,29,675
    # a stated growth the tractor table does not confirm is not kept, and the reason is given
    off = [p.replace("Tractors 78,226 -39.68%", "Tractors 78,226 -38.68%") for p in NOV]
    got2, bad2, notes2 = _read(off)
    assert bad2 is None and "veh_tractor_yoy" not in got2 and "not the tractor table's" in notes2 and got2["veh_tractor"].value == 78226
    # the first three pages carry no tractor table: the growth is not kept on the release's word alone
    first3 = json.loads((ROOT / "altdata" / "fada_nov2026.json").read_text())["pages"]
    pts, bad3, notes3 = vehicles.read_release(first3, LINK, KNOWN)
    assert bad3 is None and {p.series for p in pts} == {"veh_2w", "veh_pv", "veh_cv", "veh_3w", "veh_tractor", "veh_ce", "veh_total"}
    assert "no tractor table" in notes3 and "no maker-wise table" in notes3
    assert vehicles.tractor_growth("\n".join(json.loads((ROOT / "altdata" / "fada_may2026.json").read_text())["pages"])) == 11.17   # bullet form


def test_listed_makers_units_and_shares_exactly_as_fada_prints_them():
    got, _, notes = _read()
    want = {"veh_2w_hero": (1194438, 35.28), "veh_2w_tvs": (619922, 18.31), "veh_2w_bajaj": (291951, 8.62), "veh_2w_royal_enfield": (119304, 3.52),
            "veh_2w_ather": (32818, 0.97), "veh_3w_bajaj": (45839, 35.71), "veh_3w_mm": (14724, 11.47), "veh_3w_tvs": (8048, 6.27),
            "veh_3w_atul": (3320, 2.59), "veh_cv_tata": (33367, 33.44), "veh_cv_mm": (29901, 29.97), "veh_cv_ashok_leyland": (17768, 17.81),
            "veh_cv_maruti": (4013, 4.02), "veh_cv_force": (1800, 1.80), "veh_cv_sml": (934, 0.94), "veh_ce_ace": (634, 9.35),
            "veh_ce_ajax": (423, 6.24), "veh_ce_escorts": (395, 5.82), "veh_pv_maruti": (190518, 40.22), "veh_pv_tata": (67252, 14.20),
            "veh_pv_mm": (63874, 13.48), "veh_pv_hyundai": (56774, 11.99), "veh_pv_force": (1109, 0.23),
            "veh_tractor_mm_tractor": (18340, 23.44), "veh_tractor_mm_swaraj": (14289, 18.27), "veh_tractor_escorts": (8539, 10.92)}
    for k, (units, share) in want.items():
        assert got[f"{k}_units"].value == units and got[f"{k}_share"].value == share, k
    maker_keys = {k for k in got if series.BY_KEY[k].company}
    assert maker_keys == {f"{k}_{x}" for k in want for x in ("units", "share")}
    p = got["veh_tractor_escorts_share"]
    assert p.month == date(2026, 11, 1) and p.link == LINK and p.published == date(2026, 12, 7)
    assert "Tractor OEM Nov'26, page 13" in p.checked and "ESCORTS KUBOTA LIMITED (AGRI MACHINERY GROUP) 8,539 10.92%" in p.checked
    # a name printed twice: the first row is FADA's group line, and the rows after it add up to it
    assert "group line, the sum of: MAHINDRA LAST MILE MOBILITY LTD, MAHINDRA & MAHINDRA LIMITED" in got["veh_3w_mm_units"].checked
    assert "SWITCH MOBILITY AUTOMOTIVE LTD" in got["veh_cv_ashok_leyland_units"].checked
    # Mahindra & Mahindra's two tractor divisions stay two rows: no combined figure is made up
    assert not any(k.startswith("veh_tractor_mm_units") or k == "veh_tractor_mm_share" for k in got)
    # Indo Farm is in October's construction table, not November's: said not given, nothing stored (never 0)
    assert "not given this month: Indo Farm Equipment" in notes and "veh_ce_indo_farm_units" not in got
    # every row of the release is the reviewed table's, the unlisted register's or a reasoned "not mapped": nothing reported as new
    assert "not in the reviewed table" not in notes


def test_a_maker_table_that_does_not_check_is_refused_whole_and_the_rest_kept():
    bad_share = [p.replace("HERO MOTOCORP LTD 11,94,438", "HERO MOTOCORP LTD 12,94,438") for p in NOV]
    got, bad, notes = _read(bad_share)
    assert bad is None and not any(k.startswith("veh_2w_") for k in got) and "maker table refused: 2w" in notes
    assert got["veh_pv_maruti_share"].value == 40.22 and got["veh_2w"].value == 3385408
    # a table whose Total is not the snapshot's category is not read (here the snapshot itself is changed, and still adds up)
    moved = [p.replace("Two-Wheelers 33,85,408", "Two-Wheelers 33,85,409").replace("Total 41,72,236 +21.23%", "Total 41,72,237 +21.23%") for p in NOV]
    got2, bad2, notes2 = _read(moved)
    assert bad2 is None and got2["veh_2w"].value == 3385409 and not any(k.startswith("veh_2w_") for k in got2)
    assert "is not the snapshot's two-wheelers" in notes2
    # a snapshot that does not add up gives nothing at all, the makers included
    pts, why, _ = vehicles.read_release([p.replace("Two-Wheelers 33,85,408", "Two-Wheelers 33,85,409") for p in NOV], LINK, KNOWN)
    assert pts == [] and "do not add up" in why


def test_a_figure_fada_does_not_give_is_never_stored_as_zero():
    dash = [p.replace("ATHER ENERGY LTD 32,818  0.97%", "ATHER ENERGY LTD -  0.97%") for p in NOV]
    got, _, notes = _read(dash)
    assert "veh_2w_ather_units" not in got and "veh_2w_ather_share" not in got and "units not given" in notes
    gone = [p.replace("ATUL AUTO LTD 3,320  2.59% 3,522  2.56% \n", "") for p in NOV]
    gone = [p.replace("Others including EV 39,140 30.49%", "Others including EV 42,460 33.07%") for p in gone]   # Atul folded into Others
    got2, bad2, notes2 = _read(gone)
    assert bad2 is None and "veh_3w_atul_units" not in got2 and "not given this month: Atul Auto" in notes2
    assert all(p.value != 0 for p in got2.values())


def test_the_maker_table_is_explicit_and_every_row_of_both_releases_is_accounted_for():
    symbols = {m.symbol for m in makers.MAKERS}
    assert symbols == {"HEROMOTOCO", "TVSMOTOR", "BAJAJ-AUTO", "EICHERMOT", "ATHERENERG", "M&M", "ATULAUTO", "TMCV", "ASHOKLEY", "MARUTI",
                       "FORCEMOT", "SMLMAH", "ACE", "AJAXENGG", "ESCORTS", "INDOFARM", "TMPV", "HYUNDAI"}
    tata = {m.cls: m.symbol for m in makers.MAKERS if m.fada == "TATA MOTORS LTD"}
    assert tata == {"pv": "TMPV", "cv": "TMCV"}                             # the RTO name predates the demerger
    assert not any(m.fada == "EICHER TRACTORS" for m in makers.MAKERS)      # TAFE's brand, not Eicher Motors
    assert "EICHER TRACTORS" in makers.NOT_MAPPED
    assert len({(m.cls, m.slug) for m in makers.MAKERS}) == len(makers.MAKERS)
    reg = {unlisted_store.norm(n) for n in KNOWN}
    assert not any(unlisted_store.norm(m.fada) in reg for m in makers.MAKERS)   # unlisted makers stay with the unlisted job
    mapped = {(m.cls, unlisted_store.norm(m.fada)) for m in makers.MAKERS}
    skip = reg | {unlisted_store.norm(n) for n in makers.NOT_MAPPED}
    for pages in (NOV, OCT):
        _, tables, refused = unlisted_fada.oem_tables(pages)
        assert len(tables) == 6 and not refused
        left = [n for t in tables for n, *_ in t.rows
                if (t.cls, unlisted_store.norm(n)) not in mapped and unlisted_store.norm(n) not in skip and not n.lower().startswith("others")]
        assert left == []


def test_every_series_links_learn_documents_that_exist_and_the_general_list_is_not_flooded():
    from finlit.learn import tree
    docs = tree.by_id()
    veh = [s for s in series.SERIES if s.family == "vehicles"]
    assert all(s.industries and all(i in docs for i in s.industries) for s in veh)
    company = [s for s in veh if s.company]
    assert len(company) == 2 * len(makers.MAKERS) == 54
    assert set(store.all_keys()).isdisjoint(s.key for s in company) and "veh_tractor_yoy" in store.all_keys()
    assert {s.key for s in series.for_doc(series.TRACTORS)} == {"veh_total", "veh_tractor", "veh_tractor_yoy"}
    assert {s.key for s in series.for_doc(series.TRACTORS, makers=True)} == {
        "veh_tractor_mm_tractor_units", "veh_tractor_mm_tractor_share", "veh_tractor_mm_swaraj_units", "veh_tractor_mm_swaraj_share",
        "veh_tractor_escorts_units", "veh_tractor_escorts_share"}
    assert {s.key for s in series.for_doc(series.CARS, makers=True)} == {f"veh_pv_{x}_{u}" for x in ("maruti", "tata", "mm", "hyundai", "force")
                                                                         for u in ("units", "share")}
    assert len(series.for_company("M&M")) == 10 and series.for_company("HONDA") == ()
    assert all(len(s.key) <= 40 for s in series.SERIES)                    # the series route's key pattern
    assert all(s.unit == "%" for s in company if s.key.endswith("_share")) and "never computed" in series.BY_KEY["veh_pv_mm_share"].what


class _Http:
    def __init__(self):
        self.asked = []

    async def get(self, url, conditional=True, **kw):
        self.asked.append(url)
        if "fada.in/press-release-list" in url:
            return type("A", (), {"text": '<a href="images/press-release/16b1629a8e2526FADA Releases November 2026 Vehicle Retail Data.pdf">x</a>'})()
        raise RuntimeError("no answer")

    async def download(self, url, sink, max_bytes):
        self.asked.append(url)
        sink.write(url.encode())
        return 1

    async def close(self):
        pass


@pg
async def test_the_job_stores_the_makers_and_serves_them_by_company_and_industry(pgstore, monkeypatch):  # noqa: F811
    from finlit.api import create_app

    async def allowed(http, url):
        return None
    asked_pages = []

    def pages(data, n=4):
        asked_pages.append(n)
        return NOV if b"November" in data else ["nothing to read"]

    monkeypatch.setattr(job, "_allowed", allowed)
    monkeypatch.setattr(job, "pdf_pages", pages)
    async with pgstore.pool.acquire() as conn:
        await conn.execute("DELETE FROM alt_point WHERE family = 'vehicles'")
        await conn.execute("DELETE FROM alt_source WHERE family = 'vehicles'")
    out = await job.run(pgstore, families=["vehicles"], http=_Http())
    fam = out["families"]["vehicles"]
    assert fam["state"] == "ok" and fam["month"] == "2026-11" and fam["added"] == 8 + 52      # 7 categories, the tractors' growth, 26 makers x 2
    assert set(asked_pages) == {job.VEH_PAGES} and "not given this month: Indo Farm Equipment" in fam["why"]
    again = await job.run(pgstore, families=["vehicles"], http=_Http())
    assert again["families"]["vehicles"]["added"] == 0 and "no new release" in again["families"]["vehicles"]["why"]

    app = create_app(make_settings(), store=pgstore)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.get("/api/alt-data")
            assert r.status_code == 200 and "public" in r.headers["cache-control"]
            keys = {s["key"] for s in r.json()["series"]}
            assert "veh_tractor_yoy" in keys and not any(series.BY_KEY[k].company for k in keys)
            yoy = next(s for s in r.json()["series"] if s["key"] == "veh_tractor_yoy")
            assert yoy["latest"]["value"] == -39.68 and yoy["latest"]["link"] == LINK and yoy["latest"]["published"] == "2026-12-07"

            m = (await c.get("/api/alt-data/company/M%26M")).json()
            assert m["symbol"] == "M&M" and len(m["series"]) == 10 and m["family"]["state"] == "ok"
            by = {s["key"]: s for s in m["series"]}
            sw = by["veh_tractor_mm_swaraj_share"]
            assert sw["latest"]["value"] == 18.27 and sw["latest"]["month"] == "2026-11" and sw["company"] == "M&M" and sw["given"] is True
            assert sw["unit"] == "%" and sw["industries"] == list(series.CLASS_DOCS["tractor"])

            indo = (await c.get("/api/alt-data/company/INDOFARM")).json()["series"]
            assert all(s["latest"] is None and s["given"] is False and "not given" in s["notGiven"] for s in indo)
            none = (await c.get("/api/alt-data/company/HONDA")).json()
            assert none["series"] == [] and "reviewed table" in none["why"]
            assert (await c.get("/api/alt-data/company/NOT%20A%20SYMBOL")).status_code == 422

            t = (await c.get(f"/api/alt-data/industry/{series.TRACTORS}")).json()
            assert {s["key"] for s in t["series"]} == {"veh_total", "veh_tractor", "veh_tractor_yoy"}
            assert {s["company"] for s in t["makers"]} == {"M&M", "ESCORTS"}
            assert (await c.get("/api/alt-data/industry/A-I-chemicals--chemicals-petrochemicals")).json()["makers"] == []
            one = (await c.get("/api/alt-data/series/veh_2w_hero_share")).json()["series"]
            assert one["latest"]["value"] == 35.28 and one["company"] == "HEROMOTOCO"

    async with pgstore.pool.acquire() as conn:
        await conn.execute("DELETE FROM alt_point WHERE family = 'vehicles'")
        await conn.execute("DELETE FROM alt_source WHERE family = 'vehicles'")
