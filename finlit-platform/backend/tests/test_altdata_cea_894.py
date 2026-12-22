"""Task #894: CEA's power figures in FinLit's official alternate data (finlit/altdata/readers/cea.py, family "cea").

Fixtures (tests/fixtures/altdata/) are CEA's own reports for November 2026, each downloaded once on 20 Dec 2026 with FinLit's agent:
  cea_gen_2026_11.pdf    npp.gov.in .../generation/18_col_act/2026/NOV/18_col_act-4_2026-NOV.pdf (34 KB, sha256 8ed92f4e...)
  cea_cap_2026_11.pdf    npp.gov.in .../installcap/2026/NOV/capacity1-2026-11.pdf (33 KB, sha256 979dd7d3...)
  cea_peak_2026_11.html  cea.nic.in/energy-peak-monthly-pdf?month=2026-11&type=PEAK (21 KB, sha256 d9c50455...)
No test makes a network request: the job's requests go to a stand-in that serves these files."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from finlit.altdata import job, series, store
from finlit.altdata.readers import cea
from finlit.world.adapters.base import NoAnswer
from test_integration import store as pgstore  # noqa: F401

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "altdata"
GEN = "https://npp.gov.in/public-reports/cea/monthly/generation/18_col_act/2026/NOV/18_col_act-4_2026-NOV.pdf"
CAP = "https://npp.gov.in/public-reports/cea/monthly/installcap/2026/NOV/capacity1-2026-11.pdf"
PEAK = "https://cea.nic.in/energy-peak-monthly-pdf?month=2026-11&type=PEAK"


def _gen():
    return cea.pdf_text((FIX / "cea_gen_2026_11.pdf").read_bytes())


def _cap():
    return cea.pdf_text((FIX / "cea_cap_2026_11.pdf").read_bytes())


def _peak():
    return (FIX / "cea_peak_2026_11.html").read_text()


def test_the_monthly_addresses_are_cea_s_own():
    m = date(2026, 11, 1)
    assert cea.gen_link(m) == GEN and cea.cap_link(m) == CAP and cea.peak_link(m) == PEAK
    assert [cea.kind_of(u) for u in (GEN, CAP, PEAK, "https://npp.gov.in/other.pdf")] == ["generation", "capacity", "peak", None]
    assert cea.month_in_link(GEN) == m and cea.month_in_link(CAP) == m and cea.month_in_link(PEAK) == m
    # the month still running is never tried; the newest complete month first
    assert cea.candidates(date(2026, 12, 20)) == [date(2026, 11, 1), date(2026, 10, 1), date(2026, 9, 1)]
    assert cea.candidates(date(2027, 1, 5)) == [date(2026, 12, 1), date(2026, 11, 1), date(2026, 10, 1)]


def test_generation_is_read_by_its_columns_and_kept_only_when_its_sums_agree():
    pts, why = cea.parse_generation(_gen(), GEN)
    assert why is None
    got = {p.series: p.value for p in pts}
    assert got == {"cea_gen_total": 122.74042, "cea_gen_thermal": 109.29826, "cea_gen_nuclear": 5.26936, "cea_gen_hydro": 8.06089,
                   "cea_gen_bhutan": 0.11191, "cea_gen_total_growth": 9.71, "cea_gen_ytd": 1121.0261, "cea_gen_ytd_growth": 9.1}
    assert {p.month for p in pts} == {date(2026, 11, 1)} and {p.link for p in pts} == {GEN} and pts[0].published == date(2026, 12, 18)
    total = next(p for p in pts if p.series == "cea_gen_total")
    assert 'page 3: "ALL INDIA TOTAL 311964.53 1714950.00 132109.00 122740.42 111874.48' in total.checked
    assert "thermal + nuclear + hydro + Bhutan = all India" in total.checked
    assert 'page 2: "TOTAL HYDRO 52314.66' in next(p for p in pts if p.series == "cea_gen_hydro").checked
    assert "BHUTAN IMP 0.00 4410.00 0.00 111.91 342.00" in next(p for p in pts if p.series == "cea_gen_bhutan").checked
    # every figure is checked against the report's own text
    for p in pts:
        if p.series.endswith("_growth"):
            continue
        assert f"{p.value * 1000:.2f}" in p.checked


def test_a_generation_report_that_does_not_add_up_is_refused():
    pages = _gen()
    off = [re.sub(r"(TOTAL THERMAL\s+250869\.86\s+1479037\.00\s+116663\.00\s+)109298\.26", r"\g<1>109398.26", p) for p in pages]
    assert off != pages
    pts, why = cea.parse_generation(off, GEN)
    assert pts == [] and "thermal + nuclear + hydro + Bhutan" in why
    sector = [p.replace("IPP SECTOR                        77213.31         466250.00          36772.00          34785.18",
                        "IPP SECTOR                        77213.31         466250.00          36772.00          34885.18") for p in pages]
    assert sector != pages
    pts, why = cea.parse_generation(sector, GEN)
    assert pts == [] and "thermal sector rows" in why
    early = [p.replace("2026/12/18 15:15:01", "2026/11/28 15:15:01") for p in pages]           # printed while November was running
    pts, why = cea.parse_generation(early, GEN)
    assert pts == [] and "a month still running" in why
    assert cea.parse_generation(["nothing here"], GEN) == ([], "the report's period (PERIOD: MON-YYYY VIS-A-VIS MON-YYYY) was not found")


def test_installed_capacity_by_mode_sector_and_renewable_source():
    pts, why = cea.parse_capacity(_cap(), CAP)
    assert why is None
    got = {p.series: p.value for p in pts}
    assert got == {"cea_cap_total": 569346.92, "cea_cap_thermal": 250869.87, "cea_cap_coal": 225067.51, "cea_cap_lignite": 6370.0,
                   "cea_cap_gas": 19144.01, "cea_cap_hydro": 52314.66, "cea_cap_nuclear": 8780.0, "cea_cap_res": 257382.39,
                   "cea_cap_state": 130638.03, "cea_cap_private": 312150.97, "cea_cap_central": 126557.92, "cea_cap_solar": 180537.42,
                   "cea_cap_wind": 59769.02, "cea_cap_small_hydro": 5189.26, "cea_cap_bio": 11886.69}
    assert {p.month for p in pts} == {date(2026, 11, 1)} and {p.published for p in pts} == {date(2026, 11, 30)}
    assert 'page 1: "Total of ALL INDIA 225067.51 6370.00 19144.01 288.34 250869.87' in pts[0].checked
    assert '"17 PVT SECTOR 73092.51' in next(p for p in pts if p.series == "cea_cap_private").checked
    off = [p.replace("180537.42", "180637.42") for p in _cap()]
    pts, why = cea.parse_capacity(off, CAP)
    assert pts == [] and "renewable break-up adds to its total" in why
    mid = [p.replace("as on 30/11/2026", "as on 15/11/2026") for p in _cap()]
    assert cea.parse_capacity(mid, CAP)[0] == [] and "not a month's last day" in cea.parse_capacity(mid, CAP)[1]
    sect = [p.replace("130638.03", "130738.03") for p in _cap()]          # the all India state sector row
    assert "state + private + central = total" in cea.parse_capacity(sect, CAP)[1]


def test_peak_demand_from_cea_s_power_supply_position():
    pts, why = cea.parse_peak(_peak(), PEAK)
    assert why is None
    got = {p.series: p.value for p in pts}
    assert got == {"cea_peak_demand": 235562.0, "cea_peak_met": 235562.0, "cea_peak_not_met": 0.0, "cea_peak_demand_ytd": 270832.0,
                   "cea_peak_met_ytd": 270820.0}
    assert {p.month for p in pts} == {date(2026, 11, 1)}
    assert 'the table: "All India 2,35,562 2,35,562 0 0.0 2,70,832 2,70,820 12 0.0"' in pts[0].checked and "provisional" in pts[0].checked
    off = _peak().replace("2,70,820", "2,70,720")
    pts, why = cea.parse_peak(off, PEAK)
    assert pts == [] and "peak demand - peak met = demand not met for April to date" in why
    assert cea.not_out("<html><body>Power Supply Position - Peak - December,2026 <table></table></body></html>")
    assert not cea.not_out(_peak())


class _Http:
    """Serves CEA's November reports; any other month answers 404 (the PDFs) or a page with no table (the peak page)."""

    def __init__(self, refuse=None):
        self.asked = []
        self.refuse = refuse or {}

    def _status(self, url):
        for host, status in self.refuse.items():
            if host in url:
                return status
        return None

    async def get(self, url, conditional=True, **kw):
        self.asked.append(url)
        st = self._status(url)
        if st:
            raise NoAnswer(f"answered HTTP {st}", status=st)
        if url == PEAK:
            return type("A", (), {"text": _peak()})()
        return type("A", (), {"text": "<html><body>Power Supply Position - Peak <table></table></body></html>"})()

    async def download(self, url, sink, max_bytes):
        self.asked.append(url)
        st = self._status(url)
        if st:
            raise NoAnswer(f"answered HTTP {st}", status=st)
        files = {GEN: "cea_gen_2026_11.pdf", CAP: "cea_cap_2026_11.pdf"}
        if url not in files:
            raise NoAnswer("answered HTTP 404", status=404)
        data = (FIX / files[url]).read_bytes()
        sink.write(data)
        return len(data)

    async def close(self):
        pass


@pytest.fixture
def polite(monkeypatch):
    async def allowed(http, url):
        return None
    monkeypatch.setattr(job, "_allowed", allowed)
    monkeypatch.setattr(job, "CEA_PAUSE_S", 0)


async def test_the_newest_month_is_found_past_a_404_and_read_once(polite):
    http = _Http()
    r = await job.read_cea(http, [], today=date(2027, 1, 5))          # December is not out yet: 404, then November
    assert r.state == "ok" and r.month == date(2026, 11, 1) and len(r.points) == 28
    dec = date(2026, 12, 1)
    assert http.asked == [cea.gen_link(dec), GEN, cea.cap_link(dec), CAP, cea.peak_link(dec), PEAK]
    assert set(r.seen) == {GEN, CAP, PEAK}
    again = _Http()
    r2 = await job.read_cea(again, r.seen, today=date(2027, 1, 5))
    assert r2.state == "ok" and r2.points == [] and "no new report since Nov 2026" in r2.why
    assert again.asked == [cea.gen_link(dec), cea.cap_link(dec), cea.peak_link(dec)]   # November is never fetched again
    quiet = _Http()
    r3 = await job.read_cea(quiet, r.seen, today=date(2026, 12, 20))  # November is the newest complete month and is already read
    assert quiet.asked == [] and r3.state == "ok"


async def test_nothing_out_is_waiting_with_the_links_json_hint(polite):
    r = await job.read_cea(_Http(), [], today=date(2027, 6, 2))       # May, Apr and Mar 2027: none served
    assert r.state == "waiting" and r.points == [] and "links.json" in r.why and r.detail["waiting"] == ["generation", "capacity", "peak"]


async def test_a_refusal_is_recorded_and_the_host_is_not_asked_again(polite, monkeypatch):
    http = _Http(refuse={"npp.gov.in": 403, "cea.nic.in": 429})
    r = await job.read_cea(http, [], today=date(2026, 12, 20))
    assert r.state == "refused" and r.points == [] and r.seen == []
    assert http.asked == [GEN, PEAK]                                   # one request a host, then nothing more from it this run
    assert "npp.gov.in answered HTTP 403" in r.why and "not asked, npp.gov.in refused" in r.why and "cea.nic.in answered HTTP 429" in r.why

    async def robots(http, url):
        return "robots.txt on npp.gov.in asks automated readers to stay off this page, so FinLit does not read it" if "npp" in url else None
    monkeypatch.setattr(job, "_allowed", robots)
    http = _Http()
    r = await job.read_cea(http, [], today=date(2026, 12, 20))
    assert http.asked == [PEAK] and r.state == "ok" and {p.series for p in r.points} == {s.key for s in series.SERIES if s.key.startswith("cea_peak")}
    assert "robots.txt on npp.gov.in" in r.why


async def test_a_malformed_report_is_refused_with_its_reason(polite, monkeypatch):
    real = cea.pdf_text
    monkeypatch.setattr(cea, "pdf_text", lambda data, pages=6: [p.replace("180537.42", "180637.42") for p in real(data, pages)])
    r = await job.read_cea(_Http(), [], today=date(2026, 12, 20))
    assert r.state == "ok" and CAP in r.seen                           # generation and peak read; capacity refused and not fetched again
    assert not any(p.series.startswith("cea_cap") for p in r.points) and "capacity" in r.why and "does not add up" in r.why


def test_each_power_series_describes_power_documents_that_exist():
    from finlit.learn import tree
    docs = tree.by_id()
    cea_series = [s for s in series.SERIES if s.family == "cea"]
    assert len(cea_series) == 28 and all(s.industries and all(i in docs for i in s.industries) for s in cea_series)
    gen = {s.key for s in series.for_doc(series.POWER_GEN)}
    assert {"cea_gen_total", "cea_gen_thermal", "cea_cap_solar", "cea_cap_central", "cea_peak_demand"} <= gen
    trans = {s.key for s in series.for_doc("A-B-power--power--power-transmission")}   # the all India totals reach every power sub-industry
    assert {"cea_gen_total", "cea_cap_total", "cea_peak_demand"} <= trans and "cea_cap_coal" not in trans
    assert {s.key for s in series.for_doc(series.UTILITIES)} == {s.key for s in cea_series}
    assert series.for_doc("A-S-power") and urlsplit(series.FAMILIES["cea"]["home"])[:2] == ("https", "cea.nic.in")
    assert "cea" in job.FAMILY_ORDER


@pg
async def test_the_job_stores_cea_s_month_and_serves_it_by_industry(pgstore, polite, monkeypatch):  # noqa: F811
    monkeypatch.setattr(cea, "candidates", lambda today, back=cea.LOOKBACK: [date(2026, 12, 1), date(2026, 11, 1), date(2026, 10, 1)])
    async with pgstore.pool.acquire() as conn:
        await conn.execute("DELETE FROM alt_point WHERE family = 'cea'")
        await conn.execute("DELETE FROM alt_source WHERE family = 'cea'")
    out = await job.run(pgstore, families=["cea"], http=_Http())
    fam = out["families"]["cea"]
    assert fam["state"] == "ok" and fam["added"] == 28 and fam["month"] == "2026-11"
    again = await job.run(pgstore, families=["cea"], http=_Http())
    assert again["families"]["cea"]["added"] == 0 and "no new report" in again["families"]["cea"]["why"]
    async with pgstore.pool.acquire() as conn:
        gen = {s["key"]: s for s in await store.for_industry(conn, series.POWER_GEN)}
        fams = await store.families(conn)
        unit = await conn.fetchval("SELECT unit FROM alt_point WHERE series = 'cea_gen_total' AND superseded_at IS NULL")
        await conn.execute("DELETE FROM alt_point WHERE family = 'cea'")
        await conn.execute("DELETE FROM alt_source WHERE family = 'cea'")
    assert gen["cea_gen_total"]["latest"]["value"] == 122.74042 and gen["cea_gen_total"]["latest"]["month"] == "2026-11" and unit == "BU"
    assert gen["cea_cap_solar"]["latest"]["value"] == 180537.42 and gen["cea_peak_demand"]["latest"]["value"] == 235562.0
    assert "page 3" in gen["cea_gen_total"]["latest"]["checked"]
    assert fams["cea"]["state"] == "ok" and fams["cea"]["lastMonth"] == "2026-11"
