"""Task #560 (6 Dec 2026): FinLit AI's filing history. FinLit AI read only each company's newest results filing, presentation and transcript, so the
6 Dec head-to-head's Q7 (JLR guidance against the actual over four quarters), S2 (HDFC Bank's margin over six quarters) and S3 (four life insurers)
failed. Now the doc-history job keeps 8 quarters of results filings, presentations and transcripts, plus annual reports and investor-day decks, of the
500 largest companies, and FinLit AI lists and searches them by company and period. No network: the exchange and the model are faked."""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS
from typing import Any, Dict, List

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH
from finlit.ask import filings as F, pages as P, service, tools as T
from finlit.earnings import transcripts as TR
from finlit.jobs import registry as R
from finlit.mcp.gateway import ToolError

TODAY = date(2026, 12, 6)
IST = timezone(timedelta(hours=5, minutes=30))


# ------------------------------------------------------------------------------------------------ 1. what a filing is, and its period
@pytest.mark.parametrize("cat,title,link,kind", [
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "HDFC Bank Limited has informed the Exchange about Transcript", "https://x/a.pdf", "Call transcript"),
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "HDFC Bank Limited has informed the Exchange about Presentation", "https://x/b.pdf", "Investor presentation"),
    ("Investor Presentation", "Tata Motors Passenger Vehicles Limited has informed the Exchange about Investor Presentation", "https://x/c.pdf", "Investor presentation"),
    ("Investor Presentation", "Presentation for the Investor Day 2026", "https://x/d.pdf", "Investor day"),
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "Presentation made at the Analyst Meet", "https://x/e.pdf", "Investor day"),
    ("Outcome of Board Meeting", "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.", "https://x/f.pdf", "Results filing"),
    ("Annual Report", "Annual Report for the financial year 2025-26", "https://x/g.pdf", "Annual report"),
])
def test_each_kind_of_filing_is_known(cat, title, link, kind):
    assert DH.kind_of(cat, title, link) == kind


@pytest.mark.parametrize("cat,title,link", [
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "HDFC Bank Limited has informed the Exchange about Schedule of meet", "https://x/a.pdf"),
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "The transcript will be made available on the website", "https://x/a.pdf"),
    ("Outcome of Board Meeting", "Outcome of the board meeting: approved raising of funds by NCDs", "https://x/a.pdf"),
    ("Annual Report", "Intimation of dispatch of the Annual Report and notice of AGM", "https://x/a.pdf"),
    ("Analysts/Institutional Investor Meet/Con. Call Updates", "Transcript", "http://x/a.pdf"),          # not https
    ("General Updates", "Newspaper publication", "https://x/a.pdf"),
])
def test_what_is_not_a_history_document_is_left_out(cat, title, link):
    assert DH.kind_of(cat, title, link) is None


def test_each_filing_gets_the_quarter_it_is_about():
    assert DH.period_of("Results filing", "financial results for the period ended September 30, 2026", date(2026, 10, 17)) == (2027, 2)
    assert DH.period_of("Call transcript", "Transcript", date(2026, 10, 23)) == (2027, 2)              # by date: the quarter that ended before
    assert DH.period_of("Investor presentation", "Q4 FY26 earnings presentation", date(2026, 5, 6)) == (2026, 4)
    assert DH.period_of("Investor presentation", "Q2 FY24 presentation", date(2026, 5, 6)) == (2026, 4)   # a title far from its date is not trusted
    assert DH.period_of("Annual report", "Annual Report", date(2026, 7, 20)) == (2026, 0)
    assert DH.period_of("Annual report", "Annual Report 2025-26", date(2026, 8, 1)) == (2026, 0)
    assert DH.period_label(2027, 2) == "Q2 FY27" and DH.period_label(2026, 0) == "FY26"


def test_the_history_is_the_last_8_quarters_and_two_annual_reports():
    qs, years = DH.wanted(TODAY)
    assert [DH.period_label(*q) for q in qs] == ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26", "Q2 FY26", "Q1 FY26", "Q4 FY25", "Q3 FY25"]
    assert years == [2026, 2025]
    assert DH.candidate("ZZ", "Investor Presentation", "Investor Presentation", "https://x/1.pdf", date(2024, 11, 10), "feed", TODAY) is None   # Q2 FY25: 9th
    assert DH.candidate("ZZ", "Investor Presentation", "Investor Presentation", "https://x/1.pdf", date(2025, 2, 10), "feed", TODAY)["quarter"] == 3
    assert DH.candidate("ZZ", "Annual Report", "Annual Report", "https://x/1.pdf", date(2024, 8, 1), "feed", TODAY) is None   # FY24: a third report


def test_a_filing_of_a_quarters_first_two_days_is_kept_though_its_quarter_is_not_in_the_eight_yet():
    """1 Jan 2027: a deck filed today is dated to Q3 FY27 (ended yesterday), which `wanted` holds from 3 January only. It was dropped, and the feed is read once."""
    for d in (1, 2, 3):
        got = DH.candidate("ZZ", "Investor Presentation", "Investor Presentation", "https://x/1.pdf", date(2027, 1, d), "feed", date(2027, 1, d))
        assert got and (got["fy"], got["quarter"]) == (2027, 3), d
    assert DH.wanted(date(2027, 1, 1))[0][0] == (2027, 2) and DH.wanted(date(2027, 1, 3))[0][0] == (2027, 3)       # the eight themselves are unchanged


def test_the_providers_weekly_announcements_and_transcripts_are_read_for_the_companies_asked_only():
    week = [{"stock_symbol": "HDFCLIFE", "nse_code": "HDFCLIFE", "category": "Investor Presentation", "description": "HDFC Life has informed the Exchange about Investor Presentation",
             "announcement_date": "2026-07-15 18:01:00", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/HDFCLIFE_15072026_IP.pdf"},
            {"stock_symbol": "ICICILIFE", "nse_code": "ICICILIFE", "category": "Outcome of Board Meeting",
             "description": "ICICI Life Insurance has submitted to the Exchange, the financial results for the period ended June 30, 2026.",
             "announcement_date": "2026-07-14 17:00:00", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/ICICILIFE_14072026_R.pdf"},
            {"stock_symbol": "OTHERCO", "nse_code": "OTHERCO", "category": "Investor Presentation", "description": "Investor Presentation",
             "announcement_date": "2026-07-15 18:01:00", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/OTHER.pdf"},
            {"stock_symbol": "HDFCLIFE", "nse_code": "HDFCLIFE", "category": "Trading Window", "description": "Closure of trading window",
             "announcement_date": "2026-07-01 10:00:00", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/TW.pdf"}]
    rows = DH.from_provider(week, {"HDFCLIFE", "ICICILIFE"}, TODAY)
    assert sorted((r["symbol"], r["kind"], DH.period_label(r["fy"], r["quarter"])) for r in rows) == [
        ("HDFCLIFE", "Investor presentation", "Q1 FY27"), ("ICICILIFE", "Results filing", "Q1 FY27")]
    calls = DH.from_provider({"data": [{"symbol": "SBILIFE", "date": "2026-07-28", "transcript_link": "https://nsearchives.nseindia.com/corporate/SBILIFE_T.pdf"}]},
                             {"SBILIFE"}, TODAY, "/investor-call-transcripts")
    assert [(r["symbol"], r["kind"], r["source"]) for r in calls] == [("SBILIFE", "Call transcript", "provider-transcripts")]


# ------------------------------------------------------------------------------------------------ 2. the job: gentle, off-peak, last, never in the way
def test_the_job_is_the_last_bulk_job_off_peak_and_resumable():
    jobs = {j.name: j for j in R.build_jobs({})}
    j = jobs["doc-history"]
    assert j.cls == "bulk" and j.resumable and j.probe == "doc-history" and j.time_rule is R.DOC_HOURS
    assert R.limit_policy(j) == "resume"
    assert all(o.priority < j.priority for o in jobs.values() if o.cls == "bulk" and o.name not in ("doc-history", "sectors"))
    assert j.args[:1] == ("refresh-doc-history",)
    rule = j.time_rule
    assert rule.ok(datetime(2026, 12, 7, 22, 0, tzinfo=IST)) and rule.ok(datetime(2026, 12, 8, 7, 59, tzinfo=IST))     # a weekday night
    assert not rule.ok(datetime(2026, 12, 7, 12, 0, tzinfo=IST)) and not rule.ok(datetime(2026, 12, 7, 9, 15, tzinfo=IST))   # market hours
    assert rule.ok(datetime(2026, 12, 6, 12, 0, tzinfo=IST))                                                                 # Saturday
    assert rule.next_start(datetime(2026, 12, 7, 12, 0, tzinfo=IST)) == datetime(2026, 12, 7, 21, 30, tzinfo=IST)


def test_the_probe_and_the_command_are_wired():
    from finlit import worker
    from finlit.jobs import probes
    assert "doc-history" in probes.build(NS(pool=None, redis=None))
    p = worker.build_parser() if hasattr(worker, "build_parser") else None
    if p is not None:
        assert p.parse_args(["refresh-doc-history", "--max-minutes", "25", "--limit", "300"]).limit == 300


# ------------------------------------------------------------------------------------------------ 3. FinLit AI: the tool and the questions over several quarters
def test_the_filing_history_tool_is_offered_beside_the_document_reader():
    names = [t["name"] for t in T.definitions()]
    assert "search_company_filings" in names and "search_company_filings" in T.BY_NAME
    assert T.label("search_company_filings", {"symbol": "TMPV"}) == "Reading the filing history (TMPV)"
    assert P.page_links([("search_company_filings", {"symbol": "TMPV"})]) == [{"to": "/documents", "label": "Annual reports & presentations"}]
    assert "search_company_filings" in service.SYSTEM


@pytest.mark.parametrize("q,n", [
    ("Tata Motors JLR EBIT margin guidance vs actual for each of the last 4 quarters", 4),
    ("HDFC Bank net interest margin bridge over the last six quarters", 6),
    ("How has Infosys's deal wins moved over the last 2 years?", 8),
    ("JLR guidance versus actual", 4),
    ("Compare HDFC Life's VNB margin in FY25 and FY26", 8),
    ("NIM quarter on quarter for HDFC Bank", 4),
    ("What is HDFC Bank's NIM?", 0),
    ("Reliance Q2 FY27 results", 0),
])
def test_a_question_over_several_quarters_reads_the_history_first(q, n):
    assert service.quarters_asked(q) == n


def test_the_page_that_answers_is_found_and_the_company_name_on_every_page_does_not_decide_it():
    pages = ["Tata Motors Q2 FY27 investor presentation", "Tata Motors JLR revenue 6.2 billion pounds",
             "Tata Motors JLR EBIT margin 8.5%; FY27 EBIT margin guidance cut to 2-3% from about 4%", "Tata Motors domestic PV volumes"]
    i, score, words = F.best_page(pages, "Tata Motors EBIT margin guidance")
    assert i == 2 and score > 0
    assert F.best_page(pages, "Tata Motors") is None                # only words on every page: no page is picked by them


# ------------------------------------------------------------------------------------------------ 4. with the real database: index, read, keep, search
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401

SYMS = ["ZZH560A", "ZZH560B"]


class FakeFetcher:
    def __init__(self, files: Dict[str, bytes], broken: tuple = (), nse: Any = None, refuse: Any = None):
        self.files, self.broken, self.nse, self.requests, self.asked = files, broken, nse, 0, []
        self.refuse = refuse or {}            # link (or host) -> the refusal it raises

    async def pdf(self, link: str, cap: Any = None) -> bytes:
        self.requests += 1
        self.asked.append(link)
        if link in self.broken:
            raise TR.FetchFailed("HTTP 404")
        why = self.refuse.get(link) or self.refuse.get(link.split("/")[2])
        if why:
            raise TR.Blocked(why)
        return self.files[link]

    async def nse_announcements(self, symbol: str, since: date, until: date) -> List[dict]:
        self.requests += 1
        if isinstance(self.nse, Exception):
            raise self.nse
        return self.nse or []

    async def aclose(self) -> None:
        pass


def _quarters(today: date) -> List[date]:
    """A filing day inside each of the 8 quarters' filing months, newest first, never after today."""
    return [min(TR.quarter_end(fy, q) + timedelta(days=20), today) for fy, q in TR.recent_quarters(today, 8)]


async def _clean(store_: Any) -> None:
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_history WHERE symbol = ANY($1::text[])", SYMS)
        await conn.execute("DELETE FROM document_pages WHERE symbol = ANY($1::text[])", SYMS)
        await conn.execute("DELETE FROM feed_items WHERE symbol = ANY($1::text[])", SYMS)
        await conn.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [DH.META_LAST, DH.META_CURSOR])
        await conn.execute("DELETE FROM finedge_raw WHERE req_key LIKE 'zz560%'")
        await conn.execute("DELETE FROM job_state WHERE job = 'zz-560-job'")


def _deck(sym: str, q: str, margin: str) -> bytes:
    return make_pdf([[f"{sym} investor presentation {q}"], [f"{sym} highlights {q}: revenue up"], [f"{sym} EBIT margin {margin}; EBIT margin guidance for FY27 about 4%"]])


@pg
async def test_the_job_finds_reads_and_keeps_8_quarters_and_the_ai_searches_them(store, monkeypatch):  # noqa: F811
    from finlit.feed import save_announcements
    await _clean(store)
    today = date.today()
    days = _quarters(today)
    a, b = SYMS

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    files: Dict[str, bytes] = {}
    ann = []
    for k, d in enumerate(days[:4]):               # four quarters in the stored feed: a deck, a results filing and a call each
        lbl = DH.period_label(*TR.recent_quarters(today, 8)[k])
        for kind, cat, desc in (("ip", "Investor Presentation", f"{a} has informed the Exchange about Investor Presentation"),
                                ("rf", "Outcome of Board Meeting", f"{a} has submitted to the Exchange, the financial results for the quarter"),
                                ("tr", "Analysts/Institutional Investor Meet/Con. Call Updates", f"{a} has informed the Exchange about Transcript")):
            link = f"https://nsearchives.nseindia.com/corporate/{a}_{kind}_{k}.pdf"
            ann.append({"date": d.isoformat(), "category": cat, "description": desc, "link": link})
            files[link] = _deck(a, lbl, f"{8 - k}.5%") if kind != "tr" else make_pdf(
                [[f"{a} earnings call {lbl}"], [f"CFO: our EBIT margin was {8 - k}.5% and our guidance stays about 4% for the year"]])
    ann.append({"date": days[0].isoformat(), "category": "Analysts/Institutional Investor Meet/Con. Call Updates",
                "description": f"{a} has informed the Exchange about Schedule of meet", "link": "https://nsearchives.nseindia.com/corporate/meet.pdf"})
    broken = f"https://nsearchives.nseindia.com/corporate/{a}_rf_3.pdf"
    letter = f"https://nsearchives.nseindia.com/corporate/{a}_ip_2.pdf"
    files[letter] = make_pdf([["To the Listing Department, National Stock Exchange. Dear Sir, pursuant to Regulation 30 please find enclosed the "
                               "presentation. Kindly take the same on record. Yours faithfully, Company Secretary"]])
    # the provider's stored weekly copy: an older quarter's deck (the 6th) and another company's investor-day deck
    old = f"https://nsearchives.nseindia.com/corporate/{a}_ip_old.pdf"
    iday = f"https://nsearchives.nseindia.com/corporate/{b}_iday.pdf"
    files[old] = _deck(a, DH.period_label(*TR.recent_quarters(today, 8)[5]), "3.5%")
    files[iday] = make_pdf([[f"{b} Investor Day"], [f"{b} EBIT margin ambition 10% by FY30"]])
    week = [{"stock_symbol": a, "nse_code": a, "category": "Investor Presentation", "description": f"{a} has informed the Exchange about Investor Presentation",
             "announcement_date": f"{days[5].isoformat()} 18:00:00", "pdf_file_link": old},
            {"stock_symbol": b, "nse_code": b, "category": "Investor Presentation", "description": "Presentation for the Investor Day",
             "announcement_date": f"{days[1].isoformat()} 11:00:00", "pdf_file_link": iday},
            {"stock_symbol": "ZZNOTASKED", "nse_code": "ZZNOTASKED", "category": "Investor Presentation", "description": "Investor Presentation",
             "announcement_date": f"{days[1].isoformat()} 11:00:00", "pdf_file_link": "https://nsearchives.nseindia.com/corporate/no.pdf"}]
    body = json.dumps(week).encode()
    try:
        async with store.pool.acquire() as conn:
            await save_announcements(conn, a, "Zz History A Ltd", ann)
            await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, http_status, bytes, sha256, body_gz, rows) "
                               "VALUES ('zz560-week', 'corp-announcements:market', '/corp-announcements', '{}'::jsonb, 200, $1, $2, $3, 3)",
                               len(body), hashlib.sha256(body).hexdigest(), gzip.compress(body))
        assert await DH.has_work(store) is True                       # never ran
        f = FakeFetcher(files, broken=(broken,))
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert rep["index"]["added"] == 14 and rep["stoppedBecause"] is None, rep
        async with store.pool.acquire() as conn:
            rows = {r["link"]: dict(r) for r in await conn.fetch("SELECT * FROM doc_history WHERE symbol = ANY($1::text[])", SYMS)}
            kept = {r["link"]: r["kind"] for r in await conn.fetch("SELECT link, kind FROM document_pages WHERE symbol = ANY($1::text[])", SYMS)}
        assert "https://nsearchives.nseindia.com/corporate/meet.pdf" not in rows and "https://nsearchives.nseindia.com/corporate/no.pdf" not in rows
        assert rows[broken]["state"] == "failed" and "404" in rows[broken]["reason"] and rows[broken]["attempts"] == 1
        assert rows[letter]["state"] == "letter"
        assert rows[iday]["kind"] == "Investor day" and kept[iday] == "Investor presentation"
        assert rows[old]["state"] == "kept" and (rows[old]["fy"], rows[old]["quarter"]) == TR.recent_quarters(today, 8)[5]
        assert sum(1 for r in rows.values() if r["state"] == "kept") == 12
        assert rep["kept"] == 12 and rep["failed"] == 1 and rep["letters"] == 1
        # every quarter of a kind stays: four transcripts of one company are kept side by side
        assert sum(1 for l, k in kept.items() if k == "Call transcript" and a in l) == 4
        # the failed file waits 3 days, so nothing is left to do now
        assert await DH.has_work(store) is False

        # FinLit AI: one call lists the quarters and finds the page of each document that answers
        gw = NS(app=NS(state=NS(store=store)))
        out = await F.search_company_filings(gw, {"symbol": a, "query": "EBIT margin guidance", "quarters": 6, "max_chars": 7000})
        d = out.data
        assert d["periods"] == [DH.period_label(*x) for x in TR.recent_quarters(today, 6)]
        assert d["byQuarter"][0]["results"]["filed"] == days[0].isoformat() and "state" not in d["byQuarter"][0]["results"]
        assert d["byQuarter"][3]["results"]["state"].startswith("could not be read")
        assert f"{d['periods'][4]} results filing" in d["notHeld"]
        found = {(m["period"], m["document"]) for m in d["matches"]}
        assert (d["periods"][0], "Call transcript") in found and (d["periods"][5], "Investor presentation") in found
        m0 = next(m for m in d["matches"] if m["period"] == d["periods"][0] and m["document"] == "Investor presentation")
        assert m0["page"] == 3 and "8.5%" in m0["text"] and m0["link"].endswith(f"{a}_ip_0.pdf")
        assert sum(len(m["text"]) for m in d["matches"]) <= 7000
        res = await T.run(gw, "search_company_filings", {"symbol": a, "query": "EBIT margin guidance", "quarters": 8})
        assert not res["error"] and len(res["text"]) <= T.RESULT_CAP + 500

        # read_company_document with an older period now reads that quarter's document from the history
        async def down(*x, **k):
            raise ToolError("down")
        gw2 = NS(app=NS(state=NS(store=store)), json=down)
        r = await P.read_company_document(gw2, {"symbol": a, "document": "investor_presentation", "question": "EBIT margin",
                                                "period": d["periods"][5]})
        assert r.data["link"] == old and r.data["read"] == "kept" and any("3.5%" in t["text"] for t in r.data["text"])

        # the status page's counts
        st = await DH.status(store)
        assert st["universe"] == 2 and st["companiesWithHistory"] == 2 and st["states"]["kept"] == 12 and st["pending"] == 0
        q0 = st["byQuarter"][0]
        assert q0["period"] == d["periods"][0] and q0["Results filing"] == 1 and q0["Call transcript"] == 1
        assert st["failedReasons"][0]["n"] == 1 and st["lastRun"]["kept"] == 12

        # the same counts over HTTP, as the public page serves them (live on 7 Dec the route asked for a "request" query field: a 422)
        import httpx
        from fastapi import FastAPI
        app = FastAPI()
        app.state.store = store
        app.include_router(DH.router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            res = await c.get("/api/jobs/doc-history")
        assert res.status_code == 200 and res.json()["states"]["kept"] == 12 and res.json()["universe"] == 2
    finally:
        DH._status_cache.clear()
        await _clean(store)


@pg
async def test_a_run_steps_aside_at_once_when_a_late_job_waits_for_it(store, monkeypatch):  # noqa: F811
    # 12 Dec 2026: at once only for a job that is late (or near its promise, or in its deadline hours); a job with time to spare waits for the
    # run's share (tests/test_doc_history_share_560.py)
    import dataclasses
    await _clean(store)

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "_registry", lambda: {"zz-560-job": dataclasses.replace(R.by_name({})["news-sentiment"], name="zz-560-job")})
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES "
                               "('https://nsearchives.nseindia.com/corporate/zz560w.pdf', $1, 'Call transcript', 'Transcript', current_date - 5, 2027, 2, 'feed')", SYMS[0])
            await conn.execute("INSERT INTO job_state (job, first_seen_at, last_success_at, state, state_reason) VALUES ('zz-560-job', now() - interval '9 days', "
                               "now() - interval '40 hours', 'waiting', 'waiting for doc-history (bulk jobs run one at a time)')")
        f = FakeFetcher({})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and "zz-560-job was waiting, late by" in rep["stoppedBecause"]
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT state FROM doc_history WHERE link = 'https://nsearchives.nseindia.com/corporate/zz560w.pdf'") == "pending"
    finally:
        await _clean(store)


@pg
async def test_a_full_disk_stops_new_downloads_and_the_probe_waits(store, monkeypatch):  # noqa: F811
    await _clean(store)

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 86.0)
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES "
                               "('https://nsearchives.nseindia.com/corporate/zz560d.pdf', $1, 'Call transcript', 'Transcript', current_date - 5, 2027, 2, 'feed')", SYMS[0])
        f = FakeFetcher({})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and rep["stoppedBecause"].startswith("the disk is 86% full")
        assert await DH.has_work(store) is False              # nothing it can do until the disk has room: the probe does not restart it
    finally:
        await _clean(store)


@pg
async def test_older_quarters_are_asked_of_nse_and_a_refusal_is_kept_with_its_reason(store):  # noqa: F811
    await _clean(store)
    today = date.today()
    d6 = _quarters(today)[6]
    try:
        cur: Dict[str, Any] = {}
        rep: Dict[str, Any] = {}
        items = [{"symbol": SYMS[0], "desc": "Investor Presentation", "attchmntText": f"{SYMS[0]} has informed the Exchange about Investor Presentation",
                  "attchmntFile": "https://nsearchives.nseindia.com/corporate/zz560nse.pdf", "an_dt": d6.strftime("%d-%b-%Y 17:00:00")}]
        await DH.nse_older(store, FakeFetcher({}, nse=items), SYMS, today, cur, rep)
        assert rep["nseAdded"] == 1 and rep["nseAsked"] == 2 and cur["nse"][SYMS[0]] == today.isoformat()
        rep2: Dict[str, Any] = {}
        await DH.nse_older(store, FakeFetcher({}, nse=TR.Blocked("www.nseindia.com refused the request (403)")), SYMS, today + timedelta(days=8), cur, rep2)
        assert "403" in rep2["nseRefused"] and rep2["nseAsked"] == 1 and cur["nseState"]["refused"]
        # a company asked less than a week ago is not asked again
        rep3: Dict[str, Any] = {}
        await DH.nse_older(store, FakeFetcher({}, nse=[]), SYMS, today + timedelta(days=9), cur, rep3)
        assert rep3["nseAsked"] == 1          # the first company was asked yesterday; only the second
    finally:
        await _clean(store)


@pg
async def test_a_period_holds_at_most_two_filings_of_a_kind_the_newest(store):  # noqa: F811
    await _clean(store)
    today = date.today()
    d0 = _quarters(today)[0]
    fy, q = TR.recent_quarters(today, 1)[0]
    rows = [{"link": f"https://x/zz560cap{i}.pdf", "symbol": SYMS[0], "kind": "Results filing", "title": "results", "filed": d0 - timedelta(days=i),
             "fy": fy, "quarter": q, "source": "feed"} for i in range(3)]
    try:
        async with store.pool.acquire() as conn:
            assert await DH.save_rows(conn, rows) == 2
            got = sorted(r["link"] for r in await conn.fetch("SELECT link FROM doc_history WHERE symbol = $1", SYMS[0]))
        assert got == ["https://x/zz560cap0.pdf", "https://x/zz560cap1.pdf"]
    finally:
        await _clean(store)


@pg
async def test_a_refusal_leaves_only_that_host_or_that_file_and_the_run_reads_on(store, monkeypatch):  # noqa: F811
    """Live 7 Dec 2026: NSE's archive refused robots.txt once and the first run ended after one file. robots.txt refused leaves that host for the
    run (its files stay pending, not blamed); a refused file is failed (asked again in 3 days) and the next file of the host is still asked."""
    await _clean(store)

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    nse = [f"https://nsearchives.nseindia.com/corporate/zz560r{k}.pdf" for k in range(3)]
    bse = [f"https://www.bseindia.com/xml-data/corpfiling/AttachLive/zz560r{k}.pdf" for k in range(2)]
    try:
        async with store.pool.acquire() as conn:
            for k, link in enumerate(nse + bse):
                await conn.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES "
                                   "($1, $2, 'Call transcript', 'Transcript', current_date - $3::int, 2027, 2, 'feed')", link, SYMS[k % 2], 5 + k)
        files = {link: make_pdf([["Earnings call"], ["CFO: margin 9%"]]) for link in nse + bse}
        f = FakeFetcher(files, refuse={"nsearchives.nseindia.com": "robots.txt refused (403)"})
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert rep["kept"] == 2 and list(rep["hostsLeft"]) == ["nsearchives.nseindia.com"] and rep["stoppedBecause"] is None
        async with store.pool.acquire() as conn:
            states = {r["link"]: r["state"] for r in await conn.fetch("SELECT link, state FROM doc_history WHERE symbol = ANY($1::text[])", SYMS)}
        assert all(states[x] == "pending" for x in nse) and all(states[x] == "kept" for x in bse)     # NSE's files are not blamed

        f2 = FakeFetcher(files, refuse={nse[0]: "nsearchives.nseindia.com refused the request (403)"})   # one file refused, the next ones read
        rep2 = await DH.run(store, fetcher=f2, max_minutes=5, gap_s=0)
        assert rep2["refused"] == 1 and rep2["kept"] == 2 and not rep2.get("hostsLeft")
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT state FROM doc_history WHERE link = $1", nse[0]) == "failed"
            assert await conn.fetchval("SELECT count(*) FROM doc_history WHERE link = ANY($1::text[]) AND state = 'kept'", nse[1:]) == 2

        f3 = FakeFetcher(files, refuse={"nsearchives.nseindia.com": "robots.txt refused (403)"})       # only NSE left, and it refuses: said so
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE doc_history SET state = 'pending', attempts = 0 WHERE link = ANY($1::text[])", nse)
        rep3 = await DH.run(store, fetcher=f3, max_minutes=5, gap_s=0)
        assert rep3["stoppedBecause"].startswith("every archive host refused this run")
    finally:
        DH._status_cache.clear()
        await _clean(store)


def test_the_disk_stop_follows_the_alert_and_lets_the_backfill_run_at_84(monkeypatch):
    """Task #560, 11 Dec 2026: the server sat at 82% after its own clean-up, so a stop at 78% held the backfill for good. The disk ladder of the same
    day (jobs/resources.py): the founder is alerted at 82% first, the writers stop at 85%; at 84% new downloads go on, at 85% they stop."""
    from finlit.jobs.freshness import DISK_ALERT_PCT
    assert DISK_ALERT_PCT < DH.DISK_STOP_PERCENT == 85.0
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 84.0)
    assert DH.disk_full() is None
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 85.0)
    assert DH.disk_full() == "the disk is 85% full (new downloads stop at 85%)"
