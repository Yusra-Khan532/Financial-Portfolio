"""Task #929 end to end against real Postgres and Redis: the one-answer route of the four portfolio pages (plan rules, the member's own list only, one part
failing never fails the rest, private answers), New for you with its read marks, the notes a member asked for, and the morning's worked-out answers."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.myinvest.api import status_word
from finlit.portfolio_pages import api as P
from finlit.portfolio_pages import tell as T
from finlit.portfolio_pages import warm
from finlit.portfolio_page import api as pp
from finlit.auth.mailer import ConsoleMailer
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_diversification_api import _clock, seed  # noqa: F401
from test_diversification_calc import SAMPLE
from test_mfportfolio_api import BASE, schemes  # noqa: F401  (the made-up funds, autouse)

pytestmark = pytest.mark.integration
URL, NEWS = "/api/me/portfolio-pages", "/api/me/whats-new"
MIG = Path(P.__file__).parent.parent / "migrations"
FRI, SAT = date(2026, 12, 18), date(2026, 12, 19)
SYMS = SAMPLE[:4]


@pytest.fixture(autouse=True)
async def tables(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DROP TABLE IF EXISTS whats_new_read, swot_feedback, etf_holdings, etf_books CASCADE")
        for f in ("104_etf_portfolio.sql", "109_etf_holdings_isin.sql", "172_swot_feedback.sql", "352_portfolio_pages_929.sql"):
            await conn.execute((MIG / f).read_text())
        for f in MIG.glob("*etf_book*.sql"):
            await conn.execute(f.read_text())
    await seed(app)
    async with app.state.store.pool.acquire() as conn:
        for i, s in enumerate(SYMS):
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'summary', $2, 'e', now()) "
                               "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body",
                               s, json.dumps({"quote": {"price": 100.0 * (i + 1), "changePct": [3.0, -1.0, 0.5, 0.2][i], "asOf": "2026-12-17"}}))
    yield
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", SYMS)


async def put(c, rows):
    hs = [{"id": f"h{i}", "symbol": s, "qty": q, "price": 50.0, "date": "2025-01-06", "owned": True, **kw} for i, (s, q, kw) in enumerate(rows)]
    r = await c.put("/api/me/portfolio", json={"holdings": hs})
    assert r.status_code == 200, r.text


async def pick(c, how):
    r = await c.put("/api/me/prefs", json={"portfolioNotes": how})
    assert r.status_code == 200, r.text


async def uid(app, mail):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        return await conn.fetchval("SELECT id FROM users WHERE email = $1", mail)


async def bells(app, mail):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        return [dict(r) for r in await conn.fetch("SELECT n.title, n.body, n.link FROM notifications n JOIN users u ON u.id = n.user_id WHERE u.email = $1 ORDER BY n.id", mail)]


async def test_each_page_follows_its_plan(app):  # noqa: F811
    assert (await new_client(app).get(f"{URL}/equity")).status_code == 401
    for plan, opens in (("free", ""), ("mfetf", "mf etf"), ("equity", "equity"), ("combined", "all equity mf etf"), ("gold", "all equity mf etf")):
        c = await signed_in(app, f"{plan}929@example.com", plan=plan)
        for page in ("all", "equity", "mf", "etf"):
            for r in (await c.get(f"{URL}/{page}"), await c.get(NEWS, params={"page": page})):
                assert r.status_code == (200 if page in opens.split() else 403), (plan, page, r.text)
                if r.status_code == 200:
                    assert r.headers["cache-control"] == "private, no-store"
    assert (await c.get(f"{URL}/other")).status_code == 422 and (await c.get(f"{URL}/equity", params={"part": "x"})).status_code == 422


async def test_the_first_answer_names_the_lists_the_member_has(app):  # noqa: F811
    c = await signed_in(app, "k929@example.com", plan="gold")
    assert (await c.get(f"{URL}/equity")).json()["parts"]["kinds"] == {"eq": False, "mf": False, "etf": False, "all": False}
    await put(c, [(SYMS[0], 5, {})])
    assert (await c.get(f"{URL}/equity")).json()["parts"]["kinds"] == {"eq": True, "mf": False, "etf": False, "all": False}
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO etf_holdings (user_id, symbol, qty) VALUES ($1, 'GOLDX', 3)", await uid(app, "k929@example.com"))
    for page in ("equity", "mf", "etf", "all"):
        assert (await c.get(f"{URL}/{page}")).json()["parts"]["kinds"] == {"eq": True, "mf": False, "etf": True, "all": True}, page
    assert "kinds" not in (await c.get(f"{URL}/equity", params={"part": "rest"})).json()["parts"]
    silver = await signed_in(app, "k929s@example.com", plan="mfetf")                 # a list the plan does not open is not offered
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO user_state (user_id, portfolio) VALUES ($1, $2) ON CONFLICT (user_id) DO UPDATE SET portfolio = EXCLUDED.portfolio",
                           await uid(app, "k929s@example.com"), json.dumps({"holdings": [{"id": "h0", "symbol": SYMS[0], "qty": 5, "price": 50.0, "owned": True}]}))
    assert (await silver.get(f"{URL}/mf")).json()["parts"]["kinds"] == {"eq": False, "mf": False, "etf": False, "all": False}


async def test_the_equity_page_in_two_answers_from_the_saved_list(app):  # noqa: F811
    c = await signed_in(app, "eq929@example.com", plan="gold")
    await put(c, [(SYMS[0], 10, {}), (SYMS[1], 5, {}), (SYMS[2], 4, {}), (SYMS[2], 4, {"side": "sell", "date": "2025-02-06"}), (SYMS[3], 1, {"owned": False})])
    first = (await c.get(f"{URL}/equity")).json()
    assert set(first["parts"]) == {"overview", "leadership", "facts", "kinds"} and first["failed"] == {}, first["failed"]
    assert set(first["parts"]["facts"]) == {SYMS[0], SYMS[1], SYMS[3]}       # sold in full: not in the list; added by name only: in it, with no quantity
    rest = (await c.get(f"{URL}/equity", params={"part": "rest"})).json()
    assert rest["failed"] == {}, rest["failed"]
    assert set(rest["parts"]) == {"page", "risk", "trend", "score", "changes", "dividends", "industries", "press", "whatsNew"}
    # each part is what its own route answers for the same list
    own = (await c.post("/api/portfolio/risk", json={"symbols": [SYMS[0], SYMS[1], SYMS[3]], "qty": [10, 5, None]})).json()
    assert rest["parts"]["risk"] == own and own.get("byValue") is None                # one share has no quantity: nothing is counted by value
    assert rest["parts"]["page"] == (await c.post("/api/portfolio/page", json={"symbols": [SYMS[0], SYMS[1], SYMS[3]]})).json()
    await put(c, [(SYMS[0], 10, {}), (SYMS[1], 5, {})])
    risk = (await c.get(f"{URL}/equity", params={"part": "rest"})).json()["parts"]["risk"]
    assert risk == (await c.post("/api/portfolio/risk", json={"symbols": SYMS[:2], "qty": [10, 5]})).json() and risk["byValue"] is not None


async def test_another_members_list_is_never_seen(app):  # noqa: F811
    a, b = await signed_in(app, "a929@example.com", plan="gold"), await signed_in(app, "b929@example.com", plan="gold")
    await put(a, [(SYMS[0], 10, {})])
    r = (await b.get(f"{URL}/equity")).json()
    assert not any(r["parts"].pop("kinds", {"eq": True}).values()) and r["parts"] == {} and SYMS[0] not in json.dumps(r)
    assert (await b.get(NEWS, params={"page": "equity"})).json()["items"] == []


async def test_one_part_failing_leaves_the_others(app, monkeypatch):  # noqa: F811
    c = await signed_in(app, "f929@example.com", plan="gold")
    await put(c, [(SYMS[0], 10, {}), (SYMS[1], 5, {})])

    async def broken(*_a, **_k):
        raise RuntimeError("no")
    monkeypatch.setattr(pp, "risk_page", broken)
    r = await c.get(f"{URL}/equity", params={"part": "rest"})
    assert r.status_code == 200 and list(r.json()["failed"]) == ["risk"] and r.json()["failed"]["risk"] == {"status": "error", "why": P.WHY} and "page" in r.json()["parts"]


async def test_silver_sees_what_its_plan_allows(app):  # noqa: F811
    c = await signed_in(app, "s929@example.com", plan="silver")
    await put(c, [(SYMS[0], 10, {}), (SYMS[1], 5, {})])
    r = (await c.get(f"{URL}/equity", params={"part": "rest"})).json()
    assert r["parts"]["industries"]["locked"] is True and r["parts"]["industries"]["plan"] == "gold"
    assert not any(i["k"] == "Industry" for i in r["parts"]["whatsNew"]["items"])
    own = await c.post("/api/portfolio/score", json={"items": [{"symbol": s, "qty": q} for s, q in ((SYMS[0], 10), (SYMS[1], 5))]})
    assert (r["parts"].get("score") == own.json()) if own.status_code == 200 else r["failed"]["score"]["status"] == own.json()["detail"]["status"]


async def test_funds_and_etfs_and_everything_together(app):  # noqa: F811
    c = await signed_in(app, "m929@example.com", plan="gold")
    assert (await c.post("/api/me/mf-portfolio", json={"code": BASE + 5, "units": "10", "invested": "500", "boughtOn": "2024-01-01", "pf": "main"})).status_code == 201
    await put(c, [(SYMS[0], 10, {})])
    mf = (await c.get(f"{URL}/mf")).json()
    assert set(mf["parts"]) == {"portfolio", "book", "kinds"} and mf["parts"]["portfolio"] == (await c.get("/api/me/mf-portfolio")).json()
    rest = (await c.get(f"{URL}/mf", params={"part": "rest"})).json()
    assert set(rest["parts"]) | set(rest["failed"]) == {"spread", "risk", "changes", "whatsNew"}
    etf = (await c.get(f"{URL}/etf")).json()
    assert set(etf["parts"]) == {"portfolio", "book", "kinds"} and etf["parts"]["portfolio"]["count"] == 0
    al = (await c.get(f"{URL}/all")).json()
    assert set(al["parts"]) == {"all", "mfBook", "etfBook", "kinds"}, al["failed"]
    everything = al["parts"]["all"]
    assert everything["shares"][0]["symbol"] == SYMS[0] and "scoreStatus" in everything["shares"][0]                       # change 3
    # change 7: the money page and the Mutual fund page show one Mutual Fund Score
    assert everything["health"]["funds"]["score"] == mf["parts"]["portfolio"]["summary"]["score"]["value"] == 52.0


def test_the_words_for_a_scores_state():
    assert status_word("PROVISIONAL") == "provisional" and status_word("RATED") == "rated" and status_word(None) is None


# ------------------------------------------------------------------------------------------------------------------ New for you
async def test_new_for_you_and_its_read_marks(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(P, "today_ist", lambda: FRI)
    c = await signed_in(app, "n929@example.com", plan="gold")
    await put(c, [(s, 10, {}) for s in SYMS])
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, item_date, period, dedupe) VALUES ('result', 'Results', $1, $2, 'October to December', 't929') ON CONFLICT DO NOTHING", SYMS[1], FRI + timedelta(days=20))
    try:
        got = (await c.get(NEWS, params={"page": "equity"})).json()
        kinds = {i["k"]: i for i in got["items"]}
        assert {"Your money", "Coming up"} <= set(kinds) and not any(i["read"] for i in got["items"])
        assert kinds["Your money"]["h"].endswith("carried your list on 17 Dec") and kinds["Coming up"]["st"] == ["20%", "of your shares"]
        one = kinds["Your money"]["id"]
        assert (await c.post(NEWS, json={"page": "equity", "ids": [one]})).status_code == 200
        assert (await c.post(NEWS, json={"page": "equity", "ids": [one]})).status_code == 200      # twice is fine
        again = {i["id"]: i["read"] for i in (await c.get(NEWS, params={"page": "equity"})).json()["items"]}
        assert again[one] is True and sum(again.values()) == 1
        other = await signed_in(app, "n929b@example.com", plan="gold")
        await put(other, [(s, 10, {}) for s in SYMS])
        assert not any(i["read"] for i in (await other.get(NEWS, params={"page": "equity"})).json()["items"])
        for bad in (["<b>"], ["other-1"], [], ["money-" + "x" * 200]):
            assert (await c.post(NEWS, json={"page": "equity", "ids": bad})).status_code == 422
        c.headers.pop("X-CSRF-Token")
        assert (await c.post(NEWS, json={"page": "equity", "ids": [one]})).status_code == 403
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM feed_items WHERE dedupe = 't929'")


async def test_an_etf_summary_can_be_rated(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        who = await uid(app, "none") or None
        checks = await conn.fetchval("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'swot_feedback'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%kind%'")
    assert who is None and "'etf'" in checks and "'mf'" in checks


# ------------------------------------------------------------------------------------------------------------------ Tell me
async def test_notes_go_only_to_members_who_chose_them_and_once(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(P, "today_ist", lambda: FRI)
    st = app.state.store
    who = {}
    for how in ("c", "d", "w", "n", None):
        mail = f"tell-{how or 'x'}@example.com"
        who[how] = mail
        c = await signed_in(app, mail, plan="gold")
        await put(c, [(s, 10, {}) for s in SYMS])
        if how:
            await pick(c, how)
    assert (await c.put("/api/me/prefs", json={"portfolioNotes": "hourly"})).status_code == 422
    run = lambda day: T.run(st, app.state.settings, ConsoleMailer(st.pool), "https://example.com", day)   # noqa: E731
    assert (await run(FRI))["sent"] == 1                                   # "d" only: a day's price move is not a change
    assert [len(await bells(app, who[k])) for k in ("c", "d", "w", "n", None)] == [0, 1, 0, 0, 0]
    b = (await bells(app, who["d"]))[0]
    assert b["link"] == "/my-investments" and "carried your list" in b["title"] and b["body"].endswith(T.FOOTER)
    assert (await run(FRI))["sent"] == 0 and len(await bells(app, who["d"])) == 1       # the job run twice tells it once
    assert (await run(FRI + timedelta(days=3)))["sent"] == 0                            # nothing new on Monday: the same item is not told again
    assert (await run(SAT))["sent"] == 1 and len(await bells(app, who["w"])) == 1


# ------------------------------------------------------------------------------------------------------------------ the morning's work
async def test_saved_lists_are_worked_out_ahead_without_quantities(app):  # noqa: F811
    st = app.state.store
    c = await signed_in(app, "w929@example.com", plan="gold")
    await put(c, [(SYMS[0], 123457, {}), (SYMS[1], 5, {})])
    got = await warm.run(st, app.state.settings)
    assert got["worked"] == got["lists"] == 1 and got["failed"] == 0
    from finlit.diversification import api as div
    week = div.unfinished_week(div.now_ist())
    for k in (pp.page_key(SYMS[:2], week), pp.risk_key(SYMS[:2], week)):
        body = await st.redis.get(k)
        assert body and b"123457" not in (body if isinstance(body, bytes) else body.encode()) and await st.redis.ttl(k) > 0


async def test_group_leaders_in_one_answer(app, monkeypatch):  # noqa: F811
    """Only the laggards of the member's list, each against the first share of its group; a pair without a year of prices is left out; other pages refuse it."""
    from finlit import leadership_api as la
    c = await signed_in(app, "lead929@example.com", plan="gold")
    await put(c, [(s, 5, {}) for s in SYMS])
    days = [(date(2025, 12, 12) + timedelta(weeks=i)).isoformat() for i in range(53)]
    asked = []

    async def marks(request, symbols=""):
        assert symbols.split(",") == SYMS
        return {"available": True, "rows": {SYMS[0]: {"label": "laggard"}, SYMS[1]: {"label": "leader"}, SYMS[2]: {"label": "laggard"}, SYMS[3]: None}}

    async def group(request, symbol):
        asked.append(symbol)
        return {"available": True, "peerGroup": {"name": "Pumps"}, "peers": [{"symbol": "TOPPUMP", "name": "Top Pumps", "rank": 1}, {"symbol": symbol, "name": symbol, "rank": 9}]}

    async def past(request, symbol, statement):
        n = 20 if symbol == SYMS[2] else 53
        return {"available": True, "rows": [], "series": {"dates": days[:n], "stock": [100.0 + i * (3 if symbol == "TOPPUMP" else -1) for i in range(n)]}}
    monkeypatch.setattr(la, "leadership_list", marks)
    monkeypatch.setattr(la, "leadership", group)
    monkeypatch.setattr(la, "leadership_history", past)
    r = (await c.get(f"{URL}/equity", params={"part": "leaders"})).json()
    assert asked == [SYMS[0], SYMS[2]] and not r["failed"]
    (row,) = r["parts"]["leaders"]["rows"]
    assert (row["s"], row["lead"], row["leadName"], row["group"]) == (SYMS[0], "TOPPUMP", "Top Pumps", "Pumps")
    assert row["d"] == days and row["a"][-1] == 48.0 and row["b"][-1] == 256.0
    assert (await c.get(f"{URL}/mf", params={"part": "leaders"})).status_code == 422


async def test_in_the_news_only_while_the_desk_is_open_to_the_reader(app, monkeypatch):  # noqa: F811
    """The world_desk switch decides, as on every desk route; a tip, a near spelling, a translated headline and a share of nobody's list never come."""
    from finlit.world import api as wapi, media, register, wire
    pool, now = app.state.store.pool, datetime.now(timezone.utc)
    await register.sync(pool)
    rows = [("Opens a plant in Pune", SYMS[0], "exact", False, False, 1), ("An older one", SYMS[0], "exact", False, False, 3), ("Buy it; target of Rs 1100", SYMS[1], "exact", True, False, 1),
            ("A near spelling", SYMS[1], "fuzzy", False, False, 1), ("A translated headline", SYMS[2], "exact", False, True, 1), ("Nobody here owns it", "T929ELSE", "exact", False, False, 1),
            ("Ten days old", SYMS[3], "exact", False, False, 10)]
    async with pool.acquire() as conn:
        for i, (title, sym, how, tip, tl, days) in enumerate(rows):
            await conn.execute("INSERT INTO entities (id, kind, name, source) VALUES ($1, 'company', $2, 'test') ON CONFLICT (id) DO NOTHING", f"co:{sym}", sym)
            url = f"https://example.org/t929-{i}"
            iid = await conn.fetchval("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind, tip_flag, translated, outlet, title_norm) "
                                      "VALUES ('mint-markets', $1, $2, $2, $3, $4, $5, 'media', $6, $7, 'Mint', $8) RETURNING id",
                                      wire.digest(url), url, title, wire.simhash(title), now - timedelta(days=days), tip, tl, media.norm_title(title))
            await conn.execute("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, $3, 1)", iid, f"co:{sym}", how)
    try:
        c = await signed_in(app, "news929@example.com", plan="gold")
        await put(c, [(s, 10, {}) for s in SYMS])
        on = {"is": False}

        async def desk(_store):
            return on["is"]
        monkeypatch.setattr(wapi, "desk_on", desk)
        for page in ("equity", "all"):
            on["is"] = False
            got = (await c.get(f"{URL}/{page}", params={"part": "rest"})).json()["parts"]
            assert got["press"] == {"open": False, "days": 7, "rows": []}
            on["is"] = True
            got = (await c.get(f"{URL}/{page}", params={"part": "rest"})).json()["parts"]
            assert [(r["s"], r["t"], r["o"], r["u"]) for r in got["press"]["rows"]] == [(SYMS[0], "Opens a plant in Pune", "Mint", "https://example.org/t929-0")]
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM news_items WHERE url LIKE 'https://example.org/t929-%'")
