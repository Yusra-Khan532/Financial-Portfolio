"""Task #892: mutual-fund holdings apart from DII, from each quarterly shareholding pattern.

Seen 20 Dec 2026: a member asked FinLit AI for mutual-fund holding changes and it answered with DII as a stand-in, because FinLit stored domestic
institutions only as a total (the data provider's shareholding payload has no mutual fund category). What must hold now:

  1. the reader takes the Mutual Funds line of Table III (Institutions (Domestic) > Mutual Funds) from the filing, keeps it only when its own sums
     agree, never reads a missing line as 0, and settles the quarter from the filing;
  2. the fetcher reads robots.txt first and obeys it, asks one file at a time with FinLit's agent, and stops a host at its first 401/403/429 or
     bot challenge: no retry, no relay;
  3. the job keeps each figure in alt_point (no new table) with its link, quarter end and read date, never twice, continues where it stopped,
     records a refusal as a refusal, and stays small (a 2 GB server);
  4. the figure is served apart from DII (DII keeps counting it): GET /api/ownership/mutual-funds/{symbol}, the shareholding screen's `mf`, and
     FinLit AI's get_shareholding; when it is missing the answer says so plainly and shows DII only as DII.

Fixtures (tests/fixtures/mf_holdings_892/) are SYNTHETIC: SEBI's prescribed layout with a made-up company's figures, because both exchanges and a
company website refused the polite requests made while building this (their README says which, with the status)."""

from __future__ import annotations

import io
import json
import re
import tracemalloc
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
import pytest

from finlit import holdings_screen as HS
from finlit.ask import holdings as AH, routing as R, tools as T
from finlit.jobs.registry import LIMIT_POLICY, QUIET_GAP, build_jobs, limit_policy
from finlit.mcp import tools as M
from finlit.mcp.gateway import Gateway
from finlit.mfholdings import api as mf_api, job, reader

FIX = Path(__file__).parent / "fixtures" / "mf_holdings_892"
TEXT = (FIX / "shp_2022_format.txt").read_text()
IST = ZoneInfo("Asia/Kolkata")
UA = "FinLit-data/1.0 (+https://finlitventures.com)"


def pdf_of(text: str) -> bytes:
    """The fixture's text as a PDF with a text layer (reportlab), one line of the text per line of the page."""
    from reportlab.lib.pagesizes import A3, landscape
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=landscape(A3))
    _, h = landscape(A3)
    y = h - 30
    for i, ln in enumerate(text.splitlines()):
        if i and i % 20 == 0:
            c.showPage()
            y = h - 30
        c.setFont("Helvetica", 6)
        c.drawString(20, y, ln)
        y -= 12
    c.save()
    return buf.getvalue()


# ------------------------------------------------------------------------------------------------ 1. the reader
def test_the_mutual_funds_line_of_table_iii_is_read_and_checked_by_its_own_sums():
    r = reader.read(TEXT)
    assert r.refused is None and (r.pct, r.shares, r.holders) == (8.3, 41_500_000, 28)
    assert r.period == date(2026, 9, 30) and r.dii_subtotal == 13.0 and r.total_shares == 500_000_000 and r.form == "2022 format"
    assert r.checks == ["row sum: 41,500,000 + 0 + 0 = 41,500,000 shares", "within the filing's Sub-Total (B)(1) Institutions (Domestic) 13.0%",
                        "41,500,000 of 500,000,000 shares = 8.30%"]
    # the line of a named fund below the category ("Example Mutual Fund - ...", 5.20%) is never taken for the category
    assert r.pct != 5.2


def test_a_wrapped_row_the_older_format_and_the_html_view_read_the_same_way():
    wrapped = (FIX / "shp_wrapped.txt").read_text()
    assert "(a) Mutual Funds\n28 " in wrapped                       # the label alone on its line, the cells below it
    assert reader.read(wrapped).pct == 8.3
    old = reader.read((FIX / "shp_pre2022.txt").read_text())
    assert (old.pct, old.shares, old.period, old.form) == (4.0, 20_000_000, date(2020, 9, 30), "pre-2022 format")
    assert any("FPIs included in this older format" in c for c in old.checks)
    html = reader.read(reader.html_lines((FIX / "shp_view.html").read_text()))
    assert (html.pct, html.period, html.dii_subtotal) == (8.3, date(2026, 9, 30), 13.0)


def test_a_row_that_fails_a_check_is_not_kept_and_says_why():
    bad_sum = TEXT.replace("(a) Mutual Funds 28 4,15,00,000 0 0 4,15,00,000 8.30", "(a) Mutual Funds 28 4,15,00,000 0 0 4,16,00,000 8.30")
    r = reader.read(bad_sum)
    assert r.pct is None and "own sum does not agree" in r.refused
    above = TEXT.replace("Sub-Total (B)(1) 49 6,50,00,000 0 0 6,50,00,000 13.00", "Sub-Total (B)(1) 49 6,50,00,000 0 0 6,50,00,000 7.00")
    assert "above the filing's own Sub-Total (B)(1)" in reader.read(above).refused
    wrong_pct = TEXT.replace("4,15,00,000 0 0 4,15,00,000 8.30 4,15,00,000", "4,15,00,000 0 0 4,15,00,000 9.30 4,15,00,000")
    assert "not the filed 9.3%" in reader.read(wrong_pct).refused


def test_a_missing_line_is_never_zero_a_nil_line_is_zero():
    gone = "\n".join(ln for ln in TEXT.splitlines() if not ln.startswith(("(a) Mutual Funds", "Example Mutual Fund")))
    r = reader.read(gone)
    assert r.pct is None and r.refused == "the pattern shows no Mutual Funds line"
    nil = TEXT.replace("(a) Mutual Funds 28 4,15,00,000 0 0 4,15,00,000 8.30 4,15,00,000 0 4,15,00,000 8.30 0 0.00 4,15,00,000",
                       "(a) Mutual Funds 0 0 0 0 0 0.00 0 0 0 0.00 0 0.00 0")
    assert reader.read(nil).pct == 0.0
    dashes = TEXT.replace("(a) Mutual Funds 28 4,15,00,000 0 0 4,15,00,000 8.30 4,15,00,000 0 4,15,00,000 8.30 0 0.00 4,15,00,000",
                          "(a) Mutual Funds - - - - - -")
    got = reader.read(dashes)
    assert got.pct == 0.0 and "nil in the filing" in got.checks[0]
    assert reader.read("a scanned page").refused == "no text (a scanned file)"


@pytest.mark.parametrize("text,d", [("30-09-2026", date(2026, 9, 30)), ("30/06/2026", date(2026, 6, 30)), ("31-Mar-2026", date(2026, 3, 31)),
                                    ("31st December 2025", date(2025, 12, 31)), ("September 30, 2026", date(2026, 9, 30)),
                                    ("2026-06-30", date(2026, 6, 30)), ("15-09-2026", None), ("30-08-2026", None), ("soon", None)])
def test_only_a_quarter_end_is_a_period(text, d):
    assert reader.quarter_end(text) == d


def test_the_pdf_is_read_and_its_quarter_settled_from_the_filing_or_its_title():
    pdf = pdf_of(TEXT)
    r = job.read_filing(pdf, "application/pdf", "Shareholding Pattern for the quarter ended September 30, 2026", date(2026, 10, 15))
    assert r.pct == 8.3 and r.period == date(2026, 9, 30) and r.refused is None
    no_period = pdf_of(TEXT.replace("Quarter ending : 30-09-2026", "Filed under Reg. 31"))
    assert job.read_filing(no_period, "application/pdf", "Shareholding Pattern for the quarter ended 30-09-2026", None).period == date(2026, 9, 30)
    assert job.read_filing(no_period, "application/pdf", "Shareholding Pattern", None).refused == "the quarter the pattern is for is not stated"
    clash = job.read_filing(pdf, "application/pdf", "Shareholding pattern for the quarter ended June 30, 2026", None)
    assert clash.pct is None and "announcement says 2026-06-30" in clash.refused
    early = job.read_filing(pdf, "application/pdf", "Shareholding Pattern", date(2026, 9, 1))
    assert early.pct is None and "after the filing date" in early.refused
    assert "XBRL file is not read" in job.read_filing(b"<?xml version='1.0'?><xbrl/>", "application/xml", "", None).refused


# ------------------------------------------------------------------------------------------------ 2. the fetcher
class Site:
    """A fake exchange: answers by path, records every request with its agent."""

    def __init__(self, routes):
        self.routes, self.seen = routes, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append((str(request.url), request.headers.get("user-agent")))
        hit = self.routes.get(request.url.path)
        if hit is None:
            return httpx.Response(404, text="not found")
        status, body, headers = hit if len(hit) == 3 else (*hit, {})
        return httpx.Response(status, content=body if isinstance(body, bytes) else body.encode(), headers=headers)


async def _nap(_):
    return None


def fetcher(site, **kw):
    return job.Fetcher(transport=httpx.MockTransport(site), sleep=_nap, **kw)


ROBOTS_OK = (200, "User-agent: *\nDisallow: /secret/\n")
PDF_URL = "https://www.bseindia.com/xml-data/corpfiling/AttachHis/shp_exampleco.pdf"


async def test_robots_is_read_first_with_finlits_agent_and_the_file_follows():
    site = Site({"/robots.txt": ROBOTS_OK, "/xml-data/corpfiling/AttachHis/shp_exampleco.pdf": (200, pdf_of(TEXT), {"content-type": "application/pdf"})})
    f = fetcher(site)
    body, ctype = await f.get(PDF_URL)
    await f.aclose()
    assert body.startswith(b"%PDF") and ctype == "application/pdf"
    assert [u for u, _ in site.seen] == ["https://www.bseindia.com/robots.txt", PDF_URL]
    assert {a for _, a in site.seen} == {UA} and "FinLit" in UA                       # the honest agent, reused from flows.USER_AGENT
    assert f.log == [("https://www.bseindia.com/robots.txt", 200), (PDF_URL, 200)]


@pytest.mark.parametrize("robots,why", [((403, "Access Denied"), "robots.txt refused (403)"), ((401, ""), "robots.txt refused (401)"),
                                        ((429, ""), "robots.txt refused (429)"),
                                        ((200, "User-agent: *\nDisallow: /xml-data/\n"), "robots.txt disallows /xml-data/corpfiling/AttachHis/shp_exampleco.pdf")])
async def test_a_robots_refusal_means_nothing_more_is_asked_of_that_host(robots, why):
    site = Site({"/robots.txt": robots, "/xml-data/corpfiling/AttachHis/shp_exampleco.pdf": (200, pdf_of(TEXT))})
    f = fetcher(site)
    for _ in range(3):
        with pytest.raises(job.Refused, match=re.escape(why)):
            await f.get(PDF_URL)
    await f.aclose()
    assert [u for u, _ in site.seen] == ["https://www.bseindia.com/robots.txt"]        # once, and never the file
    assert f.refused == {"www.bseindia.com": why}


@pytest.mark.parametrize("status", [401, 403, 429])
async def test_the_first_refusal_of_a_file_stops_the_host_with_no_retry(status):
    site = Site({"/robots.txt": ROBOTS_OK, "/xml-data/corpfiling/AttachHis/shp_exampleco.pdf": (status, "no", {"retry-after": "1"})})
    f = fetcher(site)
    with pytest.raises(job.Refused, match=f"refused the file \\({status}\\)"):
        await f.get(PDF_URL)
    with pytest.raises(job.Refused):
        await f.get(PDF_URL.replace("shp_exampleco", "another"))
    await f.aclose()
    assert len(site.seen) == 2                                                         # robots.txt, the file once; nothing after


async def test_a_bot_challenge_is_a_refusal_a_missing_file_is_gone_and_other_hosts_are_never_asked():
    site = Site({"/robots.txt": ROBOTS_OK, "/a.pdf": (200, "<html><title>Just a moment</title>Please enable JavaScript and solve the captcha</html>"),
                 "/b.pdf": (404, "")})
    f = fetcher(site)
    with pytest.raises(job.Gone):
        await f.get("https://www.bseindia.com/b.pdf")
    with pytest.raises(job.Refused, match="bot challenge"):
        await f.get("https://www.bseindia.com/a.pdf")
    for bad in ("http://www.bseindia.com/c.pdf", "https://example.com/shp.pdf", "https://www.bseindia.com.evil.com/shp.pdf"):
        with pytest.raises(ValueError, match="not an https exchange address"):
            await f.get(bad)
    await f.aclose()
    assert all(urlsplit(u)[:2] == ("https", "www.bseindia.com") for u, _ in site.seen)


async def test_a_redirect_is_followed_only_to_an_exchange_host_and_robots_is_obeyed_there():
    site = Site({"/robots.txt": ROBOTS_OK, "/old.pdf": (302, "", {"location": "https://www.bseindia.com/new.pdf"}),
                 "/new.pdf": (200, pdf_of(TEXT)), "/away.pdf": (302, "", {"location": "https://example.com/x.pdf"})})
    f = fetcher(site)
    body, _ = await f.get("https://www.bseindia.com/old.pdf")
    assert body.startswith(b"%PDF")
    with pytest.raises(ValueError):
        await f.get("https://www.bseindia.com/away.pdf")
    await f.aclose()


async def test_the_budget_and_the_byte_cap_hold():
    site = Site({"/robots.txt": ROBOTS_OK, "/big.pdf": (200, b"%PDF" + b"0" * 2000)})
    f = fetcher(site, budget=1)
    with pytest.raises(job.Spent):
        await f.get("https://www.bseindia.com/big.pdf")                                # robots.txt took the one request
    await f.aclose()
    f = fetcher(site)
    with pytest.raises(ValueError, match="larger than"):
        await f.get("https://www.bseindia.com/big.pdf", cap=1000)
    await f.aclose()


# ------------------------------------------------------------------------------------------------ 3. the screen, pure
JUN, SEP = (2026, 6), (2026, 9)
OWN = {"AAA": {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [20.0, 18.0], "dii": [15.0, 17.5]}},
       "BBB": {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [10.0, 9.5], "dii": [12.0, 12.2]}},
       "CCC": {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [5.0, 5.0], "dii": [8.0, 9.0]}}}
MFS = {"AAA": {"periods": ["Jun 2026", "Sep 2026"], "values": [8.1, 9.6]}, "BBB": {"periods": ["Jun 2026", "Sep 2026"], "values": [6.0, 6.2]},
       "CCC": {"periods": ["Sep 2026"], "values": [4.4]}}


def test_the_screen_applies_a_mutual_fund_condition_on_the_filings_own_line():
    out = HS.screen(sorted(OWN), {}, OWN, {}, HS.parse_where("mf>1"), JUN, SEP, mfs=MFS)
    assert out["notApplied"] == [] and out["conditions"] == ["Mutual funds rose more than 1 pt"]
    assert [r["symbol"] for r in out["matches"]] == ["AAA"] and out["matches"][0]["mf"] == [8.1, 9.6, 1.5]
    assert out["columns"]["mf"].startswith("Mutual funds (shareholding pattern Table III") and "counted inside DII" in out["columns"]["mf"]
    reasons = {r["reason"]: r["symbols"] for r in out["noData"]}
    assert reasons == {"no mutual fund figure read from the Jun 2026 shareholding pattern yet": ["CCC"]}     # never a 0 move
    assert out["acrossTheIndex"]["mf"]["companies"] == 2


def test_with_no_mutual_fund_figures_the_condition_is_not_applied_and_dii_keeps_its_own_name():
    for mfs in (None, {}, {"CCC": MFS["CCC"]}):
        out = HS.screen(sorted(OWN), {}, OWN, {}, HS.parse_where("mf>1"), JUN, SEP, mfs=mfs)
        assert out["notApplied"][0]["condition"] == "Mutual funds rose more than 1 pt" and "not applied" in out["notApplied"][0]["why"]
        assert list(out["columns"]) == ["dii"] and out["columns"]["dii"].startswith("Domestic institutions (DII")
        assert "not a mutual fund figure" in out["notApplied"][0]["why"]


async def test_the_screen_tool_tells_the_model_to_answer_with_the_mf_column():
    class Gw:
        async def json(self, path, params=None, **kw):
            return {"columns": {"mf": "Mutual funds"}, "asOf": "x", "source": "s", "notes": []}
    out = await AH.screen_shareholding(Gw(), {"index": "Nifty 50", "conditions": [{"holder": "mf", "change_above": 1}]})
    assert any("answer the mutual fund question with it" in n for n in out.notes)
    desc = AH.CONDITION["properties"]["holder"]["description"]
    assert "NOT stored" not in desc and "mutual funds alone: the Mutual Funds line" in desc


# ------------------------------------------------------------------------------------------------ 4. routing and the job's registration
@pytest.mark.parametrize("q", ["How did mutual fund holding in HDFC Bank change last quarter?", "MF stake change in Infosys",
                               "mutual fund shareholding of TCS over the last 4 quarters"])
def test_a_mutual_fund_holding_question_about_one_company_goes_to_the_shareholding_tools(q):
    kinds = R.classify(q, named_company=True)
    assert "holdings" in kinds and "funds" not in kinds and "get_shareholding" in R.note(kinds)


def test_fund_questions_and_the_other_holders_are_unchanged():
    assert R.classify("which mutual funds hold HDFC Bank?", named_company=True) == ["company", "funds"]
    assert "holdings" not in R.classify("promoter holding of Wipro", named_company=True)
    assert R.classify("what is SIP in mutual funds") == ["funds"]


def test_the_job_runs_once_a_day_in_the_quiet_gap_light_and_resumable():
    j = {x.name: x for x in build_jobs({})}["mf-holdings"]
    assert j.args[0] == "refresh-mf-holdings" and "--max-minutes" in j.args and j.cls == "light" and j.weight_mb == 180
    assert j.resumable and limit_policy(j) == "resume" and "mf-holdings" not in LIMIT_POLICY and j.time_rule is QUIET_GAP
    assert float(j.args[j.args.index("--max-minutes") + 1]) < j.max_runtime_min
    at = lambda h, m, d=21: datetime(2026, 12, d, h, m, tzinfo=IST)   # noqa: E731
    assert QUIET_GAP.ok(at(21, 30)) and QUIET_GAP.ok(at(22, 59)) and not QUIET_GAP.ok(at(23, 0)) and not QUIET_GAP.ok(at(21, 29))
    assert QUIET_GAP.next_start(at(10, 0)) == at(21, 30) and QUIET_GAP.next_start(at(23, 5)) == at(21, 30, 22)
    docs = (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()
    assert "mf-holdings" in docs and "refresh-mf-holdings" in docs


def test_nothing_advises():
    text = " ".join([mf_api.LABEL, mf_api.COUNTED_IN, mf_api.SOURCE, mf_api.DESCRIBE, HS.MF_WHY, HS.MF_NOTE, job.__doc__ or "",
                     next(t for t in M.TOOLS if t.name == "get_shareholding").description])
    assert not re.search(r"\b(buy|sell|hold|accumulate|avoid|target|best|multibagger)\b", text, re.I)


# ------------------------------------------------------------------------------------------------ 5. on the database: the job, the route, the tool
from test_integration import make_settings, store  # noqa: E402,F401  (fixtures)

LINKS = {"EXAMPLECO": "https://www.bseindia.com/xml-data/corpfiling/AttachHis/shp_exampleco.pdf",
         "SAMPLECO": "https://www.bseindia.com/xml-data/corpfiling/AttachHis/shp_sampleco.pdf",
         "NOLINECO": "https://www.bseindia.com/xml-data/corpfiling/AttachHis/shp_nolineco.pdf"}
NOLINE = "\n".join(ln for ln in TEXT.splitlines() if not ln.startswith(("(a) Mutual Funds", "Example Mutual Fund")))


async def _clean(conn):
    await conn.execute("DELETE FROM alt_point WHERE family = 'shp_mf'")
    await conn.execute("DELETE FROM alt_source WHERE family = 'shp_mf' OR family LIKE 'shp\\_mf/%'")
    await conn.execute("DELETE FROM feed_items WHERE dedupe LIKE 'test-892-%'")


async def _seed_feed(conn, rows):
    from finlit.feed import FILING_SOURCE
    for i, (sym, title, link, day) in enumerate(rows):
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                           "VALUES ('news', $1, $2, $2, $3, $4, $5, 'Company Update', true, $6)", title, sym, FILING_SOURCE, link, day, f"test-892-{i}")


def _exchange(pdfs, robots=ROBOTS_OK):
    return Site({"/robots.txt": robots, **{"/xml-data/corpfiling/AttachHis/" + k: (200, v, {"content-type": "application/pdf"}) for k, v in pdfs.items()}})


@pytest.mark.integration
async def test_the_job_keeps_each_figure_with_its_link_quarter_and_read_date_once(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed_feed(conn, [("EXAMPLECO", "Shareholding Pattern for the quarter ended September 30, 2026", LINKS["EXAMPLECO"], today),
                                ("SAMPLECO", "Shareholding for the Period Ended September 30, 2026", LINKS["SAMPLECO"], today),
                                ("NOLINECO", "Shareholding Pattern", LINKS["NOLINECO"], today),
                                ("TCS", "Board Meeting Intimation", "https://www.bseindia.com/xml-data/corpfiling/AttachHis/board.pdf", today)])
    sample = TEXT.replace("4,15,00,000 0 0 4,15,00,000 8.30 4,15,00,000 0 4,15,00,000 8.30", "3,00,00,000 0 0 3,00,00,000 6.00 3,00,00,000 0 3,00,00,000 6.00")
    site = _exchange({"shp_exampleco.pdf": pdf_of(TEXT), "shp_sampleco.pdf": pdf_of(sample), "shp_nolineco.pdf": pdf_of(NOLINE)})
    out = await job.run(store, limit=20, fetcher=fetcher(site))
    assert (out["filings"], out["read"], out["added"], out["unreadable"], out["state"], out["status"]) == (3, 2, 2, 1, "ok", "ok")
    assert out["reasons"] == {"the pattern shows no Mutual Funds line": 1} and out["requests"] == 4
    assert not any("board.pdf" in u for u, _ in site.seen)                             # only shareholding-pattern filings are asked for
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM alt_point WHERE series = 'shp_mf:EXAMPLECO' AND superseded_at IS NULL")
        assert (row["month"], float(row["value"]), row["unit"], row["family"], row["link"], row["published"]) == \
            (date(2026, 9, 1), 8.3, "% of shares", "shp_mf", LINKS["EXAMPLECO"], today)
        assert row["read_at"] is not None and row["checked"].startswith("mf-holdings reader v1, 2022 format: row sum: 41,500,000")
        assert await conn.fetchval("SELECT count(*) FROM alt_point WHERE series = 'shp_mf:NOLINECO'") == 0      # no line: nothing, never 0
        src = await conn.fetchrow("SELECT state, points, last_month, last_link FROM alt_source WHERE family = 'shp_mf'")
        assert (src["state"], src["points"], src["last_month"]) == ("ok", 2, date(2026, 9, 1))
    # resumable: a second run finds nothing left and asks the exchange nothing
    site2 = _exchange({})
    again = await job.run(store, limit=20, fetcher=fetcher(site2))
    assert again["filings"] == 0 and site2.seen == [] and again["state"] == "waiting"
    # a revised filing for the same quarter supersedes the old figure; it is never overwritten
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, auto, dedupe) VALUES ('news', "
                           "'Revised Shareholding Pattern for the quarter ended 30-09-2026', 'EXAMPLECO', 'EXAMPLECO', 'Exchange filing', $1, $2, true, "
                           "'test-892-rev')", LINKS["EXAMPLECO"].replace(".pdf", "_rev.pdf"), today)
    revised = TEXT.replace("4,15,00,000 0 0 4,15,00,000 8.30 4,15,00,000 0 4,15,00,000 8.30", "4,20,00,000 0 0 4,20,00,000 8.40 4,20,00,000 0 4,20,00,000 8.40") \
                  .replace("Sub-Total (B)(1) 49 6,50,00,000 0 0 6,50,00,000 13.00", "Sub-Total (B)(1) 49 6,55,00,000 0 0 6,55,00,000 13.10")
    third = await job.run(store, limit=20, fetcher=fetcher(_exchange({"shp_exampleco_rev.pdf": pdf_of(revised)})))
    assert third["revised"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT value, superseded_at IS NULL AS cur FROM alt_point WHERE series = 'shp_mf:EXAMPLECO' ORDER BY id")
        assert [(float(r["value"]), r["cur"]) for r in rows] == [(8.3, False), (8.4, True)]
        await _clean(conn)


@pytest.mark.integration
async def test_a_refusing_exchange_is_recorded_as_refused_and_the_filings_stay_pending(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed_feed(conn, [("EXAMPLECO", "Shareholding Pattern", LINKS["EXAMPLECO"], today), ("SAMPLECO", "Shareholding Pattern", LINKS["SAMPLECO"], today)])
    site = _exchange({"shp_exampleco.pdf": pdf_of(TEXT)}, robots=(403, "Access Denied"))
    out = await job.run(store, limit=20, fetcher=fetcher(site))
    assert (out["read"], out["hostLeft"], out["state"], out["status"], out["requests"]) == (0, 2, "refused", "partial", 1)
    assert out["hostsLeft"] == {"www.bseindia.com": "robots.txt refused (403)"} and "stay pending" in out["why"]
    async with store.pool.acquire() as conn:
        src = await conn.fetchrow("SELECT state, why FROM alt_source WHERE family = 'shp_mf'")
        assert src["state"] == "refused" and src["why"] == "www.bseindia.com: robots.txt refused (403)"
        pending = await conn.fetch(job.PENDING_SQL, "Exchange filing", date(2026, 1, 1), 10)
        assert len(pending) == 2                                                       # asked again on a later night
        await _clean(conn)


@pytest.mark.integration
async def test_the_job_stays_small(store):  # noqa: F811
    """A 2 GB server: 60 filings in one run, one file in memory at a time. tracemalloc measures what the run itself allocates (the PDF reader
    included); the whole worker process's peak is in docs/JOBS.md (measured with scripts in the same way)."""
    today = date.today()
    pdf = pdf_of(TEXT)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed_feed(conn, [(f"CO{i:03d}", "Shareholding Pattern for the quarter ended September 30, 2026",
                                 f"https://www.bseindia.com/xml-data/corpfiling/AttachHis/shp_{i:03d}.pdf", today) for i in range(60)])
    site = _exchange({f"shp_{i:03d}.pdf": pdf for i in range(60)})
    tracemalloc.start()
    out = await job.run(store, limit=60, fetcher=fetcher(site, budget=70))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert out["read"] == 60 and out["requests"] == 61
    assert peak < 40 * 1024 * 1024, f"the run allocated {peak / 1e6:.1f} MB at its peak"
    async with store.pool.acquire() as conn:
        await _clean(conn)


@pytest.fixture
async def site_app(store):  # noqa: F811
    from finlit.api import create_app
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        yield app


async def _seed_company(conn, sym, dii=(13.0, 13.4)):
    body = json.dumps({"periods": ["Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "comparedWith": None,
                       "series": {"promoters": [51.0, 51.0], "fii": [20.0, 19.6], "dii": list(dii), "public": [16.0, 16.0]},
                       "latest": [{"key": "dii", "label": "Domestic institutions (DII)", "value": dii[1], "change1yPts": None}]})
    await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", sym, f"{sym} Ltd")
    await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'ownership', $2, 'e', now()) "
                       "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", sym, body)


@pytest.mark.integration
async def test_the_route_serves_mutual_funds_apart_from_dii_and_says_when_they_are_missing(site_app, store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MF_HOLDINGS_SERVE", "on")
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed_company(conn, "EXAMPLECO")
        await _seed_company(conn, "NOMFCO")
        for q, v, link in ((date(2026, 6, 30), 7.9, LINKS["EXAMPLECO"].replace(".pdf", "_jun.pdf")), (date(2026, 9, 30), 8.3, LINKS["EXAMPLECO"])):
            await job.put(conn, "EXAMPLECO", q, v, link, date(2026, 10, 15), "mf-holdings reader v1, 2022 format: row sum")
        from finlit.altdata.store import record_family
        await record_family(conn, "shp_mf", "refused", "www.bseindia.com: robots.txt refused (403)")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site_app), base_url="http://test") as c:
        r = await c.get("/api/ownership/mutual-funds/exampleco")
        assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
        d = r.json()
        assert [(q["quarter"], q["periodEnd"], q["value"], q["link"]) for q in d["quarters"]] == \
            [("Sep 2026", "2026-09-30", 8.3, LINKS["EXAMPLECO"]), ("Jun 2026", "2026-06-30", 7.9, LINKS["EXAMPLECO"].replace(".pdf", "_jun.pdf"))]
        assert d["quarters"][0]["filed"] == "2026-10-15" and d["quarters"][0]["readAt"] and d["change"] == {"from": "Jun 2026", "to": "Sep 2026", "pts": 0.4}
        assert d["dii"]["values"] == [13.0, 13.4] and d["dii"]["label"].startswith("Domestic institutions (DII") and "keeps counting them" in d["countedIn"]
        assert d["asOf"].startswith("shareholding pattern for the quarter ended 2026-09-30") and "missing" not in d
        assert (await c.get("/api/ownership/mutual-funds/exampleco", headers={"if-none-match": r.headers["etag"]})).status_code == 304
        m = (await c.get("/api/ownership/mutual-funds/NOMFCO")).json()
        assert m["quarters"] == [] and m["latest"] is None and m["asOf"] is None
        assert m["missing"].startswith("FinLit has not read a mutual fund figure from NOMFCO's shareholding patterns yet: the exchanges refused")
        assert any("must be named DII" in n for n in m["notes"]) and m["dii"]["values"] == [13.0, 13.4]
        assert (await c.get("/api/ownership/mutual-funds/bad symbol!")).status_code == 400
        # the alt-data pages list only their own series: the per-company rows never appear there
        alt = (await c.get("/api/alt-data")).json()
        assert not any(s["key"].startswith("shp_mf") for s in alt["series"]) and "shp_mf" not in alt["families"]
    async with store.pool.acquire() as conn:
        await _clean(conn)


@pytest.mark.integration
async def test_finlit_ai_answers_the_mutual_fund_question_or_says_plainly_it_cannot(site_app, store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MF_HOLDINGS_SERVE", "on")
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _seed_company(conn, "EXAMPLECO")
        await _seed_company(conn, "NOMFCO")
        await job.put(conn, "EXAMPLECO", date(2026, 9, 30), 8.3, LINKS["EXAMPLECO"], date(2026, 10, 15), "checked")
    gw = Gateway(site_app, "test", "127.0.0.1")
    try:
        got = await T.run(gw, "get_shareholding", {"symbol": "EXAMPLECO"})
        none = await T.run(gw, "get_shareholding", {"symbol": "NOMFCO"})
    finally:
        await gw.aclose()
    env = json.loads(got["text"])
    mf = env["data"]["mutualFunds"]
    assert mf["quarters"][0]["value"] == 8.3 and mf["quarters"][0]["link"] == LINKS["EXAMPLECO"] and env["data"]["series"]["dii"] == [13.0, 13.4]
    assert any("For a question about mutual funds answer with mutualFunds" in n for n in env["notes"])
    assert "/api/ownership/mutual-funds/EXAMPLECO" in env["routes"]
    env = json.loads(none["text"])
    assert env["data"]["mutualFunds"]["quarters"] == [] and env["data"]["mutualFunds"]["missing"].startswith("FinLit has not read a mutual fund figure")
    note = next(n for n in env["notes"] if n.startswith("No mutual fund figure is shown for NOMFCO"))
    assert "say this first and plainly" in note and "never as mutual funds" in note
    async with store.pool.acquire() as conn:
        await _clean(conn)


@pytest.mark.integration
async def test_the_screen_route_reads_the_stored_mutual_fund_series(site_app, store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MF_HOLDINGS_SERVE", "on")
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTYIT'")
        for s, mf in (("EXAMPLECO", (7.9, 8.3)), ("SAMPLECO", (6.0, 7.5)), ("NOMFCO", None)):
            await _seed_company(conn, s)
            await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTYIT', $1) ON CONFLICT DO NOTHING", s)
            if mf:
                await job.put(conn, s, date(2026, 6, 30), mf[0], LINKS.get(s, "x") + "?jun", None, "c")
                await job.put(conn, s, date(2026, 9, 30), mf[1], LINKS.get(s, "x"), None, "c")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site_app), base_url="http://test") as c:
        d = (await c.get("/api/ownership/screen", params={"index": "Nifty IT", "from": "Jun 2026", "to": "Sep 2026", "where": "mf>1"})).json()
    assert d["notApplied"] == [] and [m["symbol"] for m in d["matches"]] == ["SAMPLECO"] and d["matches"][0]["mf"] == [6.0, 7.5, 1.5]
    assert d["noData"] == [{"reason": "no mutual fund figure read from this company's shareholding patterns yet", "count": 1, "symbols": ["NOMFCO"]}]
    assert any(n.startswith("Mutual funds: each company's own Mutual Funds line") for n in d["notes"])
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTYIT'")
        await _clean(conn)


@pytest.mark.integration
async def test_with_the_switch_off_the_stored_figures_are_not_yet_checked_and_dii_stays_as_today(site_app, store, monkeypatch):  # noqa: F811
    """The coordinator's rule for #892: the job stores the series from its first run, but nothing reaches members until the first quiet-gap
    run's figures are compared by hand with the filings (env MF_HOLDINGS_SERVE, off unless set)."""
    from finlit.mfholdings import switch
    monkeypatch.delenv("MF_HOLDINGS_SERVE", raising=False)
    assert switch.serving() is False
    for v, want in (("on", True), ("1", True), ("TRUE", True), ("off", False), ("", False), ("no", False)):
        monkeypatch.setenv("MF_HOLDINGS_SERVE", v)
        assert switch.serving() is want, v
    monkeypatch.delenv("MF_HOLDINGS_SERVE", raising=False)
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTYIT'")
        for s in ("EXAMPLECO", "SAMPLECO"):
            await _seed_company(conn, s)
            await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTYIT', $1) ON CONFLICT DO NOTHING", s)
            await job.put(conn, s, date(2026, 6, 30), 6.0, LINKS.get(s, "x") + "?jun", None, "c")
            await job.put(conn, s, date(2026, 9, 30), 7.5, LINKS.get(s, "x"), None, "c")
        assert len(await job.points(conn, "EXAMPLECO")) == 2          # stored, whatever the switch says
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site_app), base_url="http://test") as c:
        d = (await c.get("/api/ownership/mutual-funds/EXAMPLECO")).json()
        sc = (await c.get("/api/ownership/screen", params={"index": "Nifty IT", "from": "Jun 2026", "to": "Sep 2026", "where": "mf>1"})).json()
    assert d["serving"] is False and d["quarters"] == [] and d["latest"] is None and d["change"] is None and d["asOf"] is None
    assert d["missing"] == switch.NOT_CHECKED and "not yet checked" in d["missing"]
    assert d["dii"]["values"] == [13.0, 13.4] and d["dii"]["label"].startswith("Domestic institutions (DII")
    assert len(sc["notApplied"]) == 1 and "not yet checked" in sc["notApplied"][0]["why"]
    assert sc["matches"] and all("mf" not in m and m["dii"][:2] == [13.0, 13.4] for m in sc["matches"])   # DII shown as today, never as mf
    gw = Gateway(site_app, "test", "127.0.0.1")
    try:
        env = json.loads((await T.run(gw, "get_shareholding", {"symbol": "EXAMPLECO"}))["text"])
    finally:
        await gw.aclose()
    assert env["data"]["mutualFunds"]["quarters"] == [] and "not yet checked" in env["data"]["mutualFunds"]["missing"]
    assert env["data"]["series"]["dii"] == [13.0, 13.4]
    assert any(n.startswith("No mutual fund figure is shown for EXAMPLECO") and "never as mutual funds" in n for n in env["notes"])
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code = 'NIFTYIT'")
        await _clean(conn)


# ---------------------------------------------------------------------------- the first-run check by hand, while the switch is off
from test_auth import anon, app, make_admin  # noqa: E402,F401  (fixtures)
from test_integration import ingested  # noqa: E402,F401  (fixture)


@pytest.mark.integration
async def test_administrators_see_every_stored_figure_with_its_filing_while_the_switch_is_off(app, anon, monkeypatch):  # noqa: F811
    import time
    from finlit.auth import crypto
    from finlit.mfholdings import switch
    monkeypatch.delenv("MF_HOLDINGS_SERVE", raising=False)
    st = app.state.store
    async with st.pool.acquire() as conn:
        await _clean(conn)
        await job.put(conn, "EXAMPLECO", date(2026, 9, 30), 8.3, LINKS["EXAMPLECO"], date(2026, 10, 15), "mf-holdings reader v1: row sum")
        await job.put(conn, "SAMPLECO", date(2026, 9, 30), 7.5, "https://www.bseindia.com/xml-data/corpfiling/AttachLive/sample.pdf", None, "c")
    try:
        assert (await anon.get("/api/admin/ownership/mutual-funds/check")).status_code in (401, 403)
        a = await make_admin(app, "mfcheck892@example.com")
        secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
        assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
        r = await a.get("/api/admin/ownership/mutual-funds/check")
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        d = r.json()
        assert d["serving"] is False and d["switch"] == switch.ENV and d["stored"] == 2 and d["shown"] == 2
        ex = next(x for x in d["items"] if x["symbol"] == "EXAMPLECO")
        assert (ex["quarter"], ex["periodEnd"], ex["value"], ex["link"], ex["filed"]) == ("Sep 2026", "2026-09-30", 8.3, LINKS["EXAMPLECO"], "2026-10-15")
        assert "Table III" in d["how"] and "MF_HOLDINGS_SERVE=on" in d["how"]
        assert (await a.get("/api/admin/ownership/mutual-funds/check", params={"limit": 1})).json()["shown"] == 1
        pub = (await anon.get("/api/ownership/mutual-funds/EXAMPLECO")).json()     # members still see nothing while the switch is off
        assert pub["quarters"] == [] and pub["serving"] is False
    finally:
        async with st.pool.acquire() as conn:
            await _clean(conn)
