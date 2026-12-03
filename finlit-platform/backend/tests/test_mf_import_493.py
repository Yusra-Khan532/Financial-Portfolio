"""Task #493 (developer file 42, 1 Dec 2026): the MF portfolio's statement import and platforms, against real Postgres.

A1: saving the platform list never deletes or moves a line (it once wiped every fund an import had filed under "main" as soon as a platform was created);
removing a platform asks to move or delete its lines and says how many. A2: import, Add, Add several, edit and Record a sale name a platform that is in the
list; a missing or unknown one is refused. A3: the import says what changed. B1: a holdings summary's date is the first purchase date, not a buy date.
B2, C1, B4: "already held" only where the fund has units; the same folio in another platform, and a folio-less row that may be a folio held elsewhere, are named.
A4: migration 163 puts lines outside a member's list into a "My funds" platform; nothing is deleted."""

from pathlib import Path

import pytest

from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, URL, schemes  # noqa: F401

pytestmark = pytest.mark.integration
BOOK = URL + "/book"
MIG = Path(__file__).parent.parent / "finlit" / "migrations" / "163_mf_book_lines.sql"


async def commit(c, items, pf, **kw):
    return await c.post(f"{URL}/import-commit", json={"items": items, "pf": pf, **kw})


async def lines(app, email):
    async with app.state.store.pool.acquire() as conn:
        return [dict(r) for r in await conn.fetch("SELECT h.code, h.folio, l.pf, l.units, l.bought_on, h.first_bought FROM mf_holding_lots l JOIN mf_holdings h ON h.id = l.holding_id "
                                                   "JOIN users u ON u.id = h.user_id WHERE u.email = $1 ORDER BY h.code, l.pf", email)]


async def test_a1_creating_a_platform_never_wipes_the_funds_already_imported(app):
    """The live fault, step by step: a member with a platform list imports 4 funds, then creates a platform. Before: the PUT /book deleted every line."""
    c = await signed_in(app, "a1@example.com", plan="silver")
    assert (await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}]})).status_code == 200
    items = [{"code": BASE + n, "folio": "", "units": 10 + n} for n in (1, 2, 3, 5)]
    r = await commit(c, items, "groww")
    assert r.status_code == 201 and r.json()["added"] == 4 and r.json()["pf"] == "groww"
    r = await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}, {"id": "zerodha", "name": "TEST Zerodha Coin"}]})
    assert r.status_code == 200 and r.json()["removedLines"] == 0
    held = await lines(app, "a1@example.com")
    assert len(held) == 4 and {x["pf"] for x in held} == {"groww"}                 # every unit is still there, in the platform chosen
    # renaming is a list save too: nothing moves
    await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww (mine)"}, {"id": "zerodha", "name": "TEST Zerodha Coin"}]})
    assert len(await lines(app, "a1@example.com")) == 4
    v = (await c.get(URL + "?pf=groww")).json()
    assert v["count"] == 4 and all(h["units"] for h in v["holdings"])


async def test_a1_a_platform_that_holds_funds_is_removed_only_by_moving_or_deleting_them(app):
    c = await signed_in(app, "a1b@example.com", plan="silver")
    await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}, {"id": "coin", "name": "Coin"}]})
    await commit(c, [{"code": BASE + 1, "folio": "1", "units": 5}, {"code": BASE + 2, "folio": "2", "units": 6}], "coin")
    await commit(c, [{"code": BASE + 3, "folio": "3", "units": 7}], "groww")
    r = await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}]})          # the old way: leave it out of the list
    assert r.status_code == 409 and r.json()["detail"]["status"] == "portfolio_not_empty" and "2 lines" in r.json()["detail"]["detail"]
    assert len(await lines(app, "a1b@example.com")) == 3
    r = await c.post(BOOK + "/remove", json={"id": "coin", "then": "move", "to": "groww"})
    assert r.status_code == 200 and r.json()["movedLines"] == 2 and len(r.json()["funds"]) == 2
    assert {x["pf"] for x in await lines(app, "a1b@example.com")} == {"groww"}
    assert [a["id"] for a in (await c.get(BOOK)).json()["portfolios"]] == ["groww"]
    # delete: the platform's lines go, and a fund left with no line anywhere goes with them; the answer says how many
    await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}, {"id": "kuv", "name": "Kuvera"}]})
    await commit(c, [{"code": BASE + 5, "folio": "9", "units": 1}], "kuv")
    r = await c.post(BOOK + "/remove", json={"id": "kuv", "then": "delete"})
    assert r.json()["deletedLines"] == 1 and r.json()["removedFunds"] == 1 and r.json()["funds"] == ["Delta Small Cap Fund - Direct Plan - Growth"]
    assert len(await lines(app, "a1b@example.com")) == 3
    assert (await c.post(BOOK + "/remove", json={"id": "groww", "then": "move", "to": "nope"})).status_code == 422
    assert (await c.post(BOOK + "/remove", json={"id": "nope", "then": "delete"})).status_code == 404


async def test_a2_every_write_names_a_platform_in_the_list(app):
    c = await signed_in(app, "a2@example.com", plan="silver")
    await c.put(BOOK, json={"portfolios": [{"id": "zerodha", "name": "Zerodha"}, {"id": "groww", "name": "Groww"}]})
    item = [{"code": BASE + 1, "folio": "", "units": 3}]
    assert (await c.post(f"{URL}/import-commit", json={"items": item})).status_code == 422                     # no platform: refused
    r = await commit(c, item, "main")                                                                         # "main" is not in this list
    assert r.status_code == 422 and r.json()["detail"]["status"] == "unknown_portfolio"
    assert (await commit(c, item, "zerodha")).status_code == 201
    assert [x["pf"] for x in await lines(app, "a2@example.com")] == ["zerodha"]
    # Add and Add several (POST with units), and edit or Record a sale (PUT lines)
    r = await c.post(URL, json={"code": BASE + 2, "units": "4"})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "missing_portfolio"
    assert (await c.post(URL, json={"code": BASE + 2, "units": "4", "pf": "elsewhere"})).status_code == 422
    hid = (await c.post(URL, json={"code": BASE + 2, "units": "4", "pf": "groww"})).json()["id"]
    assert (await c.post(URL, json={"code": BASE + 3, "follow": True})).status_code == 201                    # following a fund names no platform
    assert (await c.put(f"{URL}/{hid}", json={"lots": [{"units": "4", "pf": "groww"}, {"units": "1", "pf": "nope", "side": "sell"}]})).status_code == 422
    assert (await c.put(f"{URL}/{hid}", json={"lots": [{"units": "4", "pf": "groww"}, {"units": "1", "pf": "groww", "side": "sell"}]})).status_code == 200
    # the quick units edit sends a line without a platform: it stays on the fund's own platform; a fund with no line and two platforms is refused
    assert (await c.put(f"{URL}/{hid}", json={"lots": [{"units": "6"}]})).status_code == 200
    assert sorted(x["pf"] for x in await lines(app, "a2@example.com")) == ["groww", "zerodha"]
    empty = (await c.post(URL, json={"code": BASE + 5, "follow": True})).json()["id"]
    r = await c.put(f"{URL}/{empty}", json={"lots": [{"units": "2"}]})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "missing_portfolio"


async def test_a2_with_no_platform_list_the_page_files_under_my_funds(app):
    c = await signed_in(app, "a2b@example.com", plan="silver")
    assert (await commit(c, [{"code": BASE + 1, "units": 3}], "main")).status_code == 201
    # the first platform is created from the page's list, which holds "My funds" (main): the funds stay where they are
    await c.put(BOOK, json={"portfolios": [{"id": "main", "name": "My funds"}, {"id": "p1", "name": "Coin"}]})
    assert [x["pf"] for x in await lines(app, "a2b@example.com")] == ["main"]
    # leaving "main" out while it holds lines is refused, not a wipe
    assert (await c.put(BOOK, json={"portfolios": [{"id": "p1", "name": "Coin"}]})).status_code == 409


async def test_b1_a_summary_date_is_the_first_purchase_and_not_a_buy_date(app):
    c = await signed_in(app, "b1@example.com", plan="silver")
    r = await commit(c, [{"code": BASE + 1, "folio": "510104346053", "units": 50, "invested": 105000, "boughtOn": "2024-03-15"}], "main")
    assert r.status_code == 201
    [x] = await lines(app, "b1@example.com")
    assert x["bought_on"] is None and x["first_bought"].isoformat() == "2024-03-15"
    h = (await c.get(URL)).json()["holdings"][0]
    assert h["firstBought"] == "2024-03-15" and h["xirr"] is None                     # shown, but no XIRR from a first purchase date
    # a transaction-level file (a CAS PDF) keeps each buy's date
    c2 = await signed_in(app, "b1b@example.com", plan="silver")
    await commit(c2, [{"code": BASE + 1, "folio": "7", "units": 5, "invested": 500, "boughtOn": "2023-01-02"}], "main", dates="buy")
    [y] = await lines(app, "b1b@example.com")
    assert y["bought_on"].isoformat() == "2023-01-02" and y["first_bought"] is None


async def test_b2_c1_b4_already_held_only_with_units_and_across_platforms(app):
    c = await signed_in(app, "b2@example.com", plan="silver")
    await c.put(BOOK, json={"portfolios": [{"id": "groww", "name": "Groww"}, {"id": "cams", "name": "CAMS"}]})
    await commit(c, [{"code": BASE + 5, "folio": "45612378", "units": 120.5}, {"code": BASE + 2, "folio": "88", "units": 300.125}], "groww")
    await c.post(URL, json={"code": BASE + 3, "follow": True, "folio": "77738995096"})                       # an entry with no units
    rows = [{"row": 1, "isin": "INF000D01013", "folio": "45612378", "units": "120.5"},                     # same folio, held in Groww
            {"row": 2, "isin": "INF000B01012", "folio": "77738995096", "units": "10"},                     # matches an entry with no units
            {"row": 3, "isin": "INF000A01029", "folio": "", "units": "300.125"}]                           # no folio, same units as folio 88
    pv = (await c.post(f"{URL}/import-preview", json={"rows": rows, "pf": "cams"})).json()
    assert pv["pf"] == "cams" and pv["pfName"] == "CAMS"
    r1, r2, r3 = pv["rows"]
    assert r1["existing"] is False and r1["elsewhere"][0]["note"] == "Folio 45612378 is already in Groww."
    assert r2["existing"] is False and r2["elsewhere"] == []                          # B2: an entry with no units is not "already held"
    assert r3["maybeSame"]["note"] == "This may be the same holding as folio 88 in Groww."
    pv2 = (await c.post(f"{URL}/import-preview", json={"rows": rows[:1], "pf": "groww"})).json()
    assert pv2["rows"][0]["existing"] is True                                          # held, with units, in the platform imported into
    # C1: "move it here" moves the folio's lines, then the file's units follow the Keep / Replace choice
    r = await commit(c, [{"code": BASE + 5, "folio": "45612378", "units": 120.5, "move": True}], "cams")
    assert r.json()["moved"] == 1 and r.json()["skipped"] == 1 and r.json()["funds"]["moved"] == ["Delta Small Cap Fund - Direct Plan - Growth"]
    assert {x["pf"] for x in await lines(app, "b2@example.com") if x["code"] == BASE + 5} == {"cams"}
    # B2: the entry with no units gets the file's units (it was skipped before as "already held")
    r = await commit(c, [{"code": BASE + 3, "folio": "77738995096", "units": 10}], "cams")
    assert r.json()["added"] == 1 and r.json()["skipped"] == 0
    # Replace acts on the platform imported into only
    await commit(c, [{"code": BASE + 2, "folio": "88", "units": 1}], "cams")
    r = await commit(c, [{"code": BASE + 2, "folio": "88", "units": 2}], "cams", existing="replace")
    assert r.json()["replaced"] == 1 and r.json()["linesRemoved"] == 1
    assert sorted((x["pf"], float(x["units"])) for x in await lines(app, "b2@example.com") if x["code"] == BASE + 2) == [("cams", 2.0), ("groww", 300.125)]


async def test_a4_migration_163_puts_lines_outside_the_list_into_my_funds(app):
    c = await signed_in(app, "a4@example.com", plan="silver")
    d = await signed_in(app, "a4d@example.com", plan="silver")
    await commit(c, [{"code": BASE + 1, "units": 3}, {"code": BASE + 2, "units": 4}], "main")
    await commit(d, [{"code": BASE + 1, "units": 3}], "main")
    async with app.state.store.pool.acquire() as conn:                 # the live state: a list without "main", and the imports' lines under "main"
        for e in ("a4@example.com", "a4d@example.com"):
            await conn.execute("UPDATE mf_books SET portfolios = $2::jsonb WHERE user_id = (SELECT id FROM users WHERE email = $1)", e,
                               '[{"id": "groww", "name": "Groww"}, {"id": "p2", "name": "My funds"}]' if e.startswith("a4d") else '[{"id": "groww", "name": "Groww"}]')
            await conn.execute("INSERT INTO mf_books (user_id, portfolios) SELECT id, $2::jsonb FROM users WHERE email = $1 ON CONFLICT DO NOTHING", e,
                               '[{"id": "groww", "name": "Groww"}, {"id": "p2", "name": "My funds"}]' if e.startswith("a4d") else '[{"id": "groww", "name": "Groww"}]')
        await conn.execute(MIG.read_text())
        await conn.execute(MIG.read_text())                             # twice: nothing changes the second time
    assert [a["name"] for a in (await c.get(BOOK)).json()["portfolios"]] == ["Groww", "My funds"]
    assert [a["name"] for a in (await d.get(BOOK)).json()["portfolios"]] == ["Groww", "My funds", "My funds (earlier)"]
    assert len(await lines(app, "a4@example.com")) == 2 and (await c.get(URL + "?pf=main")).json()["count"] == 2
