"""Task #496: the company history timeline (finlit/milestones.py). Structured milestone data the team manages; nothing shown until a person publishes it,
nothing published without a source; the card list is light and the full report is fetched only when a milestone is opened; only the parts that have
content are sent, in the task's order. The data here is invented for the test (example.com sources): it is never loaded anywhere else."""
import time

import pytest

from finlit import milestones as M
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration
SUMMARY = ("The company was set up as a small trading business in one city and began to make its first products, laying the base for the group "
           "that grew over the following decades.")         # 32 words
SRC = [{"title": "Example annual report", "url": "https://example.com/annual-report.pdf", "publisher": "Example Ltd", "date": "1978"}]


def body(**kw):
    out = {"year": 1966, "category": "Foundation", "title": "The beginning", "summary": SUMMARY, "sources": SRC, "display_order": 1}
    out.update(kw)
    return out


async def admin(app):
    from finlit.auth import crypto
    a = await make_admin(app, "history-boss@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return a


async def _wipe(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_milestones")


def test_the_rules_that_keep_a_milestone_off_the_page():
    ok = M.MilestoneIn(**body())
    assert M.words(SUMMARY) == 32 and M.problems(ok) == []
    assert any("summary is 5 words" in p for p in M.problems(M.MilestoneIn(**body(summary="Too short to tell anything."))))
    assert any("at least one source" in p for p in M.problems(M.MilestoneIn(**body(sources=[]))))           # never published without a source
    assert any("at least one source" in p for p in M.problems(M.MilestoneIn(**body(sources=[{"title": "A book"}]))))   # a source needs its address
    assert any("https://" in p for p in M.problems(M.MilestoneIn(**body(images=[{"url": "http://example.com/a.jpg"}]))))
    assert any("reads as advice" in p for p in M.problems(M.MilestoneIn(**body(overview="Investors should buy the shares now."))))
    assert any("future" in p for p in M.problems(M.MilestoneIn(**body(year=2099))))


async def test_admin_routes_need_an_administrator_with_mfa(app, anon):  # noqa: F811
    for method, path in (("get", "/api/admin/milestones/RELIANCE"), ("post", "/api/admin/milestones/RELIANCE"), ("put", "/api/admin/milestones/RELIANCE/1"),
                         ("delete", "/api/admin/milestones/RELIANCE/1")):
        assert (await getattr(anon, method)(path)).status_code in (401, 403, 422), path
    member = await signed_in(app, "member496@example.com")
    assert (await member.get("/api/admin/milestones/RELIANCE")).status_code == 403


async def test_add_edit_publish_remove_and_what_a_reader_sees(app, anon):  # noqa: F811
    await _wipe(app)
    a = await admin(app)
    # empty: the reason, not a blank
    r = (await anon.get("/api/stocks/RELIANCE/milestones")).json()
    assert r["items"] == [] and r["note"] == "No milestones yet. They are added only from the company's own reports and other named sources." and "not investment advice" in r["disclaimer"]
    # a draft is saved, but nobody sees it
    d = await a.post("/api/admin/milestones/RELIANCE", json=body(sources=[]))
    assert d.status_code == 200 and d.json()["published"] is False and any("source" in p for p in d.json()["problems"])
    assert (await anon.get("/api/stocks/RELIANCE/milestones")).json()["items"] == []
    mid = d.json()["id"]
    # publishing without a source is refused, with the reason
    no = await a.put(f"/api/admin/milestones/RELIANCE/{mid}", json=body(sources=[], published=True))
    assert no.status_code == 422 and "source" in no.json()["detail"]["detail"]
    # with a source it is published; the reader's list is light (no full report)
    full = body(published=True, event_date="1966-05-08", overview="The first works opened.", background="", significance="It set the pattern.",
                developments=[{"date": "May 1966", "text": "The first unit started."}], achievements=["First products made"],
                images=[{"url": "https://example.com/plant.jpg", "caption": "The first unit"}], documents=[{"url": "https://example.com/deed.pdf", "title": "Deed"}])
    ok = await a.put(f"/api/admin/milestones/RELIANCE/{mid}", json=full)
    assert ok.status_code == 200 and ok.json()["published"] is True and ok.json()["problems"] == []
    second = await a.post("/api/admin/milestones/RELIANCE", json=body(year=1977, category="Listing", title="Public issue", display_order=2, published=True))
    assert second.status_code == 200
    lst = (await anon.get("/api/stocks/RELIANCE/milestones")).json()
    assert [i["year"] for i in lst["items"]] == [1966, 1977] and lst["count"] == 2 and "note" not in lst
    assert set(lst["items"][0]) == {"id", "year", "date", "category", "title", "summary", "order"}          # the full report is not in the list
    # the full report: only the parts with content, in the task's order
    one = (await anon.get(f"/api/stocks/RELIANCE/milestones/{mid}")).json()
    assert [s["key"] for s in one["sections"]] == ["overview", "developments", "achievements", "significance", "media", "sources"]   # no empty "background"
    assert one["sections"][-1]["items"][0]["url"] == "https://example.com/annual-report.pdf"
    bare = (await anon.get(f"/api/stocks/RELIANCE/milestones/{second.json()['id']}")).json()
    assert [s["key"] for s in bare["sections"]] == ["sources"]                                                  # nothing invented to fill the panel
    # unpublished again: gone for the reader; removed: gone everywhere
    await a.put(f"/api/admin/milestones/RELIANCE/{mid}", json={**full, "published": False})
    assert (await anon.get(f"/api/stocks/RELIANCE/milestones/{mid}")).status_code == 404
    assert (await a.delete(f"/api/admin/milestones/RELIANCE/{mid}")).status_code == 200
    assert [i["year"] for i in (await a.get("/api/admin/milestones/RELIANCE")).json()["items"]] == [1977]
    # a company that does not exist
    assert (await a.post("/api/admin/milestones/NOSUCHCO", json=body())).status_code == 404
    await _wipe(app)
