"""Task #932: a company kept under an old symbol and its current one is one company with one address (finlit/renames.py). The companies are made up."""
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import renames, seo, web
from finlit.renames import formerly, moved_path, settle
from finlit.store import _search_body
from finlit.web import mount_frontend
from test_seo import BASE, INDEX


def row(symbol, name="Made Up Ltd", nse=None, bse=None, isin=None, known=None, code=None, reported=True):
    """A company row as renames.SQL gives it: `isin` its ISIN on NSE today, `bse` the ISIN of a BSE code, `known` the one fund files gave."""
    return {"symbol": symbol, "name": name, "nse_code": nse, "bse_code": code, "reported": reported,
            "nse": [isin] if isin else None, "bse": [bse] if bse else None, "known": [known] if known else None}


def change(old, new, day="2026-11-02"):
    return {"old": old, "new": new, "date": day}


A, B = "INE111A01011", "INE222B01022"          # two issuers
A2 = "INE111A01029"                            # the first issuer's share after a split


def now(rows, changes=(), names=()):
    return {o: m.now for o, m in settle(rows, changes, names)[0].items()}


@pytest.mark.parametrize("old,names", [
    (row("OLDCO", nse="NEWCO", name="Before Ltd"), ()),                                       # the listing already gives the new NSE code
    (row("OLDCO", code="500001", name="Before Ltd"), ()),                                     # the same BSE code
    (row("OLDCO", name="Made Up Limited"), ()),                                               # the same name, written another way
    (row("OLDCO", known=A2, name="Before Ltd"), ()),                                          # the same issuer in the ISIN
    (row("OLDCO", name="Before Ltd"), ({"symbol": "NEWCO", "old": "Before Limited", "new": "Made Up Limited"},)),       # NSE's list of name changes
])
def test_a_rename_in_nse_s_list_with_one_more_sign_moves(old, names):
    moves, doubts = settle([old, row("NEWCO", isin=A, code="500001")], [change("OLDCO", "NEWCO")], names)
    assert moves == {"OLDCO": renames.Move("NEWCO", "nse", "2026-11-02")} and not doubts


def test_a_bse_company_that_came_to_nse_moves_by_its_isin():
    moves, doubts = settle([row("599999", bse=A), row("CAMENSE", isin=A, code="599999")], [])
    assert moves == {"599999": renames.Move("CAMENSE", "isin", None)} and not doubts
    assert formerly(moves, "CAMENSE") == []                     # its BSE code is no former symbol: it is its code on BSE today


def test_a_second_share_of_the_same_company_is_not_an_old_symbol():
    """GATECH and GATECHDVR: one name, one issuer, both trade."""
    rows = [row("GATECH", "Gacm Ltd", isin="INE224E01028", nse="GATECH"), row("GATECHDVR", "Gacm Ltd", isin="INE224E01036", nse="GATECHDVR")]
    assert settle(rows, []) == ({}, {})
    assert settle(rows, [change("GATECHDVR", "GATECH")])[0] == {}         # not even with a line in the list: it trades


def test_a_demerger_leaves_both_companies():
    rows = [row("PARENT", "Parent Ltd", isin=A), row("CHILD", "Child Ltd", isin=B)]
    assert settle(rows, []) == ({}, {}) and now(rows, [change("PARENT", "CHILD")]) == {}


def test_a_merger_into_another_company_is_not_a_rename():
    into = row("BIGCO", "Big Ltd", isin=B, code="500002")
    gone = row("GONE", "Gone Ltd", known=A, code="500001")
    assert settle([gone, into], []) == ({}, {})                                                    # NSE's list does not have it
    moves, doubts = settle([gone, into], [change("GONE", "BIGCO")])
    assert not moves and "two issuers" in doubts["GONE"]
    moves, doubts = settle([{**gone, "known": None}, into], [change("GONE", "BIGCO")])             # no ISIN known: the list alone is not enough
    assert not moves and "nothing else shows" in doubts["GONE"]


def test_a_symbol_another_company_uses_now_or_took_later_is_left_alone():
    later = row("USED", "Second Owner Ltd", isin=B)
    assert now([later, row("NEWCO", isin=A)], [change("USED", "NEWCO")]) == {}                       # it trades: it is the second owner's
    moves, doubts = settle([row("USED", "Second Owner Ltd", nse="NEWCO"), row("NEWCO", isin=A)],
                           [change("USED", "NEWCO", "2020-01-01"), change("OTHER", "USED", "2024-01-01")])
    assert not moves and "took this symbol later" in doubts["USED"]


def test_a_chain_ends_at_the_last_symbol():
    rows = [row("AAA", code="500001"), row("BBB", code="500001"), row("CCC", isin=A, code="500001")]
    lines = [change("AAA", "BBB", "2020-01-01"), change("BBB", "CCC", "2025-01-01")]
    moves, doubts = settle(rows, lines)
    assert {o: m.now for o, m in moves.items()} == {"AAA": "CCC", "BBB": "CCC"} and not doubts
    assert formerly(moves, "CCC") == ["BBB", "AAA"]
    assert now([rows[0], rows[2]], lines) == {"AAA": "CCC"}                                          # the middle one need not be stored


def test_a_circle_two_candidates_and_missing_lists_move_nothing():
    rows = [row("AAA", code="500001"), row("BBB", code="500001"), row("CCC", isin=A, code="500001")]
    moves, doubts = settle(rows, [change("AAA", "BBB", "2020-01-01"), change("BBB", "AAA", "2021-01-01")])
    assert not moves and set(doubts) == {"AAA", "BBB"}
    moves, doubts = settle(rows, [change("AAA", "BBB"), change("AAA", "CCC")])
    assert "AAA" not in moves and "two new symbols" in doubts["AAA"]
    moves, doubts = settle([row("AAA", code="500001"), row("CCC", code="500001")], [change("AAA", "CCC")])       # the instrument list did not load
    assert not moves and "empty" in doubts["*"]
    assert settle([], []) == ({}, {})


def test_two_companies_for_one_bse_code_move_nothing():
    moves, doubts = settle([row("599999", bse=A), row("ONE", isin=A), row("TWO", isin=A)], [])
    assert not moves and "more than one" in doubts["599999"]
    moves, doubts = settle([row("599999", bse=A), row("ONE", isin=A), row("TWO", isin=B, code="599999")], [])
    assert not moves and "more than one" in doubts["599999"]
    moves, doubts = settle([row("599999", bse=A), row("ONE", isin=B, code="599999")], [])           # the code agrees, the ISIN does not
    assert not moves and "one ISIN" in doubts["599999"]


def test_nothing_moves_to_a_company_without_a_report_or_out_of_trade():
    old, new = row("OLDCO", code="500001"), row("NEWCO", isin=A, code="500001")
    moves, doubts = settle([old, {**new, "reported": False}], [change("OLDCO", "NEWCO")])
    assert not moves and "no report yet" in doubts["OLDCO"]
    moves, doubts = settle([row("599999", bse=A), {**new, "reported": False}], [])
    assert not moves and "no report yet" in doubts["599999"]
    moves, doubts = settle([old, {**new, "nse": None}, row("THIRD", isin=B)], [change("OLDCO", "NEWCO")])
    assert not moves and "does not trade" in doubts["OLDCO"]


def test_without_nse_s_list_only_the_issuer_will_do():
    new = row("NEWCO", isin=A, code="500001")
    moves, _ = settle([row("OLDCO", nse="NEWCO", known=A2), new], [])
    assert moves == {"OLDCO": renames.Move("NEWCO", "isin", None)}
    moves, doubts = settle([row("OLDCO", nse="NEWCO", code="500001"), new], [])
    assert not moves and "no ISIN shows" in doubts["OLDCO"]


def test_the_page_s_address_keeps_what_follows_the_symbol():
    moves = {"OLD&CO": renames.Move("NEWCO", "nse", None)}
    for asked, to in (("stocks/OLD&CO", "stocks/NEWCO"), ("stocks/old&co/results", "stocks/NEWCO/results"), ("prism/OLD&CO", "prism/NEWCO"),
                      ("research/stress-lab/OLD&CO", "research/stress-lab/NEWCO"), ("stocks/NEWCO", None), ("etfs/OLD&CO", None), ("stocks", None)):
        assert moved_path(moves, asked) == to, asked


def test_the_search_list_says_which_symbols_are_old_and_keeps_their_rows():
    r = {"symbol": "OLDCO", "name": "Made Up Ltd", "nse_code": None, "bse_code": None, "ready": True, "sector": None, "mcap": None, "isin": "", "bse_id": None}
    rows = [r, {**r, "symbol": "NEWCO"}]
    data = json.loads(_search_body(rows, {"OLDCO": "NEWCO"})[0])
    assert data["was"] == {"OLDCO": "NEWCO"} and [x[0] for x in data["rows"]] == ["OLDCO", "NEWCO"]      # a saved old symbol is still looked up
    assert "was" not in json.loads(_search_body(rows)[0])


# ---------------------------------------------------------------- the pages
MOVES = {"OLDCO": renames.Move("NEW&CO", "nse", "2026-11-02"), "599999": renames.Move("NEW&CO", "isin", None)}


@pytest.fixture
def site(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(INDEX)
    seo._cache.clear()

    async def company(app, symbol):
        return ("Made Up Ltd", None) if symbol.upper() in ("OLDCO", "599999", "NEW&CO", "TCS") else None
    monkeypatch.setattr(web.seofacts, "page", company)

    def make(moves=MOVES):
        async def held(app):
            return moves
        monkeypatch.setattr(renames, "held", held)
        app = FastAPI()
        app.state.settings, app.state.store = SimpleNamespace(public_site_url=BASE), SimpleNamespace(pool=None)
        assert mount_frontend(app, tmp_path)
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test")
    yield make
    seo._cache.clear()


async def test_an_old_address_answers_one_301_to_the_current_page(site):
    async with site() as c:
        for asked, to in (("/stocks/OLDCO", "/stocks/NEW&CO"), ("/stocks/oldco/?tab=peers&q=a%20b", "/stocks/NEW&CO?tab=peers&q=a%20b"), ("/Stocks//599999", "/stocks/NEW&CO"),
                          ("/stocks/OLDCO.md", "/stocks/NEW&CO.md"), ("/share/stocks/OLDCO.png?v=1", "/share/stocks/NEW&CO.png?v=1"),
                          ("/prism/OLDCO", "/prism/NEW&CO"), ("/timeline/OLDCO", "/timeline/NEW&CO")):
            r = await c.get(asked)
            assert (r.status_code, r.headers.get("location")) == (301, to), asked
            assert "s-maxage" in r.headers["cache-control"]
            assert (await c.head(asked)).status_code == 301, asked
        for page in ("/stocks/NEW&CO", "/stocks/TCS"):
            assert (await c.get(page)).status_code == 200, page


async def test_with_nothing_known_every_page_is_served_as_before(site):
    async with site({}) as c:
        assert (await c.get("/stocks/OLDCO")).status_code == 200 and (await c.get("/stocks/599999")).status_code == 200


def test_the_company_page_says_its_former_symbol_in_words_and_data():
    page = seo.render_company(BASE, "NEWCO", "Made Up Ltd", None, {"formerly": ["OLDCO", "OLDER"]})
    assert "It formerly traded as OLDCO and OLDER." in page.body and '"OLDCO"' in page.head
    assert "formerly" not in seo.render_company(BASE, "NEWCO", "Made Up Ltd", None, {}).body


async def test_a_failed_read_serves_the_older_answer_and_never_raises(caplog):
    class Pool:
        def acquire(self):
            raise RuntimeError("database away")
    app = SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(pool=Pool())))
    assert await renames.held(app) == {}                                     # nothing yet: pages as before
    app.state.renames = (0.0, MOVES)                                         # a stale answer
    assert await renames.held(app) == MOVES
    await app.state.renames_task
    assert app.state.renames[1] == MOVES and app.state.renames_task is None  # kept, and asked again only after RETRY_S


async def test_doubts_are_logged_once_per_change(caplog):
    caplog.set_level("INFO", "finlit.renames")
    app = SimpleNamespace(state=SimpleNamespace())
    for _ in range(2):
        renames._note(app, MOVES, {"X": "a circle"})
    assert len([r for r in caplog.records if "X is left as it is" in r.getMessage()]) == 1


# ---------------------------------------------------------------- real Postgres and Redis
from test_integration import _ingest, api, ingested, make_settings, store  # noqa: E402,F401

pg = pytest.mark.integration


async def _old_reliance(st):
    """RELIANCE of the fixtures, stored a second time under an old symbol and once more under its BSE code."""
    async with st.pool.acquire() as conn:
        for sym, code in (("OLDREL", "500325"), ("500325", "500325")):
            await conn.execute("INSERT INTO companies (symbol, name, bse_code) VALUES ($1, 'Reliance Industries Ltd', $2) ON CONFLICT (symbol) DO NOTHING", sym, code)
        await conn.execute("UPDATE companies SET bse_code = '500325' WHERE symbol = 'RELIANCE'")
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin) VALUES ($1, $2, $3, 'INE002A01018')",
                               [("NSE", "2885", "RELIANCE"), ("BSE", "500325", "RELIANCE")])
        await conn.execute("INSERT INTO world_meta (key, value) VALUES ('nse_symbol_changes', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                           json.dumps([change("OLDREL", "RELIANCE", "2024-05-06")]))


@pg
async def test_the_stored_lists_give_the_moves(ingested):  # noqa: F811
    await _old_reliance(ingested)
    async with ingested.pool.acquire() as conn:
        moves, doubts = await renames.read(conn)
        assert moves == {"OLDREL": renames.Move("RELIANCE", "nse", "2024-05-06"), "500325": renames.Move("RELIANCE", "isin", None)}
        assert set(doubts) <= {"GATECHDVR"}                                  # a second share of the fixtures: left alone, never moved
        await conn.execute("DELETE FROM scores WHERE symbol = 'RELIANCE'")
        assert (await renames.read(conn))[0] == {}                           # no report under the current symbol yet
        await conn.execute("DELETE FROM world_meta")
        assert (await renames.read(conn))[0] == {}


@pg
async def test_the_api_answers_an_old_symbol_with_the_current_company(api, ingested):  # noqa: F811
    await _old_reliance(ingested)
    app = api._transport.app
    app.state.renames = None
    await renames.held(app)
    for old in ("oldrel", "500325"):
        r = await api.get(f"/api/stocks/{old}")
        assert r.status_code == 200 and r.json()["meta"]["symbol"] == "RELIANCE" and r.json()["meta"]["formerly"] == ["OLDREL"], old
    assert (await api.get("/api/stocks/RELIANCE", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    a, b = [await api.get(f"/api/batch/stocks/{s}/sections?names=ratios") for s in ("OLDREL", "RELIANCE")]
    assert a.status_code == b.status_code and a.content == b.content
    data = json.loads((await ingested.search_index())[0])
    assert data["was"] == {"OLDREL": "RELIANCE", "500325": "RELIANCE"}


@pg
async def test_the_a_to_z_and_the_sitemap_list_a_company_once(ingested, tmp_path):  # noqa: F811
    await _old_reliance(ingested)
    (tmp_path / "index.html").write_text(INDEX)
    seo._cache.clear()
    app = FastAPI()
    app.state.settings, app.state.store = make_settings(public_site_url=BASE), ingested
    assert mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        letter = (await c.get("/companies/r")).text
        assert "/stocks/RELIANCE" in letter and "OLDREL" not in letter and "/stocks/500325" not in letter
        index = (await c.get("/sitemap.xml")).text
        import re
        every = "".join([(await c.get(u.removeprefix(BASE))).text for u in re.findall(r"<loc>([^<]+)</loc>", index)])
        assert f"{BASE}/stocks/RELIANCE<" in every and "OLDREL" not in every and "stocks/500325" not in every
        r = await c.get("/stocks/500325?tab=peers")
        assert (r.status_code, r.headers["location"]) == (301, "/stocks/RELIANCE?tab=peers")
    seo._cache.clear()
