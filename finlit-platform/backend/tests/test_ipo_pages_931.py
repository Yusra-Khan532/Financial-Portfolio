"""Task #931: InvestorGain's GMP page has come without its data since 17 Dec 2026, and nothing was stored for nine days while the job said "ok".

The two page types are here in the shape they really arrive in (checked against pages read on 26 Dec 2026), with made-up companies: the GMP page is a shell
(title and site links only), the IPO page carries the record, the FinancialProduct data and one GMP row a day. Checked: the IPO page is read, what a page
does not give never blanks what we hold, and a run that reads pages and gets nothing does not end "ok"."""
import json
from datetime import date

import pytest

from finlit import ipoapi, ipogmp
from finlit.iporecord import parse_detail

URL = "https://www.investorgain.com/ipo/example-cables-ipo/1942/"
SITE = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","name":"InvestorGain.com"}</script>'


def _page(title: str, stream: str, ld: str = "") -> str:
    return f"<html><head><title>{title}</title></head><body>{SITE}{ld}<script>self.__next_f.push([1,{json.dumps(stream)}])</script></body></html>"


def gmp_shell(name: str = "Example Cables") -> str:
    return _page(f"{name} IPO GMP Today &amp; History", '8:["$","link","7",{"rel":"stylesheet","href":"/_next/static/chunks/x.css"}]')


def _row(day: str, gmp: str, at: str) -> dict:
    return {"id": 1, "gmp_date": day, "gmp": gmp, "gmp_compare_desc": "", "last_updated": at}


GMP_ROWS = [_row("26-12-2026", "8", "26-Dec-2026 10:02"), _row("25-12-2026", "5", "25-Dec-2026 23:37"), _row("24-12-2026", "", "24-Dec-2026 23:37")]


def ipo_page(name="Example Cables", kind="IPO", rows=GMP_ROWS, lp="", ld_date="", sub=None, sector="Cables - Electricals", **over) -> str:
    rec = {"company_name": f"{name} Ltd.", "issue_price": "100.00-106.00", "issue_price_lower": "100.00", "issue_price_upper": "106.00", "issue_price_final": "",
           "max_price_to_display": "106.00", "ipo_category_sub": "SME" if "SME" in kind else "IPO", "issue_open_date": "2026-12-28T00:00:00.000Z",
           "issue_close_date": "2026-12-30T00:00:00.000Z", "timetable_listing_dt": "4th Jan 2027", "issue_process_type": "BB", "ipo_listing_at": "BSE, NSE",
           "listing_price": lp, "ipo_listing_date": ld_date, "market_lot_size": 141, "ttl_issue_size_fresh_in_amt": "3000000000.00",
           "ttl_issue_size_ofs_in_amt": "1350000000.00", "prospectus_rhp": "https://example.com/rhp.pdf", **over}
    stream = json.dumps({"ipoData": [rec], "gmpData": rows}, separators=(",", ":"))
    props = [{"name": "Issue Size", "value": "435.00"}] + ([{"name": "Sector", "value": sector}] if sector else []) + ([{"name": "Subscription", "value": sub}] if sub else [])
    ld = '<script type="application/ld+json">' + json.dumps({"@type": "FinancialProduct", "additionalProperty": props}) + "</script>"
    return _page(f"{name} {kind} Details 2026 Date, Price, GMP &amp; Review", stream, ld)


def test_the_gmp_page_is_a_shell_and_the_ipo_page_is_read():
    assert ipogmp.parse_page(gmp_shell(), 1942, URL) is None
    r = ipogmp.parse_page(ipo_page(), 1942, URL)
    assert (r["name"], r["board"], r["issue_price"], r["issue_size_cr"], r["sector"], r["listed"]) == ("Example Cables", "mainboard", 106.0, 435.0, "Cables - Electricals", False)
    assert r["gmp"] == 8.0 and r["history"] == [{"t": "2026-12-25T18:07:00.000Z", "gmp": 5.0}, {"t": "2026-12-26T04:32:00.000Z", "gmp": 8.0}]   # oldest first, at its own time (UTC)
    d = parse_detail(ipo_page())
    assert (d["timetable"]["open"], d["timetable"]["close"], d["timetable"]["listing"], d["issue"]["totalCr"]) == ("2026-12-28", "2026-12-30", "2027-01-04", 435.0)


@pytest.mark.parametrize("name,kind", [("Example Cables", "IPO"), ("Example Foods", "SME IPO"), ("Example InvIT Trust InvIT", "InvIT"), ("Example IPO Services", "IPO")])
def test_the_name_is_the_company_only(name, kind):
    assert ipogmp.parse_page(ipo_page(name=name, kind=kind), 1, URL)["name"] == name


def test_every_issue_is_read_from_its_ipo_page_at_the_same_id():
    got = ipogmp.page_urls("<loc>https://www.investorgain.com/gmp/example-cables-ipo/1942/</loc>")
    assert got == [{"id": 1942, "slug": "example-cables-ipo", "url": URL}] and ipogmp.SITEMAPS[0].endswith("a=18")


def test_what_the_page_does_not_give_is_kept():
    old = ipogmp.parse_page(ipo_page(sub="12.5", lp="120.00", ld_date="2027-01-04T00:00:00.000Z"), 1942, URL)
    old.update(nse="EXCABLES", detail=parse_detail(ipo_page()), history=json.dumps([{"t": "2026-12-16T18:02:00.000Z", "gmp": 35.0}]))
    bare = ipogmp.parse_page(ipo_page(rows=[], sector=None), 1942, URL)
    bare["detail"] = parse_detail(ipo_page(rows=[], prospectus_rhp="", ipo_listing_at=""))
    r = ipogmp.keep(bare, old)
    assert (r["nse"], r["sector"], r["subscription"], r["listed"], r["listing_price"], r["listing_date"]) == ("EXCABLES", "Cables - Electricals", 12.5, True, 120.0, date(2027, 1, 4))
    assert (r["gmp"], r["gmp_pct"], r["listing_pct"]) == (8.0, 7.55, 13.21) and r["history"] == [{"t": "2026-12-16T18:02:00.000Z", "gmp": 35.0}]
    assert r["detail"]["documents"]["rhp"] == "https://example.com/rhp.pdf" and r["detail"]["issue"]["exchanges"] == ["BSE", "NSE"]
    assert ipogmp.keep({**bare, "detail": None}, old)["detail"] == old["detail"] and ipogmp.keep(bare, None) is bare


def test_a_size_and_its_parts_change_together():
    old = {"issue": {"totalCr": 435.0, "freshCr": 300.0, "ofsCr": 135.0, "lotSize": 141.0}}
    assert ipogmp.fill({"issue": {"totalCr": 300.0, "freshCr": 300.0, "ofsCr": None, "lotSize": None}}, old) == \
        {"issue": {"totalCr": 300.0, "freshCr": 300.0, "ofsCr": None, "lotSize": 141.0}}
    assert ipogmp.fill({"issue": {"totalCr": None, "freshCr": None, "ofsCr": None}}, old) == old
    assert ipogmp.fill({"withdrawn": False}, {"withdrawn": True}) == {"withdrawn": False}       # a value, not a gap


def test_the_grey_market_log_grows_and_is_never_replaced():
    old = [{"t": "2026-12-16T18:02:00.000Z", "gmp": 35.0}, {"t": "2026-12-16T18:37:00.000Z", "gmp": 28.0}]
    assert ipogmp.join_history(old, []) == old
    got = ipogmp.join_history(old, [{"t": "2026-12-16T10:00:00.000Z", "gmp": 1.0}, {"t": "2026-12-26T04:32:00.000Z", "gmp": 8.0}])
    assert got == old + [{"t": "2026-12-26T04:32:00.000Z", "gmp": 8.0}]                          # an earlier reading than our last is not inserted
    assert ipogmp.join_history(got, [{"t": "2026-12-26T05:02:00.000Z", "gmp": 8.0}])[2:] == [{"t": "2026-12-26T05:02:00.000Z", "gmp": 8.0}]     # same day, same figure
    assert len(ipogmp.join_history(got, [{"t": "2026-12-26T05:02:00.000Z", "gmp": 9.0}])) == 4


NO_PRICE = {"issue_price": "", "issue_price_lower": "", "issue_price_upper": "", "max_price_to_display": ""}


def test_an_issue_without_a_price_yet_is_not_an_unreadable_page():
    def waits(**over):
        page = ipo_page(**{**NO_PRICE, **over})
        assert ipogmp.parse_page(page, 1, URL) is None
        return ipogmp.no_price_yet(parse_detail(page), date(2026, 12, 26))
    assert waits() and waits(issue_open_date="")                                                 # announced: opens later, or no dates yet
    assert waits(issue_withdraw=1, issue_open_date="2026-12-01T00:00:00.000Z")                   # withdrawn
    assert not waits(issue_open_date="2026-12-26T00:00:00.000Z")                                 # open for bids and no price: the page has changed
    assert not ipogmp.no_price_yet(parse_detail(gmp_shell()), date(2026, 12, 26))                # the empty shell


@pytest.mark.parametrize("stored,skipped,errors,want", [(30, 0, 0, "ok"), (0, 0, 0, "ok"), (0, 3, 0, "failed"), (0, 0, 30, "failed"), (0, 1, 0, "partial"),
                                                        (10, 11, 0, "partial"), (10, 5, 5, "ok")])
def test_how_a_run_ends(stored, skipped, errors, want):
    from finlit.jobs.reasons import explain
    o = ipogmp.outcome({"stored": stored, "skipped": skipped, "errors": errors})
    assert o["status"] == want and (want == "ok" or "InvestorGain" in explain(o))


def test_the_calendar_shows_the_whole_issue_and_dates_the_gmp():
    cal = {"id": 1, "name": "Example Cables Limited", "status": "upcoming", "openDate": "2026-12-28", "issueSizeCr": 304.5, "details": {}}
    rec = {"ig_id": 1942, "detail": parse_detail(ipo_page()), "issue_size_cr": 435, "gmp": 8, "gmp_pct": 7.55, "gmp_at": "2026-12-26T04:32:00.000Z", "listed": False}
    out = ipoapi.complete(cal, rec, date(2026, 12, 26))
    assert out["issueSizeCr"] == 435.0 and out["recordId"] == 1942 and out["details"]["gmp"]["asOf"] == "2026-12-26T04:32:00.000Z"
    assert ipoapi.complete(cal, {**rec, "detail": None, "issue_size_cr": None}, date(2026, 12, 26))["issueSizeCr"] == 304.5


# ------------------------------------------------------------------------------------------------ the job, against Postgres
from test_auth import app  # noqa: F401,E402
from test_integration import ingested, make_settings, store  # noqa: F401,E402

IDS = (1942, 1943, 1944)


async def _run(st, body) -> dict:
    import httpx
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        asked.append(str(req.url))
        if "sitemap" in str(req.url):
            return httpx.Response(200, text="".join(f"<loc>https://www.investorgain.com/gmp/example-{i}-ipo/{i}/</loc>" for i in IDS))
        return httpx.Response(200, text=body(int(str(req.url).rstrip("/").rsplit("/", 1)[1])))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        out = await ipogmp.refresh(st, pause_s=0, http=http, nse_limit=0)
    assert all("/ipo/" in u for u in asked if "sitemap" not in u)
    return out


@pytest.mark.integration
async def test_a_new_issue_gets_its_page_and_an_empty_run_fails_without_touching_it(app):  # noqa: F811
    from httpx import ASGITransport, AsyncClient
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
    out = await _run(st, lambda i: ipo_page(name=f"Example {i}"))
    assert (out["status"], out["stored"], out["withDetail"]) == ("ok", 3, 3)
    async with st.pool.acquire() as conn:
        before = [dict(r) for r in await conn.fetch("SELECT * FROM ipo_gmp ORDER BY ig_id")]
    out = await _run(st, lambda i: gmp_shell())
    assert out["status"] == "failed" and out["skipped"] == 3 and "none could be stored" in out["error"]
    async with st.pool.acquire() as conn:
        assert [dict(r) for r in await conn.fetch("SELECT * FROM ipo_gmp ORDER BY ig_id")] == before
    out = await _run(st, lambda i: ipo_page(name=f"Example {i}", rows=[], sector=None) if i == 1942 else gmp_shell())
    assert out["status"] == "partial"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = (await c.get("/api/ipos/record/1942")).json()
        assert (r["name"], r["openDate"], r["sector"], r["gmp"], len(r["gmpHistory"]), r["issueSizeCr"]) == ("Example 1942", "2026-12-28", "Cables - Electricals", 8.0, 2, 435.0)
        assert r["url"] == "https://www.investorgain.com/ipo/example-1942-ipo/1942/"


@pytest.mark.integration
async def test_a_quiet_week_of_announced_and_withdrawn_issues_ends_ok(app):  # noqa: F811
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
    for _ in range(2):                                                                           # run after run
        out = await _run(st, lambda i: ipo_page(**NO_PRICE, issue_withdraw=1) if i == 1942 else ipo_page(**{**NO_PRICE, "issue_open_date": ""}))
        assert (out["status"], out["noPrice"], out["stored"], out["skipped"]) == ("ok", 3, 0, 0)
