"""Task #640 rework (the reviewer's list of 11 Dec 2026), one block per point:
  1. the preview's own sentences are deleted from every stored doc;
  2. held sections are hidden from members (page, section bar, FinLit AI) and shown to administrators with a "Held" tag;
  3. a sector-family doc whose text is not loaded shows on the hub as "Coming", without a link;
  4. a sector doc reads its own Sector Pulse row and lists its industries' Sector Rotation positions;
  5. one data date (the nightly Sector Pulse session) on the hub and every doc, and the nightly job that keeps the docs on it;
  6. Coming up lists the CPI, WPI, IIP, GST and trade releases beside the RBI meetings and the Union Budget.
Task #723 (the Learn pack v44, every page written): the same six points, run over all 383 pages; the v44 text passes every check, so the held paths
are proved on a copy with a sample value put in (HELD_KEYS)."""

import os
import re
import shutil
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import pytest

from finlit import jsonx, sector_data
from finlit.jobs import probes, registry
from finlit.learn import access, chunker, content, live, loader, pack, sanitize, tree
from finlit.learn import api as learn_api
from test_auth import new_client, signed_in  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_earnings_api import admin_client
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed, team_written_doc

PSB, AD = content.PSB, content.AD
PSB_PATH = "/learn/sectors/financial-services/banks/private-sector-bank"
AD_PATH = "/learn/sectors/capital-goods/aerospace-defense"
MM_PATH = "/learn/sectors/metals-mining"
FIX = Path(__file__).resolve().parent / "fixtures"
pg = pytest.mark.integration
SESSION = "2026-12-09"


def checked(doc_id, view="quick"):
    return loader.checked(content.stored(doc_id, view))[0]


HELD_KEYS = ("money", "ind", "read", "buy")
# the doc whose team-written Quick view is given held sections: one that is not a deep report, since a deep report's Quick view is composed
# from its Full report (#1923) and the team's text, held or not, no longer stands in. A named doc kept becoming one (Private Sector Bank in A3
# batch 2, Metals & Mining in A3 even batch 4, Forest Materials in A3 even batch 9, #2049), so it is chosen by a rule: the first doc with a
# team-written Quick view holding all four HELD_KEYS and the results section the chips test points at (test_learn_640.team_written_doc)
HELD, HELD_PATH = team_written_doc(HELD_KEYS + ("res",), allow_deep=True)
# A3 batch 10 (22 Dec 2026) made the last such doc a deep report; then HELD is a deep report whose team-written Quick view the pack still
# holds, and every test here serves that text by leaving HELD out of deep_ids() (the held-section checks themselves are unchanged)
HELD_WAS_DEEP = HELD in pack.deep_ids()
_DEEP_IDS = pack.deep_ids


@pytest.fixture(autouse=True)
def _held_is_team_written(monkeypatch):
    if HELD_WAS_DEEP:
        monkeypatch.setattr(pack, "deep_ids", lambda: tuple(x for x in _DEEP_IDS() if x != HELD))
    yield


_STORED = content.stored


def _stored_with_held(doc_id, view="quick"):
    d = _STORED(doc_id, view)
    if d and doc_id == HELD and view == "quick":
        for sec in d["sections"]:
            if sec["key"] in HELD_KEYS:
                sec["body_html"] += '<p>Margin <span class="kd-s">3.1%</span></p>'      # a sample value: the checks hold the section
    return d


@pytest.fixture
def held_psb(monkeypatch):
    """The held doc's (HELD) Quick view with four sections that fail the checks, everywhere the site builds it (loader, chips)."""
    monkeypatch.setattr(content, "stored", _stored_with_held)
    yield set(HELD_KEYS)


def _texts(doc):
    yield doc.get("meta") or ""
    for s in doc["sections"]:
        yield s.get("lead") or ""
        yield s.get("body_html") or ""
        for b in s.get("blocks") or []:
            yield b.get("html") or ""


@pytest.fixture
def release(monkeypatch):
    """A live Sector Pulse release for session 9 Dec 2026: the industry board (its sector rows moved to the Sectors view, as the job writes
    them), the Sectors view and the rotation map, from the test fixtures."""
    out = Path(tempfile.mkdtemp())
    rel = out / "releases" / "20261209-0500"
    board = jsonx.loads((FIX / "sectors" / "sectors" / "_board.json").read_text())
    rot = jsonx.loads((FIX / "rotation" / "_map.json").read_text())
    for r in board["rows"]:
        r["date"] = SESSION
    board["date"], rot["date"] = SESSION, SESSION
    ind = dict(board, rows=[r for r in board["rows"] if r["kind"] == "industry"])
    sec = dict(board, rows=[r for r in board["rows"] if r["kind"] == "sector"])
    for p, body in ((rel / "sectors" / "_board.json", ind), (rel / "rotation" / "_map.json", rot),
                    (rel / sector_data.LEVELS_DIR / "sectors" / "_board.json", sec)):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(jsonx.dumps(body))
    os.symlink(rel, out / "current")
    monkeypatch.setenv("SECTOR_OUT_DIR", str(out))
    sector_data.clear_cache()
    yield {"board": ind, "sectors": sec, "rot": rot}
    sector_data.clear_cache()
    shutil.rmtree(out, ignore_errors=True)


# ------------------------------------------------------------------------------------------------ 1. the preview's sentences
def test_1_no_stored_doc_keeps_a_sentence_about_the_preview():
    for doc_id, view in content.every_view():
        for t in _texts(content.stored(doc_id, view)):
            assert not sanitize.preview_words(t), (doc_id, view, sanitize.plain(t)[:200])


def test_1_the_cleaner_deletes_the_preview_sentences_and_keeps_the_text_around_them():
    # the cleaner deletes these sentences wherever they appear, and nothing else (the v44 text has none left: the test above)
    h = '<p class="kd-xs">Values with a dashed underline are sample values in this preview.</p><p>A. On the live page this adds a chart. B.</p>'
    assert sanitize.drop_preview(h) == "<p>A. B.</p>"
    read = sanitize.plain(next(s for s in content.stored("B05")["sections"] if s["key"] == "read")["body_html"])
    assert read and "live site" not in read and "preview" not in read


# ------------------------------------------------------------------------------------------------ 2. held sections
def test_2_members_never_receive_a_held_section_and_administrators_see_it_tagged(held_psb):
    held_counts = {}
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        held = [s["key"] for s in d["sections"] if s.get("held")]
        held_counts[(doc_id, view)] = len(held)
        for plan in ("out", "free", "gold", "plat"):
            p = access.payload(d, plan)
            assert not set(held) & {s["key"] for s in p["sections"]}, (doc_id, view, plan)
            assert all(not s.get("held") for s in p["sections"])
            assert not any(b.get("held") for s in p["sections"] for b in s.get("blocks") or [])
            assert [s["no"] for s in p["sections"]] == list(range(1, len(p["sections"]) + 1))
            assert access.leaked(d, p) == []
        a = access.payload(d, "plat", admin=True)
        assert [s["key"] for s in a["sections"]] == [s["key"] for s in d["sections"]]
        for s in a["sections"]:
            if s["key"] in held:
                src = next(x for x in d["sections"] if x["key"] == s["key"])
                assert s["held"] and s["body_html"] == src["body_html"] and s["ask"] is False
    # the four sections given a sample value are held; the v44 text itself holds nothing
    assert held_counts[(HELD, "quick")] == 4 and sum(held_counts.values()) == 4


def test_2_administrator_is_an_admin_not_previewing_a_plan():
    class C:
        def __init__(self, role, extra=None):
            self.user_id, self.role, self.plan_key, self.extra = "u", role, "platinum", extra or {}
    assert access.is_admin(C("admin")) and not access.is_admin(C("admin", {"view_as": "free"})) and not access.is_admin(C("investor"))
    assert not access.is_admin(None)


@pg
async def test_2_the_page_the_section_bar_and_finlit_ai_skip_held_sections_for_members(app, held_psb):  # noqa: F811
    await _seed(app.state.store)
    held = {s["key"] for s in loader.checked(content.stored(HELD))[0]["sections"] if s.get("held")}
    assert held == held_psb
    g = await signed_in(app, "held640g@example.com", plan="gold")
    try:
        out = (await g.get("/api/learn/doc", params={"path": HELD_PATH})).json()
        assert not held & {s["key"] for s in out["sections"]} and out["reading"]["sections"] == len(out["sections"])
        ai = (await g.get("/api/learn/ai", params={"id": HELD_PATH, "q": "Explain 'How it makes money' in plain words"})).json()
        assert not held & {s["key"] for s in ai["sections"]} and "money" not in ai["sections_picked"]
        assert "being checked" not in jsonx.dumps(out).decode()
    finally:
        await g.aclose()
    a = await admin_client(app, "held640a@example.com")
    try:
        out = (await a.get("/api/learn/doc", params={"path": HELD_PATH})).json()
        got = {s["key"]: s for s in out["sections"]}
        assert held <= set(got) and all(got[k]["held"] and got[k]["body_html"] for k in held)
        ai = (await a.get("/api/learn/ai", params={"id": HELD_PATH, "q": "x"})).json()
        assert not held & {s["key"] for s in ai["sections"]}         # FinLit AI never reads a held section, even for an administrator
    finally:
        await a.aclose()
    await loader.sync(app.state.store.pool, force=True)          # the held copy is not left in the database for the other tests


def test_2_finlit_ai_chunks_never_hold_a_held_section(held_psb):
    for doc_id, view in content.every_view():
        d = loader.checked(content.stored(doc_id, view))[0]
        held = {s["key"] for s in d["sections"] if s.get("held")}
        assert not held & {c["section_key"] for c in chunker.chunks(d, "2026-12-09")}


# ------------------------------------------------------------------------------------------------ 3. "Coming" on the hub
def test_3_every_sector_family_page_is_written_so_none_is_coming():
    """Task #723: the pack v44 writes all 290 tree pages, so the hub and search link every one; "Coming" stays for a page the pack does not write."""
    pages = [d for d in tree.phase1() if d["family"] == "A" and not d.get("canonical")]
    assert len(pages) == 280 and len([d for d in tree.phase1() if d["family"] == "A"]) == 290
    assert all(content.written(d["doc_id"]) for d in pages)
    assert not any(learn_api._coming(d) for d in pages)
    assert learn_api._hub_to(tree.by_id()[PSB]) == PSB_PATH and learn_api._hub_to(tree.by_id()["A-S-metals-mining"]) == MM_PATH
    assert learn_api._hub_to(tree.by_id()["B05"]) == "/learn/economy/cpi-inflation"
    gone = dict(tree.by_id()["A-S-metals-mining"], phase=2)
    assert learn_api._hub_to(gone) is None and learn_api._published(gone) is None          # an unwritten page is never linked


def test_3_search_links_every_written_doc():
    iron = next(h for h in learn_api.rank_docs("iron", []) if h["title"] == "Iron & Steel")
    assert iron["to"] == "/learn/sectors/metals-mining/ferrous-metals/iron-steel" and iron["coming"] is False
    psb = next(h for h in learn_api.rank_docs("private sector", []) if h["title"] == "Private Sector Bank")
    assert psb["to"] == PSB_PATH and psb["coming"] is False


@pg
async def test_3_the_hub_links_every_page(app):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        h = (await c.get("/api/learn/hub")).json()
    nodes = []
    for m in h["macros"]:
        nodes.append(m)
        for s in m["sectors"]:
            nodes.append(s)
            for i in s["industries"]:
                nodes.append(i)
                nodes += i["subs"]
    assert len(nodes) == 290 and all(n["to"] and not n["coming"] for n in nodes)
    assert h["published"] == {"industries": 290, "economy": 100, "indices": 7, "tools": 44, "coming": 0}   # 21 Dec 2026: D45 unpublished (tree.UNPUBLISHED)


# ------------------------------------------------------------------------------------------------ 4. a sector doc reads its own group
def test_4_a_sector_reads_its_own_pulse_row_and_lists_its_industries_rotation(release):
    mm = tree.by_id()["A-S-metals-mining"]
    st = live.state_for(mm, release["board"])
    want = next(r for r in release["sectors"]["rows"] if r["name"] == "Metals & Mining")
    assert st and st["code"] == want["state_code"] and st["date"] == SESSION
    rots = live.rotation_industries(mm, release["rot"])
    assert rots and all(r["corner"] and r["rank"] for r in rots)
    assert [r["name"] for r in rots] == [r["name"] for r in sorted((x for x in release["rot"]["rows"] if x["kind"] == "industry" and x["sector"] == "Metals & Mining"),
                                                                    key=lambda x: x["rank"])]
    ferrous = next(r for r in rots if r["name"] == "Ferrous Metals")
    assert ferrous["to"] == "/learn/sectors/metals-mining/ferrous-metals"
    lead = live.lead_for("t1_glance", {"companies": 3, "state": st, "rotations": rots}, mm)
    assert "Sector Pulse reads" in lead and "Ferrous Metals" in lead and "Not read" not in lead
    assert live.state_for(tree.by_id()["A-M-commodities"], release["board"]) is None        # a macro map shows its parts' states


@pg
async def test_4_the_metals_mining_doc_at_a_glance_shows_pulse_and_rotation(app, release):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        out = (await c.get("/api/learn/doc", params={"path": MM_PATH})).json()
    g = next(s for s in out["sections"] if s["key"] == "glance")["data"]
    assert g["state"] and g["state"]["word"] and g["rotations"] and g["rotations"][0]["corner"]


# ------------------------------------------------------------------------------------------------ 5. one data date, refreshed nightly
def test_5_the_data_sections_of_every_sector_family_doc_read_the_nightly_data():
    for d in tree.phase1():
        if d["family"] != "A" or d.get("canonical"):
            continue
        secs = {s["key"]: s for s in content.stored(d["doc_id"])["sections"]}
        if "you" in secs:                    # the short pages for thin sub-industries have no For you section
            assert secs["you"]["live"] == "for_you" and not secs["you"]["body_html"] and not secs["you"]["lead"]
        if "changed" in secs:
            assert secs["changed"]["live"] == "changes" and not secs["changed"]["body_html"]
        assert secs["glance"]["live"] == ("macro_glance" if d["level"] == "macro" else "t1_glance") and not secs["glance"]["body_html"]
        assert secs["src"]["live"] == "sources" and "FinLit company data" not in secs["src"]["body_html"]
    for doc_id in (PSB, AD):
        secs = {s["key"]: s for s in content.stored(doc_id)["sections"]}
        assert secs["glance"]["live"] == "t1_glance" and secs["now"]["live"] == "now" and secs["src"]["live"] == "sources"
        assert not secs["glance"]["body_html"] and not secs["now"]["body_html"] and not secs["now"]["blocks"]
        assert "9 Dec 2026 close" not in secs["src"]["body_html"] and "FinLit price" not in secs["src"]["body_html"]
        hosts = {urlparse(h).hostname or "" for h in re.findall(r'href="([^"]+)"', secs["src"]["body_html"])}
        assert any(h == d or h.endswith("." + d) for h in hosts for d in ("rbi.org.in", "nseindia.com", "gov.in"))   # official sources stay (their links' hosts)


def test_5_the_data_date_is_the_nightly_sector_pulse_session(release):
    assert live.data_date() == SESSION


@pg
async def test_5_the_hub_and_every_doc_show_the_same_data_date(app, release):  # noqa: F811
    await _seed(app.state.store)
    async with new_client(app) as c:
        hub = (await c.get("/api/learn/hub")).json()
        assert hub["as_of"] == SESSION
        # task #766 (the team's comparison, point 2): a deep report's page carries the date of the figures it shows: the night's when they were
        # filled (doc_figures), else the date it was written on; since #1923 its Quick view is composed from the Full report and carries the
        # same date; every other doc carries the session
        deep = {d["path"]: (d["doc_id"], d["as_of"]) for d in (jsonx.loads(f.read_bytes()) for f in pack.DEEP.glob("*.json")) if d.get("view") == "full"}
        async with app.state.store.pool.acquire() as conn:
            night = {r["doc_id"]: r["as_of"].isoformat() for r in await conn.fetch("SELECT doc_id, as_of FROM doc_figures WHERE as_of IS NOT NULL")}
        deep = {path: night.get(doc_id) or written for path, (doc_id, written) in deep.items()}
        for path in (PSB_PATH, AD_PATH, MM_PATH):
            for view in ("quick", "full"):
                out = (await c.get("/api/learn/doc", params={"path": path, "view": view})).json()
                assert out["as_of"] == deep.get(path, SESSION), (path, view)
        # task #723: an economy, index or tool-guide doc's figures are the pack's text, so it carries the text's own date and its meta line
        for path in ("/learn/economy/cpi-inflation", "/learn/indices/nifty-50", "/learn/tools/stock-screener"):
            out = (await c.get("/api/learn/doc", params={"path": path})).json()
            assert out["as_of"] == "2026-12-13" and out["meta"] and "kd-dot" in out["meta"], path
        psb = (await c.get("/api/learn/doc", params={"path": MM_PATH})).json()        # a team-written Quick view (not a deep report)
    g = next(s for s in psb["sections"] if s["key"] == "glance")
    assert g["kind"] == "t1_glance" and g["data"]["state"]["date"] == SESSION and "9 Dec 2026" in g["lead"]
    assert "9 Dec close" not in jsonx.dumps(g).decode()


@pg
async def test_5_the_nightly_job_stamps_the_docs_with_the_session(app, release):  # noqa: F811
    store_ = app.state.store
    await _seed(store_)
    # task #723 follow-up: a start-up sync already stamps the board's session, so the probe finds nothing to do; a new session (here the stamp
    # moved two days back, as the night before a new board) is work
    assert await loader.has_work(store_) is False
    async with store_.pool.acquire() as conn:
        await conn.execute("UPDATE doc_section SET as_of = as_of - interval '2 days' WHERE is_current AND cardinality(live_block_ids) > 0")
    assert await loader.has_work(store_) is True
    res = await loader.nightly(store_)
    assert res["status"] == "ok" and res["data_date"] == SESSION
    assert await loader.stamped(store_.pool) == date.fromisoformat(SESSION)
    assert await loader.has_work(store_) is False
    async with store_.pool.acquire() as conn:
        days = {r["d"] for r in await conn.fetch("SELECT DISTINCT (as_of AT TIME ZONE 'UTC')::date AS d FROM ai_chunk")}
        assert days == {date.fromisoformat(SESSION)}


def test_5_the_job_is_registered_after_the_sector_build_without_touching_other_jobs():
    jobs = {j.name: j for j in registry.build_jobs({})}
    j = jobs["learn-docs"]
    assert j.args == ("refresh-learn-docs",) and j.prerequisites == ("sectors",) and j.probe == "learn-docs" and j.cls == "light"
    assert "learn-docs" in registry.LIMIT_POLICY and j.what
    assert "learn-docs" in probes.build(object())
    from finlit import worker
    assert "refresh-learn-docs" in worker.build_parser()._subparsers._group_actions[0].choices
    # the jobs this rework sits beside keep their schedule, limit and retries
    s = jobs["sectors"]
    assert (s.max_runtime_min, s.max_attempts, s.priority, s.prerequisites) == (90, 5, 13, ("technicals",))
    b = jobs["breadth"]
    assert (b.max_runtime_min, b.max_attempts, b.priority, b.prerequisites) == (30, 5, 16, ("sectors",))


# ------------------------------------------------------------------------------------------------ 6. Coming up
def test_6_the_monthly_releases_follow_the_publishers_usual_days():
    rows = live.monthly_releases(date(2026, 12, 11))
    first = {}
    for r in rows:
        first.setdefault(r["kind"], r)
    assert first["cpi"]["date"] == "2026-12-14" and "November 2026" in first["cpi"]["title"]     # the 12th is a Saturday: Monday 14 Dec
    assert first["wpi"]["date"] == "2026-12-14" and "November 2026" in first["wpi"]["title"]
    assert first["trade"]["date"] == "2026-12-15"
    assert first["iip"]["date"] == "2026-12-28" and "October 2026" in first["iip"]["title"]
    assert first["gst"]["date"] == "2027-01-01" and "December 2026" in first["gst"]["title"]
    assert all(r["basis"] == "usual" for r in rows)
    assert first["cpi"]["doc"] == "/learn/economy/cpi-inflation" and first["wpi"]["doc"] == "/learn/economy/wpi-and-producer-prices"   # v44 publishes WPI


def test_6_a_date_in_finlits_economic_calendar_stands_for_the_usual_day():
    rows = live.monthly_releases(date(2026, 12, 11), {"in-cpi": [date(2027, 1, 13)]})
    jan = next(r for r in rows if r["kind"] == "cpi" and r["date"].startswith("2027-01"))
    assert jan["date"] == "2027-01-13" and jan["basis"] == "calendar"


def test_6_coming_up_holds_the_budget_the_rbi_and_every_monthly_release():
    cal = live.calendar(date(2026, 12, 11))
    kinds = {r["kind"] for r in cal["rows"]}
    assert {"cpi", "wpi", "iip", "gst", "trade", "budget", "rbi"} <= kinds
    assert [r["date"] for r in cal["rows"]] == sorted(r["date"] for r in cal["rows"])
    assert any(r["date"] == "2027-02-01" and r["kind"] == "budget" for r in cal["rows"])
    assert any(r["date"] == "2027-02-05" and r["kind"] == "rbi" for r in cal["rows"])
    assert "usual day" in cal["note"] and "are added when" not in cal["note"]


@pg
async def test_6_the_hub_reads_the_economic_calendar(app):  # noqa: F811
    await _seed(app.state.store)
    today = date.today()
    y, m = live._month_add(today.year, today.month, 1)
    usual = live.usual_day(y, m, 12, True)
    when = date.fromordinal(usual.toordinal() + 1)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM econ_events WHERE key = 'test640:cpi'")
        await conn.execute("""INSERT INTO econ_events (key, country, country_name, code, title, scheduled_at, source_id)
                              VALUES ('test640:cpi', 'IN', 'India', 'in-cpi', 'CPI (YoY)', $1::date + time '10:30', 'nasdaq-econ-calendar')""", when)
    try:
        async with new_client(app) as c:
            cal = (await c.get("/api/learn/hub")).json()["calendar"]
        row = next(r for r in cal["rows"] if r["kind"] == "cpi" and r["date"] == when.isoformat())
        assert row["basis"] == "calendar"
        assert {"cpi", "wpi", "iip", "gst", "trade"} <= {r["kind"] for r in cal["rows"]}
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM econ_events WHERE key = 'test640:cpi'")


def test_2_finlit_ai_citation_chips_never_point_at_a_held_section(held_psb):
    chips = learn_api.chips({"id": HELD_PATH, "query": "Explain 'How it makes money' in plain words"})
    assert chips == [{"to": HELD_PATH, "label": f"From {tree.by_id()[HELD]['name']}"}]
    shown = learn_api.chips({"id": HELD_PATH, "query": "Explain 'Latest results season' in plain words"})
    assert shown[0]["to"] == HELD_PATH + "#res"
