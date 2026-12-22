"""Task #826 (FinLit AI plan A9): official alternate data by month, linked to industries.

Fixtures (tests/fixtures/altdata/) are the text of real releases: the GST Network's release for August 2026, FADA's retail releases for
November 2026 (the snapshot table) and May 2026 (the bullet form), and FADA's press-release list (its links only)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from finlit.altdata import job, series, store
from finlit.altdata.readers import gst, vehicles
from finlit.jobs.registry import build_jobs
from test_integration import store as pgstore  # noqa: F401

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "altdata"


def _pages(name):
    d = json.loads((FIX / f"{name}.json").read_text())
    return d["pages"], d["source"]


def test_gst_release_is_kept_only_when_its_own_sums_agree():
    pages, src = _pages("gst_aug2026")
    pts, why = gst.parse(pages, src)
    assert why is None
    got = {p.series: p.value for p in pts}
    assert got == {"gst_gross": 199853.0, "gst_gross_domestic": 137249.0, "gst_gross_imports": 62604.0, "gst_refunds": 31795.0, "gst_net": 168057.0}
    assert {p.month for p in pts} == {date(2026, 8, 1)} and pts[0].published == date(2026, 8, 31) and pts[0].link == src
    bad = [p.replace("Total Net GST Revenue 1,55,181  1,68,057", "Total Net GST Revenue 1,55,181  1,69,057") for p in pages]
    pts, why = gst.parse(bad, src)
    assert pts == [] and "gross - refunds = net" in why
    wrong_month = [p.replace("as on  31/8/2026", "as on  30/9/2026") for p in pages]
    assert gst.parse(wrong_month, src)[0] == []


def test_vehicle_registrations_add_up_in_both_layouts():
    pages, src = _pages("fada_nov2026")
    pts, why = vehicles.parse(pages, src)
    assert why is None
    got = {p.series: p.value for p in pts}
    assert got == {"veh_2w": 3385408, "veh_pv": 473673, "veh_cv": 99769, "veh_3w": 128376, "veh_tractor": 78226, "veh_ce": 6784, "veh_total": 4172236}
    assert {p.month for p in pts} == {date(2026, 11, 1)}
    may, _ = vehicles.parse(_pages("fada_may2026")[0], "L")          # the bullet form: "2W: 18,44,947 | ..."
    assert {p.series: p.value for p in may}["veh_total"] == 2531067 and {p.month for p in may} == {date(2026, 5, 1)}
    off = [p.replace("Two-Wheelers 33,85,408", "Two-Wheelers 33,85,409") for p in pages]
    pts, why = vehicles.parse(off, src)
    assert pts == [] and "do not add up" in why


def test_the_gst_portal_s_news_list_gives_each_release_by_itself():
    rel = gst.releases_in_news((FIX / "gst_news.json").read_text())
    assert rel == [(date(2026, 11, 1), "https://tutorial.gst.gov.in/downloads/news/final_monthly_gst_data_for_nov_2026_for_publishing.pdf"),
                   (date(2026, 10, 1), "https://tutorial.gst.gov.in/downloads/news/gst_revenue_report_final_for_publishing_oct_2026.pdf")]
    assert gst.releases_in_news("not json") == []
    nov, why = gst.parse(*_pages("gst_nov2026"))
    assert why is None and {p.series: p.value for p in nov}["gst_gross"] == 216548.0 and nov[0].month == date(2026, 11, 1)
    assert job.expected_month(date(2026, 12, 18)) == date(2026, 11, 1) and job.expected_month(date(2026, 12, 2)) == date(2026, 10, 1)
    assert job.expected_month(date(2027, 1, 5)) == date(2026, 12, 1)


async def test_links_json_is_flagged_stale_when_route_1_fails(monkeypatch):
    async def allowed(http, url):
        return None

    class Down(_Http):
        async def get(self, url, conditional=True, **kw):
            raise RuntimeError("no answer within 30 s")

    monkeypatch.setattr(job, "_allowed", allowed)
    seen = job.editor_links("gst")
    r = await job.read_gst(Down(), seen, today=date(2026, 12, 18))
    assert r.detail.get("stale") and "links.json is stale" in r.why and "Nov 2026" in r.why and r.state == "waiting"


def test_only_monthly_releases_are_taken_from_the_lists():
    links = vehicles.links_in((FIX / "fada_list.html").read_text())
    assert links and all(u.startswith("https://www.fada.in/images/press-release/") for u in links)
    assert any("November%202026" in u for u in links) and any("Press_Release_Oct_26" in u for u in links)
    assert not any("Festive" in u or "Navratri" in u or "Training" in u for u in links)
    html = ('<a href="https://tutorial.gst.gov.in/downloads/news/aug_2026_gst_revenue_report_final_for_publishing_monthly.pdf">x</a>'
            '<a href="https://tutorial.gst.gov.in/downloads/news/advisory_on_einvoice.pdf">y</a>')
    assert gst.links_in(html) == ["https://tutorial.gst.gov.in/downloads/news/aug_2026_gst_revenue_report_final_for_publishing_monthly.pdf"]


def test_each_series_is_linked_to_the_industries_it_describes():
    cars = {s.key for s in series.for_doc(series.CARS)}
    assert "veh_pv" in cars and "veh_total" in cars and "veh_2w" not in cars
    assert {s.key for s in series.for_doc(series.TWO_THREE)} >= {"veh_2w", "veh_3w", "veh_total"}
    assert {s.key for s in series.for_doc(series.AMC)} == {"mf_net_flow", "mf_equity_net_flow", "mf_aum"}
    assert {"upi_volume", "upi_value"} <= {s.key for s in series.for_doc(series.BANKS)}
    assert series.for_doc("A-I-chemicals--chemicals-petrochemicals") == ()
    assert all(s.family in series.FAMILIES for s in series.SERIES)


def test_the_job_is_registered_light():
    j = {x.name: x for x in build_jobs({})}["alt-data"]
    assert j.weight_mb <= 200 and j.max_runtime_min <= 10 and j.args == ("alt-data",)
    assert "alt-data" in (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()


class _Http:
    """GST's news page gives nothing; FADA's list is the fixture; each file is a fixture's text served through pdf_pages."""

    def __init__(self):
        self.asked = []

    async def get(self, url, conditional=True, **kw):
        self.asked.append(url)
        if "fada.in/press-release-list" in url:
            return type("A", (), {"text": (FIX / "fada_list.html").read_text()})()
        if "vahan" in url:
            raise RuntimeError("no answer")
        if "fomessage/newsupdates" in url:
            return type("A", (), {"text": (FIX / "gst_news.json").read_text()})()
        return type("A", (), {"text": "<html>nothing here</html>"})()

    async def download(self, url, sink, max_bytes):
        self.asked.append(url)
        sink.write(url.encode())
        return 1

    async def close(self):
        pass


@pg
async def test_the_job_stores_each_month_once_and_records_every_family(pgstore, monkeypatch):  # noqa: F811
    from finlit.altdata import api

    async def allowed(http, url):
        return "robots.txt asks every automated reader but the named ones to stay off" if "npci" in url else None

    def pages(data, n=4):
        u = data.decode()
        for key, name in (("nov_2026", "gst_nov2026"), ("oct_2026", "gst_oct2026"), ("aug_2026", "gst_aug2026"), ("November", "fada_nov2026")):
            if key in u:
                return _pages(name)[0]
        return ["nothing to read"]

    monkeypatch.setattr(job, "_allowed", allowed)
    monkeypatch.setattr(job, "pdf_pages", pages)
    monkeypatch.setattr(job, "CEA_PAUSE_S", 0)            # task #894: the run now includes the CEA family; its pause between requests is not needed here
    async with pgstore.pool.acquire() as conn:
        await conn.execute("TRUNCATE alt_point, alt_source")
    out = await job.run(pgstore, http=_Http())
    fam = out["families"]
    assert fam["gst"]["state"] == "ok" and fam["gst"]["added"] == 15 and fam["gst"]["month"] == "2026-11"   # Nov, Oct (route 1), Aug (links.json)
    assert not (fam["gst"]["why"] or "").count("stale")
    assert fam["vehicles"]["state"] == "ok" and fam["vehicles"]["added"] == 7 and fam["vehicles"]["month"] == "2026-11"
    assert "VAHAN" in fam["vehicles"]["why"]
    assert fam["upi"]["state"] == "refused" and all(w in fam["upi"]["why"] for w in ("NPCI", "PIB", "Financial Services", "RBI"))
    assert fam["amfi"]["state"] in ("ok", "waiting")
    again = await job.run(pgstore, families=["gst", "vehicles"], http=_Http())
    assert again["families"]["gst"]["added"] == 0 and "no new release" in again["families"]["gst"]["why"]

    async with pgstore.pool.acquire() as conn:            # a revised value supersedes, never overwrites
        await store.put_points(conn, [store.Point("veh_total", date(2026, 11, 1), 4172300, "https://example.org/revised")])
        rows = await conn.fetch("SELECT value, superseded_at IS NULL AS current FROM alt_point WHERE series = 'veh_total' ORDER BY id")
        assert [(float(r["value"]), r["current"]) for r in rows] == [(4172236.0, False), (4172300.0, True)]
        autos = await store.for_industry(conn, series.AUTOS)
        fams = await store.families(conn)
    assert {s["key"] for s in autos} >= {"veh_total", "veh_2w", "veh_pv"}
    assert next(s for s in autos if s["key"] == "veh_total")["latest"]["value"] == 4172300.0
    assert fams["upi"]["state"] == "refused" and fams["gst"]["lastMonth"] == "2026-11"
    assert api.NOTE.endswith("not investment advice.")
    async with pgstore.pool.acquire() as conn:
        await conn.execute("TRUNCATE alt_point, alt_source")
