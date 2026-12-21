"""Task #663 (search pipeline S3): a company page names the company's next results date when FinLit's results calendar has one: the earliest board
meeting for results, today or later (India time), from the rows the `refresh-calendars` job stores (docs/RESULTS-REFRESH.md). Left out when none is
announced, never guessed. Every company and figure here is made up."""
import json
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo
from finlit.calendars import SOURCE_RESULTS
from finlit.web import mount_frontend
from test_seo import BASE, INDEX
from test_seo_company import GROUP, sections, visible

def today() -> date:
    """India's date now, read inside each test (task #864): a constant fixed when the module loads is a day behind once the run crosses
    00:00 IST, while the page reads the date at request time."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def page(next_results=None):
    f = seo.company_facts(sections())
    if next_results:
        f["nextResults"] = next_results
    return seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, GROUP)


def test_the_next_results_date_is_said_with_its_source_and_asked_as_a_question():
    r = page("2027-01-20")
    text = visible(r.body)
    assert "Example Industries has announced a board meeting for its next results on 20 Jan 2027, as listed in FinLit's results calendar" in text
    assert '<a href="/results">results calendar</a>.</p>' in r.body
    qs = [q.replace("&#x27;", "'") for q in re.findall(r"<h3>(.*?)</h3>", r.body)]
    assert qs[-2:] == ["When are Example Industries' next results?", "How much of Example Industries do its promoters own?"]
    links = re.findall(r'<a href="([^"]+)"', r.body)
    assert links.count("/results") == 1                                       # once on the page: the shared block does not repeat it


def test_without_an_announced_date_nothing_is_said():
    r = page()
    assert "board meeting" not in r.body and "next results" not in r.body


@pytest.fixture
def site(tmp_path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    seen = {}

    class C:
        async def fetchrow(self, q, sym):
            return {"name": "Example Industries Ltd", "sector": "Industrials", "has_consolidated": True} if sym == "EXIND" else None

        async def fetch(self, q, *a):
            assert "FROM snapshots" in q
            return [{"statement": "consolidated", "section": k, "body": json.dumps(v)} for k, v in sections().items()]

        async def fetchval(self, q, *a):
            seen["q"], seen["a"] = q, a
            return seen.get("answer")

    class Acq:
        async def __aenter__(self):
            return C()

        async def __aexit__(self, *a):
            return False

    class S:
        public_site_url = BASE

    class Redis:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    app.state.settings = S()
    app.state.store = type("St", (), {"pool": type("P", (), {"acquire": lambda _s: Acq()})(), "redis": Redis()})()
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test"), seen


async def test_the_page_reads_the_calendar_s_next_date_for_the_company(site, monkeypatch):
    from finlit import company_names, isin as isin_mod, sector_api
    monkeypatch.setattr(sector_api, "group_of", lambda sym: GROUP)

    async def none(app):
        return {}
    monkeypatch.setattr(isin_mod, "symbol_isins", none)
    monkeypatch.setattr(company_names, "completed", none)
    client, seen = site
    seen["answer"] = date(2027, 1, 20)
    seo._cache.clear()
    r = await client.get("/stocks/EXIND")
    assert "board meeting for its next results on 20 Jan 2027" in r.text
    assert "FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 AND item_date >= $3" in seen["q"]
    assert seen["a"] == ("EXIND", SOURCE_RESULTS, today())                   # the provider's calendar only, today or later in India
    seen["answer"] = None
    seo._cache.clear()
    r = await client.get("/stocks/EXIND")
    assert r.status_code == 200 and "board meeting" not in r.text and "How healthy is Example Industries financially?" in r.text


# ---------------------------------------------------------------- real Postgres and Redis (TEST_DATABASE_URL / TEST_REDIS_URL)
from test_integration import store  # noqa: E402,F401

pg = pytest.mark.integration


@pg
async def test_the_earliest_calendar_date_from_today_is_the_one_named(store, tmp_path, monkeypatch):  # noqa: F811
    from finlit import company_names, isin as isin_mod, sector_api
    monkeypatch.setattr(sector_api, "group_of", lambda sym: GROUP)

    async def none(app):
        return {}
    monkeypatch.setattr(isin_mod, "symbol_isins", none)
    monkeypatch.setattr(company_names, "completed", none)
    day = today()
    rows = [(day - timedelta(days=30), SOURCE_RESULTS, "a"), (day + timedelta(days=40), SOURCE_RESULTS, "b"), (day + timedelta(days=9), SOURCE_RESULTS, "c"),
            (day + timedelta(days=2), "NSE filings", "d")]
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies (symbol, name, nse_code) VALUES ('ZZNXT', 'Zed Next Industries Ltd', 'ZZNXT') ON CONFLICT DO NOTHING")
        await conn.executemany("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('ZZNXT', 'consolidated', $1, $2, 'e', now())",
                               [(k, json.dumps(v)) for k, v in sections().items()])
        await conn.executemany("INSERT INTO feed_items (kind, title, symbol, company, source, item_date, auto, dedupe) VALUES ('result', 'x', 'ZZNXT', 'Zed', $2, $1, true, $3)",
                               [(d, src, f"zznxt-{k}") for d, src, k in rows])
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()

    class S:
        public_site_url = BASE
    app.state.settings, app.state.store = S(), store
    assert mount_frontend(app, tmp_path)
    seo._cache.clear()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/stocks/ZZNXT")
    assert f"board meeting for its next results on {seo.say_day(day + timedelta(days=9))}" in r.text   # not the past one, not another source's
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZNXT'")
        await conn.execute("DELETE FROM snapshots WHERE symbol = 'ZZNXT'")
        await conn.execute("DELETE FROM companies WHERE symbol = 'ZZNXT'")


# ---------------------------------------------------------------- Phase 1 part 2: the report shows the crawler page's own answer and questions
def test_the_report_s_answers_are_the_crawler_page_s_words():
    f = seo.company_facts(sections())
    f["nextResults"] = "2027-01-20"
    said = seo.company_answers("Example Industries Ltd", f)
    r = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, GROUP)
    assert said["heading"] == "How healthy is Example Industries financially?" and said["questionsHeading"] == "Questions about Example Industries"
    assert f"<h2>{said['heading']}</h2><p>{' '.join(said['answer'])}</p>" == re.search(r"<h2>How healthy.*?</p>", r.body).group(0)
    html_qa = [(q.replace("&#x27;", "'"), a.replace("&#x27;", "'")) for q, a in re.findall(r"<h3>(.*?)</h3><p>(.*?)</p>", r.body)]
    assert html_qa == [(x["q"], x["a"]) for x in said["questions"]] and len(html_qa) == 6
    empty = seo.company_answers("Example Industries Ltd", {})
    assert empty["answer"] == [] and empty["questions"] == []                  # no figures: nothing to say, nothing made up


from test_integration import api, ingested  # noqa: E402,F401


@pg
async def test_the_answers_route_serves_the_page_s_words_for_a_real_company(api):  # noqa: F811
    seo._cache.clear()
    r = await api.get("/api/stocks/reliance/answers")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
    body = r.json()
    assert body["symbol"] == "RELIANCE" and body["heading"].startswith("How healthy is Reliance") and body["answer"] and body["questions"]
    assert all(set(q) == {"q", "a"} for q in body["questions"])
    again = await api.get("/api/stocks/RELIANCE/answers", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    assert (await api.get("/api/stocks/NOSUCHCO1/answers")).status_code == 404
    assert (await api.get("/api/stocks/bad%20sym/answers")).status_code == 400
