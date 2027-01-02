"""Task #927 against a real Postgres: the daily job (new links, SEBI's lists, the checks, the other websites) and the addresses the pages ask."""
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from finlit.ipodocs import api as docs_api
from finlit.ipodocs import find, job, remote
from ipo_docs_fakes import Sites, cover, pdf
from test_auth import app, crypto, make_admin, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401

D1, R1 = "https://www.sebi.gov.in/sebi_data/attachdocs/d1.pdf", "https://www.sebi.gov.in/sebi_data/attachdocs/r1.pdf"
W1, N1 = "https://www.sebi.gov.in/sebi_data/attachdocs/w1.pdf", "https://nsearchives.nseindia.com/emerge/n1.pdf"
FILING = "https://www.sebi.gov.in/filings/public-issues/oct-2026/oswal.html"
OPEN = date.today() + timedelta(days=2)


@pytest.fixture(autouse=True)
def fresh():
    docs_api.drop_index()
    docs_api._coverage["body"] = None
    yield
    docs_api.drop_index()
    docs_api._coverage["body"] = None


async def put(pool, ig, name, board="mainboard", docs=None, site=None, managers=(), listed=False, open_date=OPEN):
    async with pool.acquire() as c:
        await c.execute("INSERT INTO ipo_gmp (ig_id, name, board, url, issue_price, listed, open_date, detail) VALUES ($1,$2,$3,'https://x',100,$4,$5,$6::jsonb)", ig, name, board, listed, open_date,
                        json.dumps({"documents": docs or {}, "company": {"website": site}, "people": {"leadManagers": list(managers)}, "issue": {}}))


def sites(**more):
    row = f"<td>Oct 30, 2026</td><td><a href=\"{FILING}\" title=\"Oswal Cables Limited - RHP\">x</a></td>"
    lists = {u: (200, (row if i == 1 else row.replace("Oswal Cables", "Some Other").replace("oswal", f"other{i}")).encode()) for i, u in enumerate(find.SEBI_LISTS)}
    return {"https://www.sebi.gov.in/robots.txt": (200, b"User-agent: *\nDisallow:"), **lists, FILING: (200, b"<title>SEBI | Oswal Cables Limited - RHP</title><iframe src='/web/?file=" + R1.encode() + b"'></iframe>"),
            D1: cover(), R1: cover("Oswal Cables Limited", "RED HERRING PROSPECTUS", "Dated October 29, 2026"), W1: cover("Another Foods Limited"), N1: (403, b"no"), **more}


async def rows(pool):
    async with pool.acquire() as c:
        return {(r["ipo_id"], r["found_url"]): dict(r) for r in await c.fetch("SELECT * FROM ipo_docs")}


async def one_run(store, s, **kw):  # noqa: F811
    async with s.client() as h:
        return await job.run(store, http=h, gap_s=0, **kw)


async def test_the_job_keeps_only_links_whose_document_names_the_company(store):  # noqa: F811
    await put(store.pool, 9001, "Example Cables", docs={"drhp": D1})
    await put(store.pool, 9002, "Oswal Cables")                                         # only SEBI's list has it
    await put(store.pool, 9003, "Example Foods", "sme", docs={"rhp": W1})               # our source's link is another company's document
    await put(store.pool, 9004, "Nse Only", "sme", docs={"drhp": N1})                   # a site that refuses our server
    await put(store.pool, 9005, "Gone Ltd", docs={"prospectus": "https://www.sebi.gov.in/gone.pdf"})
    s = Sites(sites())
    out = await one_run(store, s)
    got = await rows(store.pool)
    d = got[(9001, D1)]
    assert (d["status"], d["doc_type"], d["filing_date"], d["source_name"], d["ranges"], d["pages"]) == ("ok", "DRHP", date(2026, 6, 27), "SEBI", True, 2)
    r = got[(9002, FILING)]
    assert (r["status"], r["doc_type"], r["source_url"], r["found_by"]) == ("ok", "RHP", R1, "sebi")                            # the PDF inside SEBI's page, not the page
    assert got[(9003, W1)]["status"] == "review" and "anotherfoods" in got[(9003, W1)]["reason"]
    assert got[(9004, N1)]["status"] == "blocked" and "403" in got[(9004, N1)]["reason"]
    assert got[(9005, "https://www.sebi.gov.in/gone.pdf")]["status"] == "broken"
    assert out["status"] == "ok" and out["checked"] == {"ok": 2, "review": 1, "blocked": 1, "broken": 1}
    # an open issue's links are asked again within a day; a second run straight after asks for nothing new
    assert d["next_check"] - d["last_checked"] < timedelta(hours=24)
    n = len([u for u, _ in s.asked if u.endswith(".pdf")])
    await one_run(store, s)
    assert len([u for u, _ in s.asked if u.endswith(".pdf")]) == n and len(await rows(store.pool)) == 5


async def test_a_link_that_stops_answering_keeps_its_button_for_three_runs(store):  # noqa: F811
    await put(store.pool, 9001, "Example Cables", docs={"drhp": D1})
    await one_run(store, Sites(sites()))
    down = Sites(sites(**{D1: httpx.ConnectTimeout("t")}))
    for want in ("ok", "ok", "ok", "broken"):
        async with store.pool.acquire() as c:
            await c.execute("UPDATE ipo_docs SET next_check = now() - interval '1 minute'")
        await one_run(store, down)
        assert (await rows(store.pool))[(9001, D1)]["status"] == want
    async with store.pool.acquire() as c:
        await c.execute("UPDATE ipo_docs SET next_check = now() - interval '1 minute'")
    await one_run(store, Sites(sites()))
    assert (await rows(store.pool))[(9001, D1)]["status"] == "ok"          # and it comes back on its own


async def test_a_file_that_ends_the_job_does_not_end_every_next_run(store, monkeypatch):  # noqa: F811
    class Crash(BaseException):
        pass

    async def crash(http, url, site=None):
        if url == D1:
            raise Crash
        return await real(http, url, site)
    real = job.remote.look
    await put(store.pool, 9001, "Example Cables", docs={"drhp": D1})
    await put(store.pool, 9002, "Oswal Cables")
    monkeypatch.setattr(job.remote, "look", crash)
    with pytest.raises(Crash):
        await one_run(store, Sites(sites()))
    d = (await rows(store.pool))[(9001, D1)]
    assert d["fails"] == 1 and d["next_check"] > datetime.now(timezone.utc) + timedelta(hours=5)
    await one_run(store, Sites(sites()))                                     # the next run goes on with the others
    assert (await rows(store.pool))[(9002, FILING)]["status"] == "ok"
    for _ in range(job.FAILS_MAX - 1):
        async with store.pool.acquire() as c:
            await c.execute("UPDATE ipo_docs SET next_check = now() - interval '1 minute' WHERE ipo_id = 9001")
        with pytest.raises(Crash):
            await one_run(store, Sites(sites()))
    async with store.pool.acquire() as c:
        await c.execute("UPDATE ipo_docs SET next_check = now() - interval '1 minute' WHERE ipo_id = 9001")
    await one_run(store, Sites(sites()))                                     # not opened a fifth time: said, and looked at again much later
    d = (await rows(store.pool))[(9001, D1)]
    assert d["status"] == "broken" and "4 times" in d["reason"] and d["next_check"] > datetime.now(timezone.utc) + timedelta(days=7)


async def test_a_document_read_before_the_cover_reader_learnt_more_is_read_once_again(store, monkeypatch):  # noqa: F811
    await put(store.pool, 9001, "Example Cables", docs={"drhp": D1}, listed=True)
    await put(store.pool, 9002, "Oswal Cables", listed=True)
    await one_run(store, Sites(sites()))
    async with store.pool.acquire() as c:          # as the first reader left them: one without its date, one whose type it could not read; months to their own re-check
        await c.execute("UPDATE ipo_docs SET next_check = now() + interval '45 days', last_checked = now() - interval '1 day'")
        await c.execute("UPDATE ipo_docs SET filing_date = NULL WHERE ipo_id = 9001")
        await c.execute("UPDATE ipo_docs SET status = 'review', reason = $1 WHERE ipo_id = 9002", job.NO_TYPE)
    monkeypatch.setattr(job, "READER_SINCE", datetime.now(timezone.utc) - timedelta(hours=1))
    assert (await one_run(store, Sites(sites())))["checked"] == {"ok": 2}
    got = await rows(store.pool)
    assert got[(9001, D1)]["filing_date"] == date(2026, 6, 27) and got[(9002, FILING)]["status"] == "ok"
    assert (await one_run(store, Sites(sites())))["checked"] == {}                       # once, not every run


async def test_the_companys_website_then_the_lead_managers(store):  # noqa: F811
    await put(store.pool, 9006, "Example Foods", "sme", site="https://www.examplefoods.com", managers=["Kotak Mahindra Capital Company Limited"])
    own, lm = "https://www.examplefoods.com/", "https://www.kotak.com/"
    s = Sites(sites(**{own + "robots.txt": (200, b""), own: (200, b"<a href='/investors'>Investors</a>"), own + "investors": (200, b"<a href='/f/drhp.pdf'>Draft Red Herring Prospectus</a>"),
                       own + "f/drhp.pdf": cover("Example Foods Limited")}))
    assert (await one_run(store, s))["hunted"] == 1
    await one_run(store, s)
    d = (await rows(store.pool))[(9006, own + "f/drhp.pdf")]
    assert (d["status"], d["found_by"], d["source_name"]) == ("ok", "company", "the company's website") and not any(u.startswith(lm) for u, _ in s.asked)
    # a website whose robots.txt asks us to stay off is not read
    await put(store.pool, 9007, "Private Foods", "sme", site="https://www.privatefoods.com")
    s2 = Sites(sites(**{"https://www.privatefoods.com/robots.txt": (200, b"User-agent: *\nDisallow: /")}))
    await one_run(store, s2)
    assert "https://www.privatefoods.com/" not in [u for u, _ in s2.asked]


async def test_sebi_answering_with_an_error_is_said_and_stops_nothing(store):  # noqa: F811
    await put(store.pool, 9001, "Example Cables", docs={"drhp": D1})
    out = await one_run(store, Sites(sites(**{u: (403, b"") for u in find.SEBI_LISTS})))
    assert out["status"] == "partial" and "403" in out["reason"] and out["checked"] == {"ok": 1}


# ------------------------------------------------------------------------------------------------ the addresses
async def seed(app, s):  # noqa: F811
    st = app.state.store
    await put(st.pool, 9001, "Example Cables", docs={"drhp": D1})
    await put(st.pool, 9002, "Oswal Cables", docs={"rhp": R1})
    await put(st.pool, 9003, "Example Foods", "sme", docs={"rhp": W1})
    await put(st.pool, 9008, "Quiet Filing")
    async with s.client() as h:
        await job.run(st, http=h, gap_s=0)
    assert await job.mark_not_public(st, 9008) and not await job.mark_not_public(st, 999999)
    app.state.ipo_docs_http = s.client()
    return {k[0]: v["id"] for k, v in (await rows(st.pool)).items()}


async def test_the_lists_the_pages_ask(app):  # noqa: F811
    ids = await seed(app, Sites(sites()))
    async with new_client(app) as c:
        r = (await c.get("/api/ipo-docs")).json()
        assert r["docs"]["9001"] == "D" and r["docs"]["9002"] == "R" and "9003" not in r["docs"] and r["notPublic"] == [9008]
        x = (await c.get("/api/ipo-docs/ipo/9001")).json()
        assert x["name"] == "Example Cables" and [(d["id"], d["type"], d["date"], d["source"]) for d in x["docs"]] == [(ids[9001], "DRHP", "2026-06-27", "SEBI")] and x["part"] == remote.PART
        assert (await c.get("/api/ipo-docs/ipo/9008")).json()["notPublic"] is True and (await c.get("/api/ipo-docs/ipo/123456")).status_code == 404
        cov = (await c.get("/api/ipo-docs/coverage")).json()
        assert cov["all"]["withDocument"] == 2 and [x["name"] for x in cov["review"]] == ["Example Foods"]


async def test_the_file_is_passed_through_in_parts_and_never_kept(app):  # noqa: F811
    s = Sites(sites())
    ids, whole = await seed(app, s), sites()[D1]
    async with new_client(app) as c:
        u = f"/api/ipo-docs/{ids[9001]}/file"
        r = await c.get(u, headers={"Range": "bytes=10-99"})
        assert r.status_code == 206 and r.content == whole[10:100] and r.headers["content-range"] == f"bytes 10-99/{len(whole)}"
        assert "no-store" in r.headers["cache-control"] and r.headers["x-robots-tag"] == "noindex" and r.headers["content-type"] == "application/pdf" and s.asked[-1] == (D1, "bytes=10-99")
        r = await c.get(u)
        assert r.status_code == 200 and r.content == whole and r.headers["content-length"] == str(len(whole))
        assert (await c.get(u, headers={"Range": f"bytes={len(whole)}-"})).status_code == 416
        assert (await c.get(f"/api/ipo-docs/{ids[9003]}/file")).status_code == 404               # a link on the review list is never served
        assert (await c.get("/api/ipo-docs/999999/file?url=https://evil.com/a.pdf")).status_code == 404 and (await c.get("/api/ipo-docs/https://evil.com/file")).status_code in (404, 422)
    assert docs_api._gate._value == docs_api.AT_ONCE                                             # every place at the gate given back


@pytest.mark.parametrize("answer,code", [((403, b""), "refused"), ((200, b"<html>moved</html>", {"Content-Type": "text/html"}), "not_pdf"), (httpx.ConnectTimeout("t"), "no_answer"),
                                         ((302, b"", {"Location": "https://evil.com/a.pdf"}), "refused")])
async def test_a_source_that_fails_is_said_and_the_link_is_checked_again(app, answer, code):  # noqa: F811
    s = Sites(sites())
    ids = await seed(app, s)
    s.routes[D1] = answer
    async with new_client(app) as c:
        r = await c.get(f"/api/ipo-docs/{ids[9001]}/file", headers={"Range": "bytes=0-65535"})
    assert r.status_code == 502 and r.json()["status"] == code and r.headers["cache-control"] == "no-store" and "evil" not in r.text
    async with app.state.store.pool.acquire() as c:
        assert await c.fetchval("SELECT next_check <= now() FROM ipo_docs WHERE id = $1", ids[9001])
    assert docs_api._gate._value == docs_api.AT_ONCE and not any("evil" in u for u, _ in s.asked)


async def test_only_an_administrator_decides_the_review_list(app):  # noqa: F811
    import time
    ids = await seed(app, Sites(sites()))
    u = f"/api/ipo-docs/{ids[9003]}/decide"
    async with new_client(app) as c:
        assert (await c.post(u, json={"yes": True}, headers={"Origin": "http://test"})).status_code in (401, 403)
    a = await make_admin(app, "docs927@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    assert (await a.post(u, json={"yes": False})).status_code == 200 and (await a.post(u, json={"yes": True})).status_code == 404
    async with app.state.store.pool.acquire() as c:
        assert await c.fetchval("SELECT status FROM ipo_docs WHERE id = $1", ids[9003]) == "rejected"
    await a.aclose()


async def test_the_reader_page_is_a_real_address_out_of_search(app):  # noqa: F811
    from finlit import seo
    assert seo.is_known("/ipo/9001/drhp") and not seo.is_known("/ipo/9001/drhp/x")
    assert pdf([""])
