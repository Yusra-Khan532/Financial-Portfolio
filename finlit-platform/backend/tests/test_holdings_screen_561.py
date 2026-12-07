"""Task #561: the shareholding screen (finlit/holdings_screen.py, GET /api/ownership/screen) and FinLit AI's screen_shareholding tool (ask/holdings.py).

The team's head-to-head of 6 Dec 2026 asked FinLit AI for "Nifty 50 stocks where MF ownership rose >1 pt and FPI fell >1 pt (Jun to Sep 2026)" (T2),
"Nifty 500 promoter pledge up >5 pts" (Q9) and "FII ownership change in Nifty IT stocks" (T4): it answered that it could not produce the list, because
it could read the stored shareholding only one company at a time. What must hold now: an index, two quarters and conditions on any holder; a missing
older quarter is "no filing / new listing", never 0; pledge and lock-in are separate figures (a lock-in is never a pledge); the figures are the
stored filings' (HDFC Bank FII 41.83% to 39.40%); a mutual fund condition is said to be not applied (FinLit keeps the DII total); every answer
names the quarters, the source and the date. Fixture: tests/fixtures/holdings_screen_561.json, six Nifty 50 companies read from the live site."""

import json
from pathlib import Path

import httpx
import pytest

from finlit import holdings_screen as HS
from finlit.ask import holdings as AH, routing as R, tools as T
from finlit.mcp.gateway import Gateway, ToolError

FX = json.loads((Path(__file__).parent / "fixtures" / "holdings_screen_561.json").read_text(encoding="utf-8"))
OWN = {k: v for k, v in FX.items() if not k.startswith("_")}
JUN, SEP = (2026, 6), (2026, 9)
NEW = {"periods": ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"][2:], "series": {"promoters": [60.0, 60.0], "fii": [5.0, 3.0], "dii": [9.0, 12.0]}}
# a new listing whose first filing is Sep 2026: no Jun 2026 figure
NEWEST = {"periods": ["Sep 2026"], "series": {"promoters": [70.0], "fii": [2.0], "dii": [4.0]}}
LATE = {"periods": ["Mar 2026", "Jun 2026"], "series": {"promoters": [50.0, 50.0], "fii": [10.0, 9.0]}}   # has not filed Sep 2026 yet
# pledge vs lock-in, newest first as the provider sends it: a big lock-in (like a strategic investor's after an issue) is not a pledge
LOCKED = {"periods": ["Sep 2026", "Jun 2026", "Mar 2026"], "promoter_pledged_percent": [0.0, 0.0, 0.0], "locked_in_percent": [20.0, 20.0, 0.0]}
PLEDGED = {"periods": ["Sep 2026", "Jun 2026", "Mar 2026"], "promoter_pledged_percent": [18.5, 11.0, 10.0], "locked_in_percent": [0.0, 0.0, 0.0]}


def run_screen(where, owns=None, structs=None, a=JUN, b=SEP, **kw):
    owns = OWN if owns is None else owns
    return HS.screen(sorted(owns), {}, owns, structs or {}, HS.parse_where(where), a, b, **kw)


# ------------------------------------------------------------------------------------------------ 1. inputs read the way people write them
@pytest.mark.parametrize("text,key", [("Sep 2026", SEP), ("September 2026", SEP), ("2026-09", SEP), ("2026-09-30", SEP), ("Q2 FY27", SEP),
                                      ("q2fy2027", SEP), ("Q4 FY26", (2026, 3)), ("Q3 FY27", (2026, 12)), ("Jun '26", JUN)])
def test_a_quarter_is_read_in_every_common_spelling(text, key):
    assert HS.quarter_key(text) == key


@pytest.mark.parametrize("text", ["Aug 2026", "2026-13", "yesterday", "", None, "Q5 FY27"])
def test_a_month_that_is_not_a_quarter_end_is_refused(text):
    assert HS.quarter_key(text) is None


@pytest.mark.parametrize("name,code", [("Nifty 50", "NIFTY50"), ("NIFTY50", "NIFTY50"), ("nifty", "NIFTY50"), ("Nifty 500", "NIFTY500"),
                                       ("Nifty IT", "NIFTYIT"), ("nifty-it", "NIFTYIT"), ("Bank Nifty", "NIFTYBANK"), ("Nifty Next 50", "NIFTYNEXT50"),
                                       ("Nifty Financial Services", "NIFTYFINSERVICE"), ("Nifty PSU Bank", "NIFTYPSUBANK"), ("Nifty Midcap 150", "NIFTYMIDCAP150")])
def test_an_index_is_found_by_its_name_or_code(name, code):
    assert HS.index_of(name) == code


def test_an_unknown_index_is_refused_with_the_list_kept():
    with pytest.raises(HS.ScreenError, match="Indices it keeps: NIFTY 50"):
        HS.index_of("Dow Jones")


def test_conditions_on_any_holder():
    c = HS.parse_where("mf>1, fpi<-1; promoter.now>=50,pledge.change>5,lock_in<0")
    assert [(x["holder"], x["on"], x["op"], x["value"]) for x in c] == [("mf", "change", ">", 1.0), ("fii", "change", "<", -1.0), ("promoter", "now", ">=", 50.0),
                                                                         ("pledge", "change", ">", 5.0), ("lock_in", "change", "<", 0.0)]
    assert [HS.words(x) for x in c[:4]] == ["Mutual funds rose more than 1 pt", "FII/FPI fell more than 1 pt", "Promoters at or above 50% in the newer quarter",
                                            "Promoter shares pledged rose more than 5 pts"]
    for bad in ("fii", "fii>>1", "owner>1", "fii>one"):
        with pytest.raises(HS.ScreenError):
            HS.parse_where(bad)


# ------------------------------------------------------------------------------------------------ 2. the screen
def test_t2_fpi_fell_more_than_1_pt_jun_to_sep_2026_with_the_figures_of_the_filings():
    out = run_screen("mf>1,fii<-1")
    assert out["quarters"] == {"from": "Jun 2026", "to": "Sep 2026", "compared": "Jun 2026 to Sep 2026"}
    assert out["conditions"] == ["FII/FPI fell more than 1 pt"]
    # the mutual fund condition is said to be not applied, and DII is shown under its own name, never as "mutual funds"
    assert out["notApplied"][0]["condition"] == "Mutual funds rose more than 1 pt" and "not applied" in out["notApplied"][0]["why"]
    assert list(out["columns"]) == ["fii", "dii"] and out["columns"]["dii"].startswith("Domestic institutions (DII")
    by = {r["symbol"]: r for r in out["matches"]}
    assert [r["symbol"] for r in out["matches"]] == ["BSE", "HDFCBANK", "AXISBANK", "ITC"]          # the largest fall first
    assert by["HDFCBANK"]["fii"] == [41.83, 39.4, -2.43] and by["HDFCBANK"]["dii"] == [41.92, 43.63, 1.71]   # the published pattern: 41.82 to 39.39
    assert out["matched"] == 4 and out["notMatched"] == 2 and out["universe"] == out["checked"] == 6 and out["noData"] == []
    assert out["acrossTheIndex"]["fii"] == {"companies": 6, "rose": 1, "fell": 5, "unchanged": 0, "medianChangePts": -1.43}


def test_both_conditions_must_hold():
    out = run_screen("fii<-1,dii>1")
    assert [r["symbol"] for r in out["matches"]] == ["BSE", "HDFCBANK", "AXISBANK"]               # ITC's DII rose 0.69 pts only
    assert run_screen("fii.change<=-2.43")["matched"] == 2 and run_screen("fii.now<10")["matches"][0]["symbol"] == "TCS"


def test_a_missing_older_quarter_is_no_filing_or_new_listing_never_zero():
    owns = {**OWN, "NEWCO": NEWEST, "LATECO": LATE, "EMPTY": {"periods": [], "series": {}}}
    out = HS.screen(sorted(owns) + ["NOTSTORED"], {}, owns, {}, HS.parse_where("fii<-1"), JUN, SEP)
    reasons = {r["reason"]: r["symbols"] for r in out["noData"]}
    assert reasons["no filing / new listing: first filing Sep 2026"] == ["NEWCO"]
    assert reasons["no Sep 2026 filing in FinLit's data yet (latest Jun 2026)"] == ["LATECO"]
    assert reasons["no shareholding filing in FinLit's data yet"] == ["EMPTY", "NOTSTORED"]
    assert not any(r["symbol"] in ("NEWCO", "LATECO", "EMPTY", "NOTSTORED") for r in out["matches"])
    assert out["universe"] == 10 and out["checked"] == 6 and out["acrossTheIndex"]["fii"]["companies"] == 6   # never counted as a 0 move


def test_a_category_the_filings_never_show_is_zero_of_the_filing():
    pair, why = HS.series_pair(OWN["ITC"], "promoters", JUN, SEP)                                  # ITC has no promoter group
    assert pair == (0.0, 0.0) and why is None
    one_missing = {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [None, 3.0]}}
    assert HS.series_pair(one_missing, "fii", JUN, SEP) == (None, "no fii figure in the Jun 2026 filing")


def test_q9_pledge_and_lock_in_are_separate_a_lock_in_is_never_a_pledge():
    owns = {"LOCKCO": OWN["TCS"], "PLEDGECO": OWN["INFY"], "NOROW": OWN["ITC"], "PENDING": OWN["AXISBANK"]}
    structs = {"LOCKCO": (LOCKED, None), "PLEDGECO": (PLEDGED, None),
               "PENDING": (None, "The data provider did not answer the last time we asked; it is tried again automatically.")}
    out = HS.screen(sorted(owns), {}, owns, structs, HS.parse_where("pledge>5"), JUN, SEP, show=["lock_in"])
    assert [r["symbol"] for r in out["matches"]] == ["PLEDGECO"] and out["matches"][0]["pledge"] == [11.0, 18.5, 7.5]
    assert out["matches"][0]["lock_in"] == [0.0, 0.0, 0.0]
    reasons = {r["reason"]: r["symbols"] for r in out["noData"]}
    assert reasons["pledge and lock-in figures not fetched for this company yet (FinLit fetches them overnight)"] == ["NOROW"]
    assert reasons["The data provider did not answer the last time we asked; it is tried again automatically."] == ["PENDING"]
    lock = HS.screen(sorted(owns), {}, owns, structs, HS.parse_where("lock_in.now>10"), JUN, SEP)
    assert [r["symbol"] for r in lock["matches"]] == ["LOCKCO"]                                     # its 20% lock-in shows as a lock-in only
    early = HS.screen(["PLEDGECO"], {}, owns, structs, HS.parse_where("pledge>0"), (2025, 12), (2026, 3))
    assert early["noData"][0]["reason"] == "no pledge figure for Dec 2025 (on file: Mar 2026 to Sep 2026)"


def test_t4_no_condition_lists_every_member_with_its_change():
    out = run_screen("", show=["fii"])
    assert out["matched"] == 6 and out["conditions"][0].startswith("none:")
    assert [r["symbol"] for r in out["matches"]][:2] == ["BSE", "HDFCBANK"] and all(len(r["fii"]) == 3 for r in out["matches"])


def test_the_newest_quarter_most_members_filed_is_the_default():
    owns = {**OWN, "EARLY": {"periods": ["Sep 2026", "Dec 2026"], "series": {"fii": [1.0, 2.0]}}}
    assert HS.default_quarters(owns) == SEP and HS.previous_quarter(SEP) == JUN and HS.previous_quarter((2026, 3)) == (2025, 12)


# ------------------------------------------------------------------------------------------------ 3. the route, on the database
from test_integration import make_settings, store  # noqa: E402,F401  (fixtures)


async def seed(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members WHERE index_code IN ('NIFTY50', 'NIFTYIT')")
        await conn.executemany("INSERT INTO index_members (index_code, symbol) VALUES ($1, $2) ON CONFLICT DO NOTHING",
                               [("NIFTY50", s) for s in [*OWN, "NEWCO"]] + [("NIFTYIT", s) for s in ("TCS", "INFY")])
        for s in [*OWN, "NEWCO"]:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", s, f"{s} Ltd")
            body = json.dumps(NEWEST if s == "NEWCO" else {"meta": {"symbol": s}, **OWN[s]})
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'ownership', $2, 'e', "
                               "'2026-12-06T10:00:00Z') ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", s, body)
        await conn.execute("INSERT INTO ownership_insights (symbol, statement, as_of, rules_version, body, extra, premium_state, premium_reason, built_at) "
                           "VALUES ('INFY', 'consolidated', 'Sep 2026', '', '{}'::jsonb, $1::jsonb, 'ok', NULL, now()) ON CONFLICT (symbol, statement) "
                           "DO UPDATE SET extra = EXCLUDED.extra", json.dumps({"structure": PLEDGED, "holders": []}))


@pytest.fixture
async def site(store):  # noqa: F811
    from finlit.api import create_app
    await seed(store)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        yield app


async def test_the_route_screens_an_index_and_says_quarters_source_and_date(site):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site), base_url="http://test") as c:
        r = await c.get("/api/ownership/screen", params={"index": "Nifty 50", "from": "Jun 2026", "to": "Sep 2026", "where": "mf>1,fii<-1"})
        assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
        d = r.json()
        assert d["index"]["code"] == "NIFTY50" and d["index"]["members"] == 7 and d["quarters"]["compared"] == "Jun 2026 to Sep 2026"
        assert d["asOf"] == "shareholding filings for the quarter ended Sep 2026, as stored by FinLit on 2026-12-06"
        assert "shareholding pattern filed with the exchanges" in d["source"] and any("today's list only" in n for n in d["notes"])
        assert [m["symbol"] for m in d["matches"]] == ["BSE", "HDFCBANK", "AXISBANK", "ITC"] and d["matches"][1]["name"] == "HDFCBANK Ltd"
        assert d["noData"] == [{"reason": "no filing / new listing: first filing Sep 2026", "count": 1, "symbols": ["NEWCO"]}]
        assert d["notApplied"] and "not investment advice" in d["notes"][-1]
        # the default quarters: the newest most members filed, and the one before
        d = (await c.get("/api/ownership/screen", params={"index": "nifty it", "where": "pledge>5"})).json()
        assert d["quarters"]["compared"] == "Jun 2026 to Sep 2026" and [m["symbol"] for m in d["matches"]] == ["INFY"]
        assert any("lock-in" in n and "Non-disposal undertakings" in n for n in d["notes"])
        assert d["noData"][0]["symbols"] == ["TCS"] and "not fetched" in d["noData"][0]["reason"]
        for bad in ({"index": "Dow"}, {"index": "Nifty 50", "to": "Aug 2026"}, {"index": "Nifty 50", "where": "owner>1"},
                    {"index": "Nifty 50", "from": "Sep 2026", "to": "Jun 2026"}):
            r = await c.get("/api/ownership/screen", params=bad)
            assert r.status_code == 400 and r.json()["detail"], bad


async def test_the_ai_tool_reads_the_route_and_carries_source_and_date(site):
    gw = Gateway(site, "test", "127.0.0.1")
    try:
        r = await T.run(gw, "screen_shareholding", {"index": "Nifty 50", "from": "Jun 2026", "to": "Sep 2026",
                                                    "conditions": [{"holder": "mf", "change_above": 1}, {"holder": "fii", "change_below": -1}]})
    finally:
        await gw.aclose()
    assert not r["error"], r["text"]
    env = json.loads(r["text"])
    assert env["data"]["matched"] == 4 and env["data"]["matches"][1]["fii"] == [41.83, 39.4, -2.43]
    assert "shareholding pattern" in env["source"] and env["asOf"].startswith("shareholding filings for the quarter ended Sep 2026")
    assert any("never put the DII figure under a mutual fund label" in n for n in env["notes"])


# ------------------------------------------------------------------------------------------------ 4. the tool and the question routing
class FakeGw:
    def __init__(self):
        self.calls = []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.calls.append((path, params))
        return {"quarters": {"compared": "Jun 2026 to Sep 2026"}, "asOf": "x", "source": "s", "notes": ["n"], "matches": []}


async def test_the_tool_turns_conditions_into_the_routes_where():
    gw = FakeGw()
    out = await AH.screen_shareholding(gw, {"index": "Nifty 500", "conditions": [{"holder": "pledge", "change_above": 5}, {"holder": "promoter", "now_above": 50,
                                                                                                                       "now_below": 75}], "show": ["lock_in"], "limit": 80})
    assert gw.calls == [("/api/ownership/screen", {"index": "Nifty 500", "limit": 80, "where": "pledge.change>5,promoter.now>50,promoter.now<75", "show": "lock_in"})]
    assert out.source == "s" and out.as_of == "x" and out.notes[0] == "n"
    with pytest.raises(ToolError, match="no bound"):
        AH.where_of([{"holder": "fii"}])


def test_the_tool_is_in_the_ai_list_with_its_label():
    names = [d["name"] for d in T.definitions()]
    assert names.index("get_sector_rotation") < names.index("screen_shareholding") < names.index("search_stocks")   # after the sector tools, before the MCP tools
    assert T.label("screen_shareholding", {"index": "Nifty 50"}) == "Screening the index by shareholding"


@pytest.mark.parametrize("q", ["Which Nifty 50 stocks saw MF ownership rise by more than 1 point and FPI ownership fall by more than 1 point from Jun to Sep 2026?",
                               "List Nifty 500 companies where promoter pledge rose more than 5 percentage points",
                               "How did FII ownership change in Nifty IT stocks last quarter?"])
def test_t2_q9_t4_are_routed_to_the_screen_not_to_mutual_fund_pages(q):
    kinds = R.classify(q)
    assert kinds == ["holdings"] and "screen_shareholding" in R.note(kinds)


def test_fund_and_one_company_questions_are_unchanged():
    assert R.classify("which mutual funds hold HDFC Bank?") == ["funds"] and R.classify("what is SIP in mutual funds") == ["funds"]
    assert "holdings" not in R.classify("promoter holding of Wipro", named_company=True)


def test_nothing_advises():
    import re
    text = " ".join([HS.SOURCE, HS.MF_WHY, HS.ENCUMBRANCE_NOTE, HS.ZERO_NOTE, AH.TOOLS[0].description])
    assert not re.search(r"\b(buy|sell|hold|accumulate|avoid|target|best|multibagger)\b", text, re.I)


def test_a_long_no_data_list_names_the_first_40_and_counts_the_rest():
    syms = [f"NEW{i:03d}" for i in range(55)]
    out = HS.screen(syms, {}, {}, {}, HS.parse_where("fii<-1"), JUN, SEP)
    assert out["noData"] == [{"reason": "no shareholding filing in FinLit's data yet", "count": 55, "symbols": syms[:40], "notNamed": 15}]
