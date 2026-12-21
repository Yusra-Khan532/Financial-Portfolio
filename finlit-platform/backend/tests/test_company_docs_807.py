"""Task #807 (FinLit AI plan A4): one document per listed company, built every night by code from FinLit's public data as a visitor (the same for
everyone), every figure traced, no outside model; served publicly at /api/company-docs/<symbol>; the job is light, in the quiet hours, resumable."""
import pytest

from finlit import company_docs as CD
from finlit.jobs.registry import build_jobs
from test_ask import FakeClient, enable  # noqa: F401
from test_auth import anon, app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


def test_the_job_is_light_in_the_night_shift_resumable_with_its_probe():
    job = next(j for j in build_jobs({}) if j.name == "company-docs")
    assert job.cls == "light" and job.resumable and job.probe == "company-docs" and len(job.windows) == 1
    assert "--max-minutes" in job.args and float(job.args[job.args.index("--max-minutes") + 1]) < job.max_runtime_min


@pg
async def test_a_run_builds_each_companys_document_as_a_visitor_and_serves_it_publicly(app, anon):  # noqa: F811
    client = FakeClient([])
    enable(app, client)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_docs")
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('NODATA1', 'No Data Ltd') ON CONFLICT (symbol) DO NOTHING")   # no page
    assert await CD.has_work(app.state.store) is True
    res = await CD.run(app.state.settings, app.state.store, max_minutes=5, limit=50)
    assert res["built"] >= 1 and res["failed"] == 0 and res["traced"] == res["figures"] > 0 and client.calls == []      # no model at all
    r = await anon.get("/api/company-docs/reliance")
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=3600"
    doc = r.json()
    assert doc["title"] == "Reliance Industries Ltd" and "1. Overview" in doc["text"] and "## " not in doc["text"] and "(RELIANCE)" in doc["text"]   # read as a visitor
    assert doc["audit"]["found"] == doc["audit"]["figures"] and "not investment advice" in doc["disclaimer"]
    assert (await anon.get("/api/company-docs/NODATA1")).status_code == 404                     # no company page: nothing kept, said plainly
    cov = (await anon.get("/api/company-docs")).json()
    assert cov["companies"] == res["built"] and cov["traced"] == cov["figures"]
    again = await CD.run(app.state.settings, app.state.store, max_minutes=5, limit=50)
    assert again["built"] == 0                                                                    # fresh documents are not rebuilt within 20 hours
    from finlit.ask import scorecard as SC
    body = await SC.build(app)
    assert {r["key"]: r for r in body["rows"]}["coverage"]["numbers"].get("deepCompanies", res["built"]) == res["built"]


@pg
async def test_never_built_companies_go_largest_first_and_digit_codes_last(app):  # noqa: F811
    """The first runs cover the companies members open most: never built first, by market cap (largest first), a code made only of digits
    last, then the oldest documents past 20 hours. The run's size and memory are unchanged."""
    syms = ["ZZBIG807", "AASMALL807", "AANOCAP807", "100807", "OLD807"]
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_docs")
        for s in syms:
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'financials', '{}', 'e', now()) "
                               "ON CONFLICT DO NOTHING", s)
        for s, mc in (("ZZBIG807", 900000), ("AASMALL807", 10), ("OLD807", 5000000)):
            await conn.execute("INSERT INTO scores (symbol, statement, model, market_cap) VALUES ($1, 'consolidated', 'b807', $2) ON CONFLICT DO NOTHING", s, mc)
        await conn.execute("INSERT INTO company_docs (symbol, title, doc, figures, traced, built_at) VALUES ('OLD807', 'Old', '{}'::jsonb, 0, 0, now() - interval '30 hours')")
        try:
            order = [s for s in await CD.due(app.state.store.pool, 100_000) if s in syms]
            assert order == ["ZZBIG807", "AASMALL807", "AANOCAP807", "100807", "OLD807"]   # the largest first, not the alphabet; a stale one after
        finally:
            await conn.execute("DELETE FROM company_docs WHERE symbol = ANY($1::text[])", syms)
            await conn.execute("DELETE FROM scores WHERE model = 'b807'")
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", syms)
