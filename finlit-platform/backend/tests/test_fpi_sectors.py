"""Task #562: NSDL's fortnightly sector-wise FPI report (finlit/flows_sectors.py; docs/FLOWS.md "FPI flows by sector").

The report pages are built here in NSDL's layouts (a grid of merged header cells: period, currency, asset class, sub-class; 22 sectors plus
Sovereign and Others; a Total row), with made-up figures that add up, because the sandbox that wrote this cannot reach NSDL. What must hold:
the columns are found by their headings, never by position; the fortnight's own net column is taken when a page shows two; a page whose sectors
do not add up to NSDL's total, or whose rupee rate is impossible, is refused with the reason; the job reads newest first, a few pages a run,
never a report it already has, records a fortnight NSDL has not posted with the reason, and the route serves every fortnight with its status."""
import os
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

from finlit import flows_sectors as F

D = date
SECTORS = ["Automobile and Auto Components", "Capital Goods", "Chemicals", "Construction", "Construction Materials", "Consumer Durables",
           "Consumer Services", "Diversified", "Fast Moving Consumer Goods", "Financial Services", "Forest Materials", "Healthcare",
           "Information Technology", "Media, Entertainment & Publication", "Metals & Mining", "Oil, Gas & Consumable Fuels", "Power", "Realty",
           "Services", "Telecommunication", "Textiles", "Utilities", "Sovereign", "Others"]
RATE = 94.2
LEAVES_A = ["Equity", "General Limit", "VRR", "FAR", "Hybrid", "Equity", "Debt", "Hybrid", "Solution Oriented", "Others", "AIF", "Total"]


def nets(seed=0):
    """Made-up equity net investment (Rs crore) per sector; Healthcare bought, Capital Goods sold."""
    out = {s: float(((i * 37 + seed) % 23 - 11) * 113) for i, s in enumerate(SECTORS)}
    out["Healthcare"], out["Capital Goods"], out["Sovereign"] = 4210.0, -3781.0, 0.0
    return out


def cell(v, paren=False):
    if v is None:
        return "-"
    if paren and v < 0:
        return f"({abs(v):,.0f})"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.0f}"


def page_now(end: D, net=None, total_delta=0.0, usd_rate=RATE, close=True, split=False):
    """Today's layout: AUC at the fortnight's end and the fortnight's net investment, each in INR Cr. and US$ Mn., 12 columns each."""
    net = net or nets()
    td = "</td>" if close else ""
    start = 1 if end.day <= 15 else 16
    h = ["<html><body><p>Fortnightly Sector-wise FPI Investment Data</p><table border=1>",
         f"<tr><td rowspan=4>Sr. No.{td}<td rowspan=4>Sectors{td}<td colspan=24>AUC as on {end:%B} {end.day}, {end.year}{td}"
         f"<td colspan=24>Net Investment {end:%B} {start:02d}-{end.day}, {end.year}{td}</tr>",
         "<tr>" + f"<td colspan=12>INR Cr.{td}<td colspan=12>US$ Mn.{td}" * 2 + "</tr>",
         "<tr>" + (f"<td rowspan=2>Equity{td}<td colspan=3>Debt{td}<td rowspan=2>Hybrid{td}<td colspan=5>Mutual Funds{td}<td rowspan=2>AIF{td}"
                   f"<td rowspan=2>Total{td}") * 4 + "</tr>",
         "<tr>" + (f"<td>General Limit{td}<td>VRR{td}<td>FAR{td}<td>Equity{td}<td>Debt{td}<td>Hybrid{td}<td>Solution Oriented{td}<td>Others{td}") * 4 + "</tr>"]
    if split:                      # the headings in a table of their own, the rows in the next (some spreadsheet exports do this)
        h.append("</table><table>")
    tot = [0.0] * 48

    def block(eq, extra):
        return [eq, extra, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, eq + extra]
    for i, s in enumerate(SECTORS, 1):
        auc = 50000.0 + i * 7919
        n = net[s]
        vals = block(auc, 44.0) + [x * 10 / usd_rate for x in block(auc, 44.0)] + block(n, 2.0) + [x * 10 / usd_rate for x in block(n, 2.0)]
        tot = [a + b for a, b in zip(tot, vals)]
        h.append(f"<tr><td>{i}{td}<td>{s.replace('&', '&amp;')}{td}" + "".join(f"<td>{cell(v)}{td}" for v in vals) + "</tr>")
    tot[24] += total_delta
    h.append(f"<tr><td>{td}<td>Total{td}" + "".join(f"<td>{cell(v)}{td}" for v in tot) + "</tr>")
    h.append("</table></body></html>")
    return "\n".join(h)


def page_old(end: D, net=None):
    """An older layout: four periods side by side (AUC before, the month's two fortnights, AUC after), Rs crore said above the table only."""
    net = net or nets()
    leaves = ["Equity", "Debt-General Limit", "Debt-VRR", "Debt-FAR", "Hybrid", "MF-Equity", "MF-Debt", "AIF", "Total"]
    groups = [f"AUC as on {end:%B} 15, {end.year}", f"Net Investment {end:%B} 01-15, {end.year}",
              f"Net Investment {end:%B} 16-{end.day}, {end.year}", f"AUC as on {end:%B} {end.day}, {end.year}"]
    h = ["<html><body><b>(Rs. Crore)</b><table>", "<tr><th rowspan=2>Sr No</th><th rowspan=2>Sectors</th>"
         + "".join(f"<th colspan={len(leaves)}>{g}</th>" for g in groups) + "</tr>", "<tr>" + "".join(f"<th>{x}</th>" for x in leaves) * 4 + "</tr>"]
    tot = [0.0] * 36
    for i, s in enumerate(SECTORS, 1):
        n2, n1, auc = net[s], -net[s] / 2, 40000.0 + i * 5000

        def blk(eq):
            return [eq, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, eq + 3.0]
        vals = blk(auc) + blk(n1) + blk(n2) + blk(auc + n2)
        tot = [a + b for a, b in zip(tot, vals)]
        h.append(f"<tr><td>{i}</td><td>{s}</td>" + "".join(f"<td>{cell(v, paren=True)}</td>" for v in vals) + "</tr>")
    h.append("<tr><td></td><td>Grand Total</td>" + "".join(f"<td>{cell(v, paren=True)}</td>" for v in tot) + "</tr></table></body></html>")
    return "\n".join(h)


# ------------------------------------------------------------------------------------------------ the report page
def test_todays_layout_is_read_by_its_headings():
    rep = F.parse_report(page_now(D(2026, 11, 30)), D(2026, 11, 30))
    assert rep.problems == [] and (rep.start, rep.end) == (D(2026, 11, 16), D(2026, 11, 30))
    assert [r.sector for r in rep.rows] == SECTORS                     # every sector, in NSDL's order; Sovereign and Others kept as NSDL lists them
    hc = next(r for r in rep.rows if r.sector == "Healthcare")
    assert hc.equity_net_cr == 4210 and hc.equity_net_usd_mn == round(4210 * 10 / RATE) and hc.equity_auc_cr == 50000 + 12 * 7919 and hc.total_net_cr == 4212
    assert next(r for r in rep.rows if r.sector == "Capital Goods").equity_net_cr == -3781
    assert next(r for r in rep.rows if r.sector.startswith("Media")).sector == "Media, Entertainment & Publication"
    assert rep.total.sector == "Total" and rep.total.equity_net_cr == pytest.approx(sum(nets().values()), abs=1)


def test_a_page_exported_from_a_spreadsheet_with_unclosed_cells_reads_the_same():
    a = F.parse_report(page_now(D(2026, 11, 15)), D(2026, 11, 15))
    b = F.parse_report(page_now(D(2026, 11, 15), close=False), D(2026, 11, 15))
    assert b.problems == [] and [(r.sector, r.equity_net_cr, r.equity_auc_cr) for r in a.rows] == [(r.sector, r.equity_net_cr, r.equity_auc_cr) for r in b.rows]
    assert (a.start, a.end) == (D(2026, 11, 1), D(2026, 11, 15))


def test_an_older_layout_with_both_fortnights_takes_the_one_that_ends_on_the_report_date():
    rep = F.parse_report(page_old(D(2024, 11, 30)), D(2024, 11, 30))
    assert rep.problems == [], rep.problems
    hc = next(r for r in rep.rows if r.sector == "Healthcare")
    assert hc.equity_net_cr == 4210 and hc.equity_auc_cr == 40000 + 12 * 5000 + 4210     # 16-30 Nov, never 1-15 Nov (-2105); the AUC at 30 Nov
    assert next(r for r in rep.rows if r.sector == "Capital Goods").equity_net_cr == -3781 and rep.total.sector == "Grand Total"


def test_a_page_that_does_not_add_up_or_has_an_impossible_rate_is_refused_with_the_reason():
    bad = F.parse_report(page_now(D(2026, 11, 30), total_delta=900), D(2026, 11, 30))
    assert any("add up" in p for p in bad.problems)
    swapped = F.parse_report(page_now(D(2026, 11, 30), usd_rate=9.42), D(2026, 11, 30))
    assert any("rupee rate" in p for p in swapped.problems)
    wrong = F.parse_report(page_now(D(2026, 11, 15)), D(2026, 11, 30))                      # the page is for another fortnight
    assert any("not the fortnight's end" in p for p in wrong.problems)
    assert "Net Investment" in F.parse_report("<html><table><tr><td>Sectors</td></tr></table></html>", D(2026, 11, 30)).problems[0]
    assert F.parse_report("", D(2026, 11, 30)).problems


def test_headings_in_a_table_of_their_own_are_read_by_position_with_every_check():
    rep = F.parse_report(page_now(D(2026, 11, 30), split=True), D(2026, 11, 30))
    assert rep.problems == [], rep.problems
    hc = next(r for r in rep.rows if r.sector == "Healthcare")
    assert (hc.equity_net_cr, hc.equity_auc_cr, hc.total_net_cr) == (4210, 50000 + 12 * 7919, 4212) and len(rep.rows) == 24
    bad = F.parse_report(page_now(D(2026, 11, 30), split=True, total_delta=900), D(2026, 11, 30))
    assert any("add up" in p for p in bad.problems)                                          # by position too, a total that does not add up is refused
    other = F.parse_report(page_now(D(2026, 11, 15), split=True), D(2026, 11, 30))
    assert any("does not show the date" in p for p in other.problems)                         # and a page for another fortnight


def test_the_fortnight_list_and_the_report_addresses():
    page = ('<select name="ddlfortnighly" id="ddlfortnighly"><option value="0">Select</option>'
            '<option value="~/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_Nov302026.html">NOVEMBER 30, 2026</option>'
            '<option value="~/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_November152026.html">NOVEMBER 15, 2026</option>'
            '<option value="~/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_JUL152023.html">JULY 15, 2023</option>'
            '<option value="~/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInestSector_Sep152014.htm">SEPTEMBER 15, 2014</option></select>')
    got = F.parse_listing(page)
    assert set(got) == {D(2026, 11, 30), D(2026, 11, 15), D(2023, 7, 15)}                  # 2014 is before the 22-sector classification
    assert got[D(2026, 11, 30)] == F.REPORT_DIR + "FIIInvestSector_Nov302026.html"
    assert F.candidate_urls(D(2026, 11, 30))[:2] == [F.REPORT_DIR + "FIIInvestSector_Nov302026.html", F.REPORT_DIR + "FIIInvestSector_November302026.html"]
    assert F.fortnight_ends(D(2026, 10, 1), D(2026, 12, 5)) == [D(2026, 11, 30), D(2026, 11, 15), D(2026, 10, 31), D(2026, 10, 15)]
    assert F.fortnight_of(D(2026, 2, 28)) == (D(2026, 2, 16), D(2026, 2, 28)) and F.label(D(2026, 11, 16), D(2026, 11, 30)) == "16–30 Nov 2026"


# ------------------------------------------------------------------------------------------------ the job and the route
def listing(ends):
    return "".join(f'<option value="~/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_{e:%b}{e.day:02d}{e.year}.html">{e:%B %d, %Y}</option>'
                   for e in ends)


def fake_nsdl(listed, broken=(), down=False):
    seen = []

    def handler(req: httpx.Request):
        seen.append(req.url.path)
        if down:
            return httpx.Response(503)
        if req.url.path.endswith("FPI_Fortnightly_Selection.aspx"):
            return httpx.Response(200, text=f"<select id='ddlfortnighly'>{listing(listed)}</select>")
        name = req.url.path.rsplit("_", 1)[-1].split(".")[0]
        for e in listed:
            if name == f"{e:%b}{e.day:02d}{e.year}":
                return httpx.Response(200, text=page_now(e, total_delta=900 if e in broken else 0))
        return httpx.Response(404)
    return httpx.MockTransport(handler), seen


@pytest.fixture
async def fstore():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    async with st.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS fpi_sector_flows, fpi_sector_reports")
        await conn.execute((Path(F.__file__).parent / "migrations" / "188_fpi_sector_flows.sql").read_text())
    yield st
    await st.close()


@pytest.mark.integration
async def test_the_job_reads_newest_first_a_few_pages_a_run_and_never_twice(fstore):
    today = D(2026, 12, 6)
    listed = [e for e in F.wanted(today) if e != D(2026, 11, 30)]       # 30 Nov not posted yet (6 days after it ended)
    t, seen = fake_nsdl(listed, broken={D(2026, 10, 31)})
    r = await F.refresh(fstore, transport=t, today=today, max_reports=3, pause=0)
    assert r["read"] == ["2026-11-15", "2026-10-15"] and r["failed"] == ["2026-10-31"] and r["missing"] == ["2026-11-30"], r
    assert r["status"] == "partial" and r["notReached"] == len(F.wanted(today)) - 4 and r["calls"] == 4      # the list and three report pages
    async with fstore.pool.acquire() as conn:
        rows = {x["fortnight_end"]: dict(x) for x in await conn.fetch("SELECT * FROM fpi_sector_reports")}
    assert "had not posted" in rows[D(2026, 11, 30)]["reason"] and "add up" in rows[D(2026, 10, 31)]["reason"] and rows[D(2026, 11, 15)]["sectors"] == 24
    seen.clear()
    r2 = await F.refresh(fstore, transport=t, today=today, max_reports=3, pause=0)
    assert "2026-11-15" not in r2["read"] and not any("Nov152026" in p for p in seen)          # a report already read is never asked again
    assert r2["read"][:2] == ["2026-09-30", "2026-09-15"] and r2["failed"] == ["2026-10-31"]   # a refused one is tried again


@pytest.mark.integration
async def test_when_the_list_is_down_each_report_is_tried_at_its_usual_addresses(fstore, monkeypatch):
    from types import SimpleNamespace
    from finlit import flows

    async def nosleep(_s):
        return None
    monkeypatch.setattr(flows, "asyncio", SimpleNamespace(sleep=nosleep))      # NSDL's retries wait seconds; not in a test
    today = D(2026, 12, 6)
    good, _ = fake_nsdl([D(2026, 11, 15)])

    def handler(req):
        if req.url.path.endswith("FPI_Fortnightly_Selection.aspx"):
            return httpx.Response(500)
        return good.handle_request(req)
    r = await F.refresh(fstore, transport=httpx.MockTransport(handler), today=today, max_reports=2, pause=0)
    assert r["listing"].startswith("failed") and r["read"] == ["2026-11-15"] and r["status"] == "partial"
    async with fstore.pool.acquire() as conn:
        miss = await conn.fetchrow("SELECT * FROM fpi_sector_reports WHERE fortnight_end = '2026-11-30'")
    assert miss["status"] == "missing" and "not posted" in miss["reason"]
    down, _ = fake_nsdl([], down=True)
    r3 = await F.refresh(fstore, transport=down, today=today, max_reports=1, pause=0)
    assert r3["status"] == "failed" and r3["read"] == [] and r3["failed"] == ["2026-11-30"]         # the job's run fails, so it is retried


@pytest.mark.integration
async def test_the_route_serves_every_fortnight_with_its_status_and_says_dii_is_not_published(fstore):
    today = D(2026, 12, 6)
    t, _ = fake_nsdl([D(2026, 11, 15), D(2026, 10, 31)])
    await F.refresh(fstore, transport=t, today=today, max_reports=8, pause=0)
    from finlit.api import create_app
    from finlit.config import Settings
    app = create_app(Settings(finedge_api_key="t", finedge_mode="fixtures", database_url="x", redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")), store=fstore)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get("/api/flows/sectors")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
    d = r.json()
    f = {x["end"]: x for x in d["fortnights"]}
    assert f["2026-11-15"]["status"] == "ok" and f["2026-11-15"]["label"] == "1–15 Nov 2026"
    hc = next(x for x in f["2026-11-15"]["sectors"] if x["sector"] == "Healthcare")
    assert hc["equityNetCr"] == 4210 and hc["equityHoldingsCr"] == 50000 + 12 * 7919 and f["2026-11-15"]["total"]["equityNetCr"] is not None
    assert f["2026-11-30"]["status"] == "missing" and f["2026-11-30"]["reason"]                     # every missing fortnight carries its reason
    # task #749: the route lists the fortnights wanted as of the real date in India (build() uses today), not the refresh's 6 Dec: compare with the
    # same date, or the test breaks each time a new fortnight falls due (it did on 16 Dec 2026, 27 against 26)
    # 20 Dec 2026 (21 Dec in India): the route lists every fortnight the refresh stored (those wanted as of its 6 Dec) and every one wanted as of
    # the real date, so as the window slides the old stored ones stay listed with their status (15 Nov 2025 here) beside the newly due ones;
    # a count against today's window alone broke each time either end moved (27 against 26)
    want = sorted(set(F.wanted(today)) | set(F.wanted(datetime.now(F.IST).date())), reverse=True)
    assert all(x.get("reason") for x in d["fortnights"] if x["status"] != "ok") and [x["end"] for x in d["fortnights"]] == [e.isoformat() for e in want]
    assert d["dii"]["available"] is False and "not reported by sector" in d["dii"]["reason"] and d["coverage"]["reports"] == 2
    assert "not investment advice" in d["disclaimer"]


def test_the_job_is_registered_gentle_and_never_inside_the_flows_job():
    from finlit.jobs.registry import by_name, limit_policy
    jobs = by_name({})
    j = jobs["fpi-sectors"]
    assert j.args[0] == "refresh-fpi-sectors" and j.cls == "light" and j.max_runtime_min == 8 and limit_policy(j).startswith("deadline")
    assert jobs["flows"].args == ("refresh-flows",) and jobs["flows"].max_runtime_min == 20          # the flows job is untouched
