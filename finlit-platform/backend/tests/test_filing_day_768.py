"""Task #768 (FinLit AI plan C2, filing-day updates): a new results filing, presentation or transcript updates what its company has (its kept pages,
passages and checked article), its industry's "What changed" lines and the search index the same evening, each step's time kept per filing.
Before it, a filing stored at 16:00 IST waited for doc-history (from 21:30) and never reached the Learn docs' What changed at all. No network: the
exchange archive and the model are faked."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Dict

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH, filingday as FD
from finlit.earnings import transcripts as TR
from finlit.jobs import registry as R
from finlit.jobs.registry import build_jobs

IST = timezone(timedelta(hours=5, minutes=30))
BANKS = "A-I-financial-services--banks"
PSB = "A-B-financial-services--banks--private-sector-bank"


# ------------------------------------------------------------------------------------------------ 1. pure parts
def test_the_exchange_stamp_in_an_nse_link_is_the_filing_time():
    t = FD.filed_at("https://nsearchives.nseindia.com/corporate/kavinavora_30102026194557_SE_30102026_IP.pdf", date(2026, 10, 30))
    assert t == datetime(2026, 10, 30, 19, 45, 57, tzinfo=IST).astimezone(timezone.utc)
    assert FD.filed_at("https://nsearchives.nseindia.in/corporate/PHANTOM_17122026004635_Board_Meeting_Outcome.pdf") == \
        datetime(2026, 12, 17, 0, 46, 35, tzinfo=IST).astimezone(timezone.utc)
    assert FD.filed_at("https://www.bseindia.com/xml-data/corpfiling/AttachLive/abc.pdf") is None            # BSE's names carry no time
    assert FD.filed_at("https://nsearchives.nseindia.com/corporate/X_99999999999999_a.pdf") is None            # not a real time
    assert FD.filed_at("https://nsearchives.nseindia.com/corporate/X_30102026194557_a.pdf", date(2026, 12, 1)) is None   # far from the filing date


def test_figures_are_shown_only_for_the_filings_own_quarter():
    m = {"q_period_end": 20260930.0, "q_revenue": 41234.5, "q_sales_yoy": 12.34, "q_net_profit": 4567.0, "q_profit_yoy": -5.0}
    assert FD.figures_for(m, date(2026, 9, 30)) == {"revenue": 41234.5, "revenue_yoy": 12.34, "profit": 4567.0, "profit_yoy": -5.0}
    assert FD.figures_for(m, date(2026, 12, 31)) is None                 # last quarter's figures are never shown as this quarter's
    assert FD.figures_for({"q_period_end": 20260930.0}, date(2026, 9, 30)) is None
    assert FD.figures_for(None, date(2026, 9, 30)) is None


def test_the_quarter_line_describes_with_figures_and_links_and_passes_the_learn_checks():
    rf = {"kind": "Results filing", "filed": date(2026, 10, 18), "link": "https://nsearchives.nseindia.com/corporate/ZZ_18102026171500_R.pdf"}
    ip = {"kind": "Investor presentation", "filed": date(2026, 10, 18), "link": "https://nsearchives.nseindia.com/corporate/ZZ_18102026173000_IP.pdf"}
    figs = {"revenue": 41234.5, "revenue_yoy": 12.34, "profit": 4567.0, "profit_yoy": -5.0}
    html = FD.line_html("ZZBANK", "Zz Bank Ltd", "Q2 FY27", [ip, rf], figs)
    assert html.startswith('<a class="kd-lk2" href="/stocks/ZZBANK">Zz Bank Ltd</a> Q2 FY27: revenue ₹41,234 Cr (up 12.3% on the year), '
                           "net profit ₹4,567 Cr (down 5.0% on the year); filed with the NSE: ")
    assert html.index(">results</a> (18 Oct)") < html.index(">investor presentation</a> (18 Oct)")      # results first, then the deck
    assert rf["link"] in html and ip["link"] in html and html.endswith(".")
    assert FD.line_issues(html) == []
    loss = FD.line_html("ZZ", "Zz", "Q2 FY27", [rf], {"revenue": 12.0, "revenue_yoy": None, "profit": -3.25, "profit_yoy": None})
    assert "revenue ₹12.0 Cr, net loss ₹3.2 Cr; filed" in loss
    wait = FD.line_html("ZZ", "Zz", "Q2 FY27", [rf], None)
    assert "FinLit's figures for the quarter are not in its results data yet; filed with the NSE" in wait     # a blank says why
    only = FD.line_html("ZZ", "Zz", "Q2 FY27", [ip], None)
    assert "not in its results data" not in only and "Q2 FY27: filed with the NSE" in only
    assert FD.line_issues(html.replace("revenue", "a target price of ₹900; revenue")) != []                             # advice words hold a line


def test_the_line_is_read_in_its_visible_text_so_the_filing_stamp_never_decides_it():
    """Task #860: the check "the old figures are not shown" read the line's HTML, and a filing stamped 19:00:46 put "900" in a link's file name."""
    stamp = datetime(2026, 12, 18, 19, 0, 46, tzinfo=IST)                     # the CI run of 18 Dec 2026, 14:30 UTC, used this stamp
    filings = [{"kind": "Investor presentation", "link": _filing("IP", stamp), "filed": stamp.date()},
               {"kind": "Results filing", "link": _filing("R", stamp - timedelta(minutes=5)), "filed": stamp.date()}]
    line = FD.line_html(SYM, "Zz Filing Day Bank Ltd", "Q2 FY27", filings, None)
    assert "900" in line and "190046" in line                                 # the stamp is in the HTML ...
    assert "900" not in visible(line) and "not in its results data yet" in visible(line)   # ... and never in what a reader sees
    shown = FD.line_html(SYM, "Zz Filing Day Bank Ltd", "Q2 FY27", filings, {"revenue": 900.0, "revenue_yoy": None, "profit": None, "profit_yoy": None})
    assert "900" in visible(shown)                                            # a figure in the text is still caught


def test_the_job_starts_only_outside_market_hours_and_the_sector_jobs_hours():
    ok = R.FILING_HOURS.ok
    wed = datetime(2026, 12, 16, tzinfo=IST)
    assert not ok(wed.replace(hour=10)) and not ok(wed.replace(hour=15, minute=29))           # market hours
    assert ok(wed.replace(hour=15, minute=30)) and ok(wed.replace(hour=19)) and ok(wed.replace(hour=23, minute=50))
    assert not ok(wed.replace(hour=4)) and ok(wed.replace(hour=7, minute=30)) and ok(wed.replace(hour=8, minute=45))
    assert ok(datetime(2026, 12, 19, 12, tzinfo=IST))                                          # Saturday daytime
    assert not ok(datetime(2026, 12, 20, 2, tzinfo=IST))                                       # the sector job's weekend night
    assert R.FILING_HOURS.next_start(wed.replace(hour=10, minute=2)) == wed.replace(hour=15, minute=30)
    assert R.FILING_HOURS.next_start(wed.replace(hour=4)) == wed.replace(hour=7, minute=30)


def test_the_job_is_registered_light_with_its_probe_and_hours():
    j = next(x for x in build_jobs({}) if x.name == "filing-day")
    assert j.cls == "light" and j.probe == "filing-day" and j.time_rule is R.FILING_HOURS and j.resumable
    assert "filing-day-updates" in j.argv and float(j.args[j.args.index("--max-minutes") + 1]) < j.max_runtime_min
    from finlit.jobs.probes import build
    assert "filing-day" in build(None)


# ------------------------------------------------------------------------------------------------ 2. with the real database
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401

SYM = "ZZFD768A"


class FakeFetcher:
    def __init__(self, files: Dict[str, bytes], broken: tuple = ()):
        self.files, self.broken, self.requests = files, broken, 0

    async def pdf(self, link: str, cap: Any = None) -> bytes:
        self.requests += 1
        if link in self.broken:
            raise TR.FetchFailed("HTTP 404")
        return self.files[link]

    async def aclose(self) -> None:
        pass


class FakeWriter:
    """The article model: one point quoted from the page it names."""
    def __init__(self):
        self.calls = 0
        self.messages = self

    async def create(self, **kw):
        self.calls += 1
        text = json.dumps({"sections": {"figures": [{"point": "Deposits grew 15.1%.", "page": 2, "quote": "Deposits grew 15.1% year on year"}]}})
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=100, cache_read_input_tokens=0, cache_creation_input_tokens=0))


def visible(html: str) -> str:
    """What a reader sees of a line: its text, without tags or the links inside them (task #860)."""
    return re.sub(r"<[^>]*>", "", html)


def _filing(kind: str, stamp: datetime) -> str:
    return f"https://nsearchives.nseindia.com/corporate/{SYM}_{stamp:%d%m%Y%H%M%S}_{kind}.pdf"


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as conn:
        for t in ("filing_day", "doc_history", "document_pages", "feed_items", "doc_articles"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)     # nosec B608 - fixed table names
        await conn.execute("DELETE FROM doc_change WHERE line_key LIKE $1", f"filing:{SYM}:%")
        await conn.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [FD.META_CURSOR, FD.META_LAST])
        await conn.execute("DELETE FROM company_classification WHERE symbol = $1", SYM)
        await conn.execute("DELETE FROM scores WHERE symbol = $1", SYM)


async def _setup(st: Any, monkeypatch, metrics: Dict[str, Any]) -> None:
    async def uni(conn, n):
        return [SYM]
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    async with st.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, 'Zz Filing Day Bank Ltd') ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", SYM)
        await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, rule_version) "
                           "VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 1)", SYM)
        await conn.execute("INSERT INTO scores (symbol, statement, model, sector, metrics) VALUES ($1, 'consolidated', 'v1', 'Banks', $2::jsonb)",
                           SYM, json.dumps(metrics))
        # the Learn docs are loaded by the migration (Store.migrate); a reload by another test must not have left them out
        assert await conn.fetchval("SELECT count(*) FROM doc WHERE doc_id = ANY($1::text[]) AND status = 'live'", [BANKS, PSB]) == 2


async def _announce(st: Any, items: list) -> None:
    from finlit.feed import save_announcements
    async with st.pool.acquire() as conn:
        await save_announcements(conn, SYM, "Zz Filing Day Bank Ltd", items)


@pg
async def test_a_new_filing_is_read_indexed_written_up_and_reaches_its_industrys_what_changed_the_same_evening(store, monkeypatch):  # noqa: F811
    await _clean(store)
    today = datetime.now(IST).date()
    fy, q = TR.quarter_for_call(today)
    end = TR.quarter_end(fy, q)
    old_end = TR.quarter_end(*TR.recent_quarters(today, 2)[1])          # the quarter before: FinLit's results data has not caught up yet
    await _setup(store, monkeypatch, {"q_period_end": float(old_end.strftime("%Y%m%d")), "q_revenue": 900.0, "q_net_profit": 90.0})
    now = datetime.now(IST)
    rf, ip, bad = _filing("R", now - timedelta(minutes=40)), _filing("IP", now - timedelta(minutes=35)), _filing("X", now - timedelta(minutes=30))
    files = {rf: make_pdf([[f"{SYM} results for the quarter"], ["Deposits grew 15.1% year on year to Rs 2,345 crore. Net profit Rs 456 crore."]]),
             ip: make_pdf([[f"{SYM} investor presentation"], ["Deposits grew 15.1% year on year; CASA ratio 41.2%"]])}
    await _announce(store, [
        {"date": today.isoformat(), "category": "Outcome of Board Meeting", "link": rf,
         "description": f"{SYM} has submitted to the Exchange, the financial results for the period ended {end:%B %d, %Y}."},
        {"date": today.isoformat(), "category": "Investor Presentation", "description": f"{SYM} has informed the Exchange about Investor Presentation", "link": ip},
        {"date": today.isoformat(), "category": "Analysts/Institutional Investor Meet/Con. Call Updates",
         "description": f"{SYM} has informed the Exchange about Transcript", "link": bad},
        {"date": today.isoformat(), "category": "General Updates", "description": "Newspaper publication of the results", "link": _filing("N", now)},
    ])
    assert await FD.has_work(store) is True
    fetcher, writer = FakeFetcher(files, broken=(bad,)), FakeWriter()
    rep = await FD.run(store, fetcher=fetcher, gap_s=0, anthropic_key="k", article_client=writer)
    assert rep["find"]["added"] == 3 and rep["kept"] == 2 and rep["failed"] == 1 and fetcher.requests == 3   # the newspaper notice is not a filing it reads
    async with store.pool.acquire() as conn:
        rows = {r["link"]: dict(r) for r in await conn.fetch("SELECT * FROM filing_day WHERE symbol = $1", SYM)}
        assert rows[bad]["state"] == "failed" and rows[bad]["reason"] == "HTTP 404" and rows[bad]["tries"] == 1
        for link in (rf, ip):
            r = rows[link]
            assert r["state"] == "kept" and r["kept_at"] and r["article_at"] and r["changed_at"]
            assert r["filed_at"] is not None and r["filed_at"] <= r["seen_at"] + timedelta(seconds=1)
            assert r["changed_docs"] == [BANKS, PSB]
            # searchable by keyword at once (the passages are made as the pages are kept), and the night job knows it has read it
            assert await conn.fetchval("SELECT count(*) FROM doc_passages WHERE link = $1", link) >= 1
            assert await conn.fetchval("SELECT state FROM doc_history WHERE link = $1", link) == "kept"
        assert writer.calls == 2 and await conn.fetchval("SELECT count(*) FROM doc_articles WHERE symbol = $1 AND status = 'ok'", SYM) == 2
        lines = await conn.fetch("SELECT doc_id, text_html, held, kind, happened_on FROM doc_change WHERE line_key = $1 ORDER BY doc_id",
                                 f"filing:{SYM}:{fy}Q{q}")
    assert [r["doc_id"] for r in lines] == [PSB, BANKS] and not any(r["held"] for r in lines)
    line = lines[0]["text_html"]
    # the old quarter's figures (revenue 900) are not shown: read in the line's visible text, never in its links, whose file names carry the
    # exchange's stamp (task #860: at 19:00:46 the stamp "..._18122026190046_IP.pdf" holds "900", and the test failed by the clock)
    assert "Zz Filing Day Bank Ltd</a> " + DH.period_label(fy, q) in line and "not in its results data yet" in line and "900" not in visible(line)
    assert rf in line and ip in line and bad not in line and lines[0]["kind"] == "filing" and lines[0]["happened_on"] == today
    # the Industry doc's live What changed block shows it, newest first
    from finlit.learn import api as learn_api
    async with store.pool.acquire() as conn:
        shown = await learn_api._changes(conn, [BANKS], None)
    assert shown[0]["html"] == line
    # the bad file is not asked again at once; nothing new: the probe rests
    assert await FD.has_work(store) is False
    rep2 = await FD.run(store, fetcher=fetcher, gap_s=0)
    assert rep2["todo"] == 0 and rep2["find"]["added"] == 0 and fetcher.requests == 3 and rep2["lines"] == 0

    # FinLit's results data reaches the quarter: the probe wakes and the line is written again with the figures, still one line per doc
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE scores SET metrics = $2::jsonb, updated_at = now() + interval '1 second' WHERE symbol = $1", SYM,
                           json.dumps({"q_period_end": float(end.strftime("%Y%m%d")), "q_revenue": 2345.0, "q_sales_yoy": 15.1,
                                       "q_net_profit": 456.0, "q_profit_yoy": 8.0}))
    assert await FD.has_work(store) is True
    rep3 = await FD.run(store, fetcher=fetcher, gap_s=0)
    assert rep3["lines"] == 1
    async with store.pool.acquire() as conn:
        lines = await conn.fetch("SELECT text_html FROM doc_change WHERE line_key = $1", f"filing:{SYM}:{fy}Q{q}")
        assert await conn.fetchval("SELECT bool_and(figures) FROM filing_day WHERE symbol = $1 AND kind = 'Results filing' AND state = 'kept'", SYM)
    assert len(lines) == 2 and "revenue ₹2,345 Cr (up 15.1% on the year), net profit ₹456 Cr (up 8.0% on the year)" in lines[0]["text_html"]

    # the Learn loader writing the pack's docs again leaves the filing lines in place
    from finlit.learn import loader
    await loader.sync(store.pool, force=True)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM doc_change WHERE line_key = $1", f"filing:{SYM}:{fy}Q{q}") == 2

    # measured, public: each step's minutes from the exchange's stamp and from FinLit storing the filing
    FD._status_cache.clear()
    st = await FD.status(store)
    assert st["filings"] == 3 and st["byKind"]["Results filing"] == {"kept": 1}
    for step in ("kept", "article", "changed"):
        assert st["steps"][step]["fromFinLitFeed"]["n"] == 2 and st["steps"][step]["fromFinLitFeed"]["withinHour"] == 2
        assert st["steps"][step]["fromExchangeStamp"]["n"] == 2 and st["steps"][step]["fromExchangeStamp"]["medianMin"] < 60
    assert st["lastRun"]["at"] and "text" not in json.dumps(st).lower().replace("text_html", "")
    await _clean(store)


@pg
async def test_a_later_transcript_joins_the_same_quarter_line_and_moves_its_date(store, monkeypatch):  # noqa: F811
    await _clean(store)
    today = datetime.now(IST).date()
    fy, q = TR.quarter_for_call(today - timedelta(days=2))              # the deck's quarter, two days ago; the transcript names it (on the first two days
    of = f" for the quarter ended {TR.quarter_end(fy, q):%B %d, %Y}"      # of a quarter one without a name is about the quarter that has just ended)
    await _setup(store, monkeypatch, {})
    now = datetime.now(IST)
    ip, tr = _filing("IP", now - timedelta(days=2)), _filing("TR", now - timedelta(minutes=5))
    files = {ip: make_pdf([["Investor presentation"], ["CASA ratio 41.2%"]]), tr: make_pdf([["Earnings call transcript"], ["CFO: margins held at 3.9%"]])}
    await _announce(store, [{"date": (today - timedelta(days=2)).isoformat(), "category": "Investor Presentation",
                             "description": f"{SYM} has informed the Exchange about Investor Presentation", "link": ip}])
    await FD.run(store, fetcher=FakeFetcher(files), gap_s=0)
    async with store.pool.acquire() as conn:
        first = await conn.fetchrow("SELECT happened_on, text_html FROM doc_change WHERE doc_id = $1 AND line_key = $2", BANKS, f"filing:{SYM}:{fy}Q{q}")
    assert first["happened_on"] == today - timedelta(days=2) and "call transcript" not in first["text_html"]
    await _announce(store, [{"date": today.isoformat(), "category": "Analysts/Institutional Investor Meet/Con. Call Updates",
                             "description": f"{SYM} has informed the Exchange about Transcript{of}", "link": tr}])
    rep = await FD.run(store, fetcher=FakeFetcher(files), gap_s=0)
    assert rep["kept"] == 1 and rep["lines"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT happened_on, text_html FROM doc_change WHERE doc_id = $1 AND line_key LIKE $2", BANKS, f"filing:{SYM}:%")
    assert len(rows) == 1 and rows[0]["happened_on"] == today and ">call transcript</a>" in rows[0]["text_html"]
    await _clean(store)


@pg
async def test_the_article_writer_can_be_limited_to_the_evenings_filings(store):  # noqa: F811
    from finlit.ask import articles, docstore
    await _clean(store)
    try:
        for k in ("a", "b"):
            assert await docstore.put_pages(store, f"https://test768/{k}", SYM, "Investor presentation", "deck", date.today(),
                                            ["Cover", "Deposits grew 15.1% year on year"])
        w = FakeWriter()
        res = await articles.run(store, "k", limit=10, links=["https://test768/b"], client=w)
        assert res["written"] == 1 and w.calls == 1
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT array_agg(link) FROM doc_articles WHERE symbol = $1", SYM) == ["https://test768/b"]
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test768/%'")
        await _clean(store)
