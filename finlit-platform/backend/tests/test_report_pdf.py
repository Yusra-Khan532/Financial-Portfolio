"""Part 13R: the company report PDFs (finlit/report_pdf.py, report_sources.py, report_job.py) and the Console's "Download PDFs".

The renderer draws the website's sections in the website's order with its headings and number formats, the footer on every page, the platform's
X-FDP-Source beside each section; the comparison's page 1 has the counts and the reasons; the platform's key is never in a PDF, the CSV, the zip,
a log line or a URL; the endpoints are for administrators only. FinEdge is the recorded Reliance fixtures, the platform a MockTransport serving the
same fixtures (with changes): no network."""
import asyncio
import dataclasses
import io
import json
import logging
import os
import re
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest
from pypdf import PdfReader

from finlit import data_source as dsrc
from finlit import dataplatform as dp
from finlit import report_job, report_pdf as rp, report_sources as rs
from finlit.finedge import FinEdgeClient, fixture_transport
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mailer_387 import _admin

PKEY, FKEY = "PLATFORM-SECRET-KEY-13R-9876", "FINEDGE-SECRET-KEY-13R-5432"
BASE = "https://data.finlitventures.com/compat/finedge/v1"
NOW = datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc)
NAV_TS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "sectionNav.ts"


def _settings(**kw):
    return make_settings(**{"finedge_mode": "fixtures", "finedge_api_key": FKEY, "data_platform_api_key": PKEY, "data_platform_base_url": BASE, **kw})


@pytest.fixture(autouse=True)
def _own_keys(monkeypatch):
    """The keys redact_secrets hides are this test's long ones only (the shared test settings' FinEdge key is "test", which would hide the word
    in "Latest" too; a real key is a long random string)."""
    monkeypatch.setattr(dp, "_KNOWN_KEYS", set())


class Platform:
    """The platform: FinEdge's recorded answers under the compat path, with X-FDP-Source; the balance sheet is the FinEdge copy, quarterly P&L lacks
    its newest quarter and older EPS is unadjusted (half of FinEdge's figure after a 1:1 bonus). Records every request it receives."""

    def __init__(self):
        self.seen = []
        self.fx = fixture_transport()

    async def handle(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        url = str(request.url).replace("/compat/finedge/v1", "/api/v1")
        r = await self.fx.handle_async_request(httpx.Request("GET", url))
        await r.aread()
        if r.status_code != 200:
            return httpx.Response(r.status_code, json={"detail": "not found"})
        body = json.loads(r.content)
        src = "finedge-copy" if "statement_code=bs" in url else "platform"
        if "/financials/" in url and isinstance(body, dict) and isinstance(body.get("financials"), list):
            rows = body["financials"]
            for x in rows:
                if x.get("eps") and str(x.get("period_end")) < "20240331":
                    x["eps"] = round(x["eps"] / 2, 2)
            if "period=quarterly" in url:
                rows = sorted(rows, key=lambda x: str(x.get("period_end")))[:-1]
            body["financials"] = rows
        return httpx.Response(200, json=body, headers={"X-FDP-Source": src})

    @property
    def transport(self):
        return httpx.MockTransport(self.handle)


def _text(pdf: bytes) -> list:
    return [p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages]


async def _reports(settings, platform):
    fe = await rs.finedge_report(settings, "RELIANCE", "consolidated", NOW, client=FinEdgeClient(settings, transport=fixture_transport(), routed=False))
    pf = await rs.platform_report(settings, "RELIANCE", "consolidated", NOW, inner=platform.transport)
    return fe, pf


def test_the_sections_follow_the_website_order_numbers_and_headings():
    ts = NAV_TS.read_text()
    nav = re.findall(r'^\s*\["(\w+)", "[^"]*", "[^"]*", "[^"]*"\]', ts.split("export const NAV")[1].split("];")[0], re.M)
    heading = dict(re.findall(r'^\s*(\w+): "([^"]+)"', ts.split("export const HEADING")[1].split("};")[0], re.M))
    listed = [i for i in nav if i != "prism"]                                                 # Scores (prism) is FinLit's own score: not drawn (NOT_DRAWN)
    assert [s[0] for s in rp.REPORT_SECTIONS] == listed                                     # every section, in the website's order
    for sid, no, head, _drawn in rp.REPORT_SECTIONS:
        assert no == f"{nav.index(sid) + 1:02d}" and head == heading[sid], sid            # the website's number (task #502 R2: Scores is numbered)
    assert {s for s, *_x, d in rp.REPORT_SECTIONS if not d} <= set(rp.NOT_DRAWN)            # each section left out says why


def test_the_number_formats_are_the_websites():
    from finlit.report_format import cr, date_long, fmt_unit, signed
    assert cr(1602252.58) == "16.02 L" and fmt_unit(41.36, "x") == "41.36×" and signed(-1.21) == "▼ −1.21%" and date_long("2026-06-30") == "30 June 2026"


async def test_the_finedge_and_platform_reports_and_the_comparison(caplog):
    caplog.set_level(logging.DEBUG)
    s, platform = _settings(), Platform()
    fe, pf = await _reports(s, platform)
    assert fe["statementUsed"] == "consolidated" and fe["sectionSources"] is None
    assert pf["sectionSources"]["financials"]["source"] == "mixed" and pf["sectionSources"]["ownership"]["source"] == "platform"
    assert pf["parts"]["bs_annual"] == {"status": 200, "source": "finedge-copy"}
    fe_pdf, pf_pdf = rp.render_report_pdf(fe, generated_at=NOW), rp.render_report_pdf(pf, generated_at=NOW)
    pages = _text(fe_pdf)
    whole = "\n".join(pages)
    order = [whole.find(f"{no} {h}") for _i, no, h, d in rp.REPORT_SECTIONS if d and _i != "peers"]
    assert all(i >= 0 for i in order) and order == sorted(order), order                     # each drawn heading, in the website's order
    assert "Reliance Industries Ltd" in pages[0] and "₹1,184.00" in pages[0] and "▼ −1.21%" in pages[0] and "₹16.02 L Cr" in pages[0]
    assert "Total equity" in whole and "Operating profit (EBITDA)" in whole and "EPS (₹)" in whole and "Not in this report" in whole
    for p in pages:                                                                          # the footer on every page
        assert "Source: FinEdge" in p and "Generated 1 Dec 2026, 15:00 IST" in p and "For internal comparison only" in p and "Data: price 29 Sept 2026" in p
    pf_text = "\n".join(_text(pf_pdf))
    assert "Source: FinLit Data Platform" in pf_text and "[X-FDP-Source: platform]" in pf_text and "[X-FDP-Source: mixed]" in pf_text
    assert re.search(r"bs_annual\s+200\s+finedge-copy", pf_text)                                         # every request with its status and source
    cmp = await dsrc.compare_company(s, "RELIANCE", "consolidated", today=date(2026, 12, 1), fe_bundle=fe["bundle"], pf_bundle=pf["bundle"], pf_answers=pf["parts"])
    assert sum(cmp["categories"].values()) == cmp["fields"] and cmp["categories"]["lagging"] > 0
    assert any(r["reasonCode"] == "eps_adjusted_probable" or r["reasonCode"] == "eps_adjusted" for r in cmp["rows"] if r["category"] == "differs")
    assert {x["part"] for x in cmp["lagging"]} == {"pl_quarterly"}
    cmp_pdf = rp.render_comparison_pdf(cmp, generated_at=NOW, fe=fe, pf=pf)
    cpages = _text(cmp_pdf)
    assert re.search(r"[\d,]+ of [\d,]+ figures the same", cpages[0]) and "Top differences" in cpages[0] and "Newest period in each source" in "".join(cpages[:2])
    assert "Per-share figure" in "".join(cpages[:2]) and all("For internal comparison only" in p for p in cpages)
    for blob in (fe_pdf, pf_pdf, cmp_pdf, dsrc.compare_csv(cmp).encode()):                   # the key: never in a PDF or the CSV
        assert PKEY.encode() not in blob
    for text in (whole, pf_text, "".join(cpages)):
        assert PKEY not in text
    assert platform.seen and all(PKEY not in str(r.url) for r in platform.seen)              # never in a URL ...
    assert all(r.headers.get("authorization") == f"Bearer {PKEY}" for r in platform.seen)    # ... only in the header
    assert PKEY not in caplog.text                                                           # ... nor in a log line


async def test_the_platform_report_never_falls_back_to_finedge_or_the_stored_copy():
    s = _settings()
    seen = []
    pf = await rs.platform_report(s, "RELIANCE", "consolidated", NOW,
                                  inner=httpx.MockTransport(lambda r: seen.append(r) or httpx.Response(422, json={"detail": "cannot answer exactly"})))
    assert seen and all(r.url.host == "data.finlitventures.com" for r in seen)
    assert set(pf["errors"]) >= {"pl_annual", "profile"} and all(v == "422" for v in pf["errors"].values())
    assert pf["sectionSources"]["financials"]["source"] == "no answer"
    text = "\n".join(_text(rp.render_report_pdf(pf, generated_at=NOW)))
    assert "[X-FDP-Source: no answer]" in text and "Parts without an answer" in text


async def test_make_reports_writes_the_three_pdfs_and_the_csv_and_zips_them(tmp_path, monkeypatch):
    monkeypatch.setattr(report_job, "REPORT_DIR", str(tmp_path))
    s, platform = _settings(), Platform()
    res = await report_job.make_reports(s, "RELIANCE", "consolidated", str(tmp_path), fe_client=FinEdgeClient(s, transport=fixture_transport(), routed=False),
                                        platform_inner=platform.transport, today=date(2026, 12, 1))
    assert res["files"] == ["RELIANCE-consolidated-1-finedge.pdf", "RELIANCE-consolidated-2-finlit-data-platform.pdf", "RELIANCE-consolidated-3-comparison.pdf",
                            "RELIANCE-consolidated-comparison.csv"]
    assert res["bases"][0]["sectionSources"]["ownership"] == "platform" and res["bases"][0]["categories"]["same"] > 0
    data = report_job.zip_latest("RELIANCE", {"run": res["run"], "files": res["files"], "notes": []})
    z = zipfile.ZipFile(io.BytesIO(data))
    assert sorted(os.path.basename(n) for n in z.namelist()) == sorted(res["files"] + ["README.txt"])
    assert all(PKEY.encode() not in z.read(n) for n in z.namelist())
    no_key = make_settings(finedge_mode="fixtures", finedge_api_key=FKEY, data_platform_api_key="")
    res2 = await report_job.make_reports(no_key, "RELIANCE", "consolidated", str(tmp_path), fe_client=FinEdgeClient(no_key, transport=fixture_transport(), routed=False))
    assert res2["files"] == ["RELIANCE-consolidated-1-finedge.pdf"] and "DATA_PLATFORM_API_KEY" in res2["notes"][0]
    with pytest.raises(ValueError):
        report_job.safe_symbol("../etc")
    assert report_job.zip_latest("RELIANCE", {"run": "../../x", "files": ["a.pdf"]}) is None


def test_the_job_is_registered_quiet_unless_queued_and_resumable():
    from types import SimpleNamespace
    from finlit import worker
    from finlit.jobs import probes
    from finlit.jobs.registry import by_name, limit_policy
    j = by_name({})["report-pdfs"]
    assert j.probe == "report-pdfs" and j.resumable and limit_policy(j) == "resume" and j.cls == "light" and not j.catchup
    assert "report-pdfs" in probes.build(SimpleNamespace())
    args = worker.build_parser().parse_args(["report-pdfs", "--symbols", "RELIANCE"])
    assert args.symbols == "RELIANCE" and args.statement == "both"


# ------------------------------------------------------------------------------------------------ the Console
@pytest.mark.integration
async def test_download_pdfs_is_for_administrators_only_and_gives_the_zip(app, monkeypatch, tmp_path, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    store = app.state.store  # noqa: F811
    monkeypatch.setattr(report_job, "REPORT_DIR", str(tmp_path))
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'report-pdfs:%'")
    member = await signed_in(app, "member13r@example.com")
    assert (await member.post("/api/admin/data-source/reports", json={"symbol": "RELIANCE"})).status_code == 403
    assert (await member.get("/api/admin/data-source/reports/RELIANCE")).status_code == 403
    assert (await member.get("/api/admin/data-source/reports/RELIANCE/zip")).status_code == 403
    admin = await _admin(app)
    assert (await admin.get("/api/admin/data-source/reports/RELIANCE/zip")).status_code == 404
    assert (await admin.post("/api/admin/data-source/reports", json={"symbol": "<x>"})).status_code == 422
    assert (await admin.post("/api/admin/data-source/reports", json={"symbol": "RELIANCE"}, headers={"X-CSRF-Token": ""})).status_code == 403
    q = (await admin.post("/api/admin/data-source/reports", json={"symbol": "reliance", "statement": "consolidated"})).json()
    assert q["state"] == "queued" and q["symbol"] == "RELIANCE"
    assert (await admin.post("/api/admin/data-source/reports", json={"symbol": "RELIANCE"})).json()["state"] == "queued"   # queued once
    assert await report_job.has_work(store)
    platform = Platform()
    settings = dataclasses.replace(app.state.settings, data_platform_api_key=PKEY, data_platform_base_url=BASE)
    res = await report_job.run(store, settings, max_minutes=5, platform_inner=platform.transport, today=date(2026, 12, 1))
    assert [d["symbol"] for d in res["done"]] == ["RELIANCE"] and not await report_job.has_work(store)
    st = (await admin.get("/api/admin/data-source/reports/RELIANCE")).json()
    assert st["state"] == "done" and len(st["files"]) == 4 and "position" not in st and "dir" not in st
    z = await admin.get("/api/admin/data-source/reports/RELIANCE/zip")
    assert z.status_code == 200 and z.headers["content-type"] == "application/zip" and "attachment" in z.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
    assert any(n.endswith("-3-comparison.pdf") for n in names) and PKEY.encode() not in z.content
    assert PKEY not in caplog.text and all(PKEY not in str(r.url) for r in platform.seen)
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT body::text AS b FROM flows_meta WHERE key LIKE 'report-pdfs:%'")
    assert rows and all(PKEY not in r["b"] for r in rows)
    # a command-line run into another folder (--out) prints its files and leaves the Console's status and zip as they were
    other = tmp_path / "elsewhere"
    res = await report_job.run(store, settings, max_minutes=5, symbols=["RELIANCE"], statement="consolidated", out_dir=str(other),
                               platform_inner=Platform().transport, today=date(2026, 12, 1))
    assert res["done"][0]["dir"].startswith(str(other)) and len(res["done"][0]["names"]) == 4
    assert (await admin.get("/api/admin/data-source/reports/RELIANCE")).json()["run"] == st["run"]
    # FinEdge's daily limit (the capture's record for today): the job stays quiet, a queued company waits
    from finlit import finedge_capture as fc
    await admin.post("/api/admin/data-source/reports", json={"symbol": "TCS"})
    assert await report_job.has_work(store)
    async with store.pool.acquire() as conn:
        await report_job._put(conn, fc.META_LIMIT, {"day": report_job._ist_day(), "at": "now"})
    assert not await report_job.has_work(store) and await report_job._take(store.pool) is None
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", fc.META_LIMIT)
    # a company stopped twice before its PDFs were written is marked failed, not retried forever
    async with store.pool.acquire() as conn:
        q = await report_job._meta(conn, report_job.META_QUEUE)
        q["items"][0].update(attempts=report_job.MAX_ATTEMPTS, takenAt=None)
        await report_job._put(conn, report_job.META_QUEUE, q)
    assert await report_job._take(store.pool) is None
    assert (await admin.get("/api/admin/data-source/reports/TCS")).json()["state"] == "failed"
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key LIKE 'report-pdfs:%'")


def test_a_stopped_run_is_taken_again_and_a_limit_day_waits():
    """The queue keeps a company until its PDFs are written: a run stopped half-way (a restart) is picked up again after STALE_TAKEN_S; a
    company held for FinEdge's daily limit waits for the next IST day."""
    now = 1_000_000.0
    assert report_job._free({"symbol": "X"}, now) and not report_job._free({"symbol": "X", "takenAt": now - 60}, now)
    assert report_job._free({"symbol": "X", "takenAt": now - report_job.STALE_TAKEN_S - 1}, now)
    assert not report_job._free({"symbol": "X", "waitDay": "2026-12-01"}, now, "2026-12-01")
    assert report_job._free({"symbol": "X", "waitDay": "2026-12-01"}, now, "2026-12-02")


async def test_a_symbol_with_an_ampersand_end_to_end(tmp_path, monkeypatch):
    """M&M: the folder and file names use "and", the zip's names too; the URL path takes the symbol as it is."""
    monkeypatch.setattr(report_job, "REPORT_DIR", str(tmp_path))
    s = _settings(data_platform_api_key="")
    res = await report_job.make_reports(s, "m&m", "consolidated", str(tmp_path), fe_client=FinEdgeClient(s, transport=fixture_transport(), routed=False))
    assert res["dir"] == str(tmp_path / "MandM" / res["run"]) and res["files"] == ["MandM-consolidated-1-finedge.pdf"]
    assert not [d for d in os.listdir(tmp_path / "MandM") if d.endswith(".part")]           # written, then renamed: no half folder
    names = zipfile.ZipFile(io.BytesIO(report_job.zip_latest("M&M", {"run": res["run"], "files": res["files"]}))).namelist()
    assert names == [f"MandM-{res['run']}/MandM-consolidated-1-finedge.pdf", f"MandM-{res['run']}/README.txt"]


async def test_finedges_daily_limit_stops_the_run_and_keeps_the_company_queued(tmp_path, monkeypatch):
    from finlit.report_sources import DailyLimit, ReportFinEdgeClient
    s = _settings()
    said = {"n": 0}

    def limit(request):
        said["n"] += 1
        return httpx.Response(429, json={"message": "Daily API limit exceeded for your plan. Try again tomorrow."})
    client = ReportFinEdgeClient(s, transport=httpx.MockTransport(limit))
    with pytest.raises(DailyLimit):
        await report_job.make_reports(s, "RELIANCE", "both", str(tmp_path), fe_client=client)
    assert client.limit_hit and said["n"] <= 21                         # one bundle's first wave (21 parts at once), then not one more request
    assert not [d for d in os.listdir(tmp_path / "RELIANCE")]           # nothing half-written is kept


def test_a_report_file_is_only_ever_read_from_inside_the_reports_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(report_job, "REPORT_DIR", str(tmp_path / "reports"))
    (tmp_path / "reports" / "TCS" / "20261201-101500").mkdir(parents=True)
    (tmp_path / "reports" / "TCS" / "20261201-101500" / "a.pdf").write_bytes(b"%PDF")
    (tmp_path / "secret.pdf").write_bytes(b"x")
    assert report_job._inside("..", "secret.pdf") is None and report_job._inside("TCS", "20261201-101500", "a.pdf")
    assert report_job._run_file("TCS", "20261201-101500", "a.pdf") and report_job._run_file("TCS", "20261201-101500", "../../../secret.pdf") is None
    assert report_job._run_file("TCS", "../..", "secret.pdf") is None
    assert report_job.zip_latest("TCS", {"run": "20261201-101500", "files": ["../../../secret.pdf", "a.pdf"]}) is not None
    names = zipfile.ZipFile(io.BytesIO(report_job.zip_latest("TCS", {"run": "20261201-101500", "files": ["../../../secret.pdf", "a.pdf"]}))).namelist()
    assert names == ["TCS-20261201-101500/a.pdf", "TCS-20261201-101500/README.txt"]
