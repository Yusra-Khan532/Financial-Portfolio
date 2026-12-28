"""Task #921 (internal links, PR A): the lists on /etfs, /superinvestors and /learn are in the server's HTML, and every page type of the sitemap can be
reached from the home page by its links. ETF names here are made up; the investors, docs and terms are the site's own."""
import html
import re
import time
from collections import Counter, deque
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import datastory, etf, fundhouses, ipoyears, p2a_flags, seo, seo_lists
from finlit.discovery import board
from finlit.learn import pack, tree
from finlit.learn.api import related
from finlit.web import mount_frontend
from test_seo import BASE, INDEX

FRONT = Path(__file__).resolve().parents[2] / "frontend" / "src"
# Page types no server page links to yet, with the part of task #921 that adds the links. Take a type off this list with its pull request.
KNOWN_GAPS: dict = {}


def rows(n=369):
    cats = [*etf.CATEGORIES, None]
    return [{"symbol": f"ZETF{i:03d}", "display_name": f"Example House Nifty Example Index Exchange Traded Fund {i:03d}", "category": cats[i % len(cats)]} for i in range(n)]


def links(body: str) -> list:
    main = re.search(r'<main data-seo.*?</main>', body, re.S)
    return [html.unescape(x).split("#")[0].split("?")[0] for x in re.findall(r'href="(/[^"]*)"', main.group(0) if main else "")]


class Redis:
    def __init__(self, raw=None):
        self.raw, self.reads = raw, 0

    async def get(self, key):
        self.reads += 1
        return self.raw if key == etf.ALL_KEY else None


class NoDatabase:
    def acquire(self):
        raise AssertionError("a list never asks the database")


def app_of(redis=None, cache=None):
    state = SimpleNamespace(store=SimpleNamespace(redis=redis or Redis(), pool=NoDatabase()), etf_cache=cache)
    return SimpleNamespace(state=state)


@pytest.fixture(autouse=True)
def _switch(monkeypatch):
    p2a_flags.reset()
    monkeypatch.setitem(p2a_flags._flags, "learn_docs", (time.monotonic() + 3600, True))
    yield
    p2a_flags.reset()


# ---------------------------------------------------------------- the lists
def test_every_etf_is_listed_once_under_its_category_and_the_page_stays_small():
    text = seo_lists.etfs_html(rows())
    r = seo.render_static(BASE, "etfs", text)
    got = Counter(x for x in links(r.body) if x.startswith("/etfs/"))
    assert len(got) == 369 and set(got.values()) == {1}
    assert len(r.body.encode()) < 150_000
    heads = re.findall(r"<h3>(.*?)</h3>", text)
    assert heads[-1] == "Not classified" and heads[:-1] == sorted(heads[:-1], key=str.lower) and "Nifty 50" in heads
    one = seo_lists.etfs_html([{"symbol": "M&MX", "display_name": "A <b> Fund", "category": "nope"}, {"symbol": "ABC", "display_name": None, "category": None}])
    assert '<a href="/etfs/M%26MX">A &lt;b&gt; Fund (M&amp;MX)</a>' in one and '<a href="/etfs/ABC">ABC</a>' in one
    assert seo_lists.etfs_html([]) == ""


def test_the_tracked_investors_are_the_same_list_for_people_and_crawlers():
    text = seo_lists.investors_html()
    server = re.findall(r'<a href="/superinvestors/([a-z0-9-]+)">(.*?)</a>', text)
    src = (FRONT / "superinvestors" / "trackedNames.ts").read_text(encoding="utf-8")
    page = re.findall(r'^  \["([^"]+)", "([^"]+)"\],$', src, re.M)
    assert [(k, html.unescape(n)) for k, n in server] == page and {k for k, _ in page} == set(seo.tracked_keys())
    for words in (seo_lists.TRACKED_HEADING, seo_lists.TRACKED_LINE):
        assert f'"{words}"' in src
    assert "₹" not in text and not re.search(r"\d", re.sub(r"<[^>]+>|&#x27;", "", text))                    # names only: no figure of the Gold page


def test_the_learn_hub_lists_every_published_doc_once():
    text = seo_lists.learn_html()
    got = Counter(re.findall(r'href="([^"]+)"', text))
    assert set(got) == {d["slug"] for d in tree.phase1() if not d.get("canonical")} and set(got.values()) == {1}
    assert len(seo.render_static(BASE, "learn", text).body.encode()) < 150_000


def test_the_academy_lists_every_lesson_and_tool_and_the_glossary_every_topic():
    text = seo_lists.fno_html()
    assert {x.rsplit("/", 1)[1] for x in re.findall(r'href="([^"]+)"', text)} == set(seo.fno_slugs())       # the Greeks explorer had no link at all
    text = seo_lists.glossary_html()
    topics = {t["topic"] for t in seo.TERMS.values()}
    assert text.count("<h3>") == len(topics) and all(f"<h3>{html.escape(k)} (" in text for k in topics)
    assert len(seo.render_static(BASE, "glossary", text).body.encode()) < 150_000


# ---------------------------------------------------------------- where they come from
async def test_the_etf_list_comes_from_the_held_copy_never_the_database():
    packed = etf._pack_rows(rows(3))
    fresh = {"at": time.time(), "rows": rows(2)}
    app = app_of(Redis(packed), fresh)
    assert len(await etf.held_rows(app)) == 2 and app.state.store.redis.reads == 0          # this process's own copy first
    app = app_of(Redis(packed), {"at": time.time() - 7200, "rows": rows(2)})
    assert len(await etf.held_rows(app)) == 3                                             # an old one gives way to the nightly job's
    app = app_of(Redis(), {"at": time.time() - 7200, "rows": rows(2)})
    assert len(await etf.held_rows(app)) == 2 and await etf.held_rows(app_of()) is None


async def test_a_list_is_kept_and_a_missing_one_is_asked_again():
    app = app_of(Redis(etf._pack_rows(rows(3))))
    first = await seo_lists.of(app, "etfs")
    assert first.count("/etfs/") == 3 and await seo_lists.of(app, "etfs") is first and app.state.store.redis.reads == 1
    app = app_of()
    assert await seo_lists.of(app, "etfs") == "" and await seo_lists.of(app, "etfs") == "" and app.state.store.redis.reads == 2
    assert await seo_lists.of(app, "screener") == ""


async def test_no_doc_is_listed_while_the_learn_switch_is_off(monkeypatch):
    monkeypatch.setitem(p2a_flags._flags, "learn_docs", (time.monotonic() + 3600, False))
    assert await seo_lists.of(app_of(), "learn") == ""


def learn_expected() -> set:
    """Every address /learn must link, from the doc list itself (no count kept here to go stale): each doc the loader writes live (phase 1),
    the pack's pages and the repo's concept docs (learn/data/concepts/, B42 onwards), at the address the hub serves it at (a single-child
    sub-industry is its industry's page, so the two share one address). A draft (D45, Connect AI assistants, unpublished 21 Dec 2026) is not."""
    from finlit.learn.api import _hub_to
    return {_hub_to(d) for d in tree.phase1()}


def test_every_live_doc_has_a_hub_address_and_every_concept_doc_its_own_and_a_draft_none():
    from finlit.learn.api import _hub_to
    assert all(_hub_to(d) for d in tree.phase1())
    assert all(not _hub_to(d) for d in tree.doc_list() if d not in tree.phase1())
    concepts = [tree.by_id()[i] for i in pack.concept_files()]
    assert concepts and len({_hub_to(d) for d in concepts}) == len(concepts)


LEARN_LISTED = len(learn_expected())


async def test_the_pages_are_served_with_their_lists_and_without_them_when_not_at_hand(tmp_path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    app.state.settings = SimpleNamespace(public_site_url=BASE)
    app.state.store = app_of(Redis(etf._pack_rows(rows(5)))).state.store
    assert mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        for path, a, n in (("/etfs", "/etfs/ZETF004", 5), ("/superinvestors", "/superinvestors/radhakishan-damani", 26), ("/learn", "/learn/tools/", LEARN_LISTED)):
            r = await c.get(path)
            assert r.status_code == 200 and a in r.text, path
            kinds = [x for x in links(r.text) if (tree.by_slug().get(x) if path == "/learn" else x.startswith(path + "/"))]
            assert len(set(kinds)) == n, (path, len(set(kinds)))
            if path == "/learn":          # strict both ways: every doc the loader writes is linked, and nothing else is
                assert set(kinds) == learn_expected(), (sorted(learn_expected() - set(kinds))[:5], sorted(set(kinds) - learn_expected())[:5])
        app.state.store.redis.raw, app.state.seo_lists = None, None
        r = await c.get("/etfs")
        assert r.status_code == 200 and "<h1>" in r.text and "/etfs/ZETF004" not in r.text


# ---------------------------------------------------------------- the walk: every page type of the sitemap from "/"
THEMES = {"solar-technology": {"label": "Solar Technology", "broad": False, "n": 20}, "nuclear-energy": {"label": "Nuclear Energy", "broad": False, "n": 1}}
LEVELS = board.sector_pages({"rows": [{"s": f"ZZ{i}", "n": f"Example {i} Ltd", "th": "Solar Technology", "st": "Operating", "mac": "Industrials", "sc": "Capital Goods" if i < 14 else "Construction",
                                       "ind": ("Electrical Equipment" if i < 7 else "Industrial Products") if i < 14 else "Construction"} for i in range(20)], "themes": []})
GROUPS = {k: {"label": label, "search": k not in board.GROUPS_NOT_FOR_SEARCH, "days": 90, "n": 6, "filings": 9, "latest": [], "sectors": [("Industrials", 6)], "companies": []} for k, label in board.GROUPS.items()}
TOPICS = {g.split("/")[1]: {"label": g, "n": 6, "figures": 2, "tones": {}, "keywords": [], "verify": [], "sectors": [], "from": None, "to": None} for g in seo.discover_groups() if g.startswith("calls/")}
VIEWS = {"changes": lambda: seo.render_changes(BASE, GROUPS), "sectors": lambda: seo.render_sectors_view(BASE, LEVELS),
         "calls": lambda: seo.render_calls(BASE, {"companies": 6, "days": 400, "newest": None, "topics": TOPICS}),
         **{f"changes/{k}": (lambda k=k: seo.render_group(BASE, k, GROUPS[k], LEVELS)) for k in GROUPS}, **{f"calls/{k}": (lambda k=k: seo.render_topic(BASE, k, TOPICS[k], LEVELS)) for k in TOPICS}}
HOUSES = fundhouses.houses_of([{"code": 119551, "name": "EXAMPLE BANKING AND PSU DEBT FUND", "amc": "Example Mutual Fund", "category": "Debt Scheme - Banking and PSU Fund"}])
YEARS = ipoyears.years_of([{"id": 1913, "name": "Example Pumps", "board": "sme", "status": "listed", "openDate": "2025-11-03", "closeDate": "2025-11-05", "listingDate": "2025-11-10"}])
COMPANIES = [("TCS", "Tata Consultancy Services Ltd", "IT"), ("500001", "Example Ltd", None)]


def rendered(path: str):
    """The server's page at `path`, from the code that serves it, with sample data where a page needs some. None for an address the walk does not open."""
    p = seo.clean(path)
    head, _, value = p.partition("/")
    if p == "companies" or head == "companies":
        return seo.render_directory(BASE, value or None, seo.bucket(COMPANIES))
    if p == seo.DATA_STORIES:
        return seo.render_data_stories(BASE, {s.slug: date(2026, 12, 21) for s in datastory.STORIES})
    if p.startswith("funds/house/"):
        return seo.render_fund_house(BASE, HOUSES[p.rsplit("/", 1)[1]])
    if p.startswith("ipo/year/"):
        return seo.render_ipo_year(BASE, value.split("/")[1], YEARS)
    if p in seo.PUBLIC:
        lists = {"ipo": lambda: seo_lists.years_html(YEARS), "funds": lambda: seo_lists.houses_html(fundhouses.brief(HOUSES)), "etfs": lambda: seo_lists.etfs_html(rows(3)), "superinvestors": seo_lists.investors_html, "learn": seo_lists.learn_html,
                 "learn/fno-academy": seo_lists.fno_html, "glossary": seo_lists.glossary_html, "discover": lambda: seo_lists.themes_html(THEMES) + seo_lists.sectors_html(LEVELS) + seo_lists.VIEWS_HTML}
        return seo.render_static(BASE, p, lists[p]() if p in lists else "")
    if seo.SECTOR_PAGE.match(p):
        return seo.render_sector_page(BASE, value, LEVELS, THEMES)
    if p.startswith("discover/") and value in VIEWS:
        return VIEWS[value]()
    if head == "stocks":
        return seo.render_company(BASE, value, value, None)
    if head == "glossary":
        return seo.render_term(BASE, value)
    if p.startswith("learn/paths/"):
        return seo.render_learning_path(BASE, value.split("/")[1])
    if p.startswith("learn/fno-academy/"):
        return seo.render_fno(BASE, value.split("/")[1])
    if seo.LEARN_DOC.match(p):
        d = tree.by_slug().get("/" + p)
        return seo.render_learn_doc(BASE, {"to": "/" + p, "title": d["name"], "sections": [], "related": related(d)}) if d else None
    if head == "blog":
        a = seo.blog_article(value)
        return seo.render_blog_article(BASE, a) if a else None
    return None


def walk() -> set:
    seen, todo = {"/"}, deque(["/"])
    while todo:
        r = rendered(todo.popleft())
        for x in links(r.body) if r else []:
            x = x.rstrip("/") or "/"
            if x not in seen:
                seen.add(x)
                todo.append(x)
    return seen


def kind(path: str) -> str:
    parts = path.strip("/").split("/")
    if path.startswith("/funds/house/"):
        return "funds/house"
    if path.startswith("/ipo/year/"):
        return "ipo/year"
    return parts[0] if len(parts) > 1 and parts[0] in ("stocks", "funds", "etfs", "ipo", "superinvestors", "glossary", "companies", "blog") else "/".join(parts[:2])


def test_every_page_type_of_the_sitemap_is_reached_by_links_from_the_home_page():
    learn = tuple(d["slug"] for d in tree.phase1() if not d.get("canonical"))
    day = date(2026, 12, 21)
    letters = tuple(k for k in seo.DIR_LETTERS if seo.bucket(COMPANIES).get(k))
    import inspect
    dated = "written" in inspect.signature(getattr(seo, "sitemap_rows", seo.sitemap_xml)).parameters      # task #664 part 2 dates funds and docs
    xml = seo.sitemap_xml(BASE, [(s, day) for s, _, _ in COMPANIES], day, letters, funds=((119551, day),) if dated else (119551,),
                          learn=tuple((x, day) for x in learn) if dated else learn, etfs=tuple((r["symbol"], day) for r in rows(3)), ipos=((1913, day),),
                          stories={s.slug: day for s in datastory.STORIES}, themes=tuple((s, day) for s, t in THEMES.items() if seo.theme_indexed(t)),
                          sectors=tuple((k, day) for k, s in LEVELS.items() if seo.sector_indexed(s)),
                          views=tuple((k, day) for k in seo.discover_looked_up() if k.split("/")[-1] not in board.GROUPS_NOT_FOR_SEARCH))
    listed = [html.unescape(u).removeprefix(BASE) or "/" for u in re.findall(r"<loc>([^<]+)</loc>", xml)]
    assert len(listed) > 1500 and any(x.startswith("/funds/") for x in listed) and any(x.startswith("/ipo/") for x in listed)
    seen = walk()
    missed: dict = {}
    for x in listed:
        if (x.rstrip("/") or "/") not in seen:
            missed.setdefault(kind(x), []).append(x)
    new = {k: v[:3] for k, v in missed.items() if k not in KNOWN_GAPS}
    assert new == {}, f"no server page links to these sitemap addresses: {new}. List them on their hub (finlit/seo_lists.py) or link them from a page."
    fixed = set(KNOWN_GAPS) - set(missed)
    assert not fixed, f"now linked: take {fixed} off KNOWN_GAPS"
