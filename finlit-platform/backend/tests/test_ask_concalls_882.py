"""Task #882 (FinLit AI plan A8: the coverage check's family "concalls" had no tool): get_earnings_calls (finlit/ask/concalls.py) and the route it
reads as the member, GET /api/concalls/company/{symbol} (finlit/concall/api.py).

What must hold: each call gives its date and time as the filings state them (else why not), its kind and quarter, and every filing (schedule,
recording, transcript, presentation) with its exchange link and filed date, or why it is missing; a stored summary is given only as FinLit stored it
(its points word for word, the pages each cites as numbers, nothing added); a plan that does not open AI summaries (a visitor, Free) gets the reason
and never a word of the text; nothing is written (no summary made, no member's summaries used, no row of concall_summary_mine); the tool is in the
fixed tool list after the filing history and the coverage check's "concalls" family names it."""

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit.ask import concalls as CC, coverage as C, tools as T
from finlit.concall import api as A
from finlit.concall import service as S
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

TODAY = date(2026, 12, 20)
SUMMARY = ("## Quarter figures\n- Total income was Rs 115.79 crore (p. 1)\n- Order book of Rs 1,234 crore (pp. 2-3)\n"
           "### Plants\n- A new plant at Pune adds 20% capacity (p. 2, p. 5)\n## What management said\n- Demand was steady.\n")


def _rows(day: date, kinds=("schedule", "recording", "presentation")):
    base = "https://nsearchives.nseindia.com/corporate/"
    rows = [
        {"link": base + "X_sched.pdf", "symbol": "XCO", "kind": "schedule", "title": "Schedule of meet", "filed": day - timedelta(days=5), "call_date": day,
         "call_time": "16:00", "earnings": True, "quarter": "Q2 FY27", "audio": [], "links": [], "pages": 1},
        {"link": base + "X_rec.pdf", "symbol": "XCO", "kind": "recording", "title": "Link of Recording", "filed": day, "call_date": day, "call_time": "16:00",
         "earnings": True, "quarter": None, "audio": ["https://xco.example/call.mp3"], "links": [], "pages": 1},
        {"link": base + "X_ppt.pdf", "symbol": "XCO", "kind": "presentation", "title": "Investor Presentation", "filed": day - timedelta(days=1),
         "call_date": None, "call_time": None, "earnings": False, "quarter": None, "audio": [], "links": [], "pages": 24},
    ]
    return [r for r in rows if r["kind"] in kinds]


def _cards(day: date = date(2026, 11, 19), today: date = TODAY, kinds=("schedule", "recording", "presentation")):
    return [S.card(c, {"XCO": "X Company"}, today) for c in S.group(_rows(day, kinds))]


# ------------------------------------------------------------------------------------------------------------------ pure helpers
def test_a_summary_is_given_as_its_own_points_with_the_pages_each_cites_and_nothing_added():
    lines = CC.summary_lines(SUMMARY)
    assert lines == [
        {"heading": "Quarter figures", "text": "Total income was Rs 115.79 crore", "pages": [1]},
        {"heading": "Quarter figures", "text": "Order book of Rs 1,234 crore", "pages": [2, 3]},
        {"heading": "Quarter figures", "subheading": "Plants", "text": "A new plant at Pune adds 20% capacity", "pages": [2, 5]},
        {"heading": "What management said", "text": "Demand was steady.", "pages": []},
    ]
    stored_words = SUMMARY.replace("(p. 1)", "").replace("(pp. 2-3)", "").replace("(p. 2, p. 5)", "")
    assert all(ln["text"] in stored_words for ln in lines)                      # every word is the stored summary's own
    old = CC.summary_lines("**What the quarter looked like**\n- Revenue grew (p. 10 and p. 47)")
    assert old == [{"heading": "What the quarter looked like", "text": "Revenue grew", "pages": [10, 47]}]
    assert len(CC.summary_lines("## A\n" + "\n".join(f"- point {i} (p. 1)" for i in range(90)))) == CC.MAX_LINES
    assert CC.summary_lines("") == [] and CC._pages("x (pp. 5-500)")[-1] == 35      # a range is capped as the summary's own check caps it


def test_a_call_gives_its_date_time_kind_and_every_filing_with_its_link_or_why_it_is_missing():
    card = _cards()[0]
    row = CC.call_row(card)
    assert (row["date"], row["time"], row["timeIST"], row["kind"], row["quarter"], row["upcoming"]) == ("2026-11-19", "04:00 PM", "16:00", "Earnings call", "Q2 FY27", False)
    kinds = {f["kind"]: f for f in row["filings"]}
    assert set(kinds) == {"schedule", "recording", "presentation"}
    assert kinds["schedule"]["link"].endswith("X_sched.pdf") and kinds["schedule"]["filed"] == "2026-11-14"
    assert kinds["recording"]["audio"] == "https://xco.example/call.mp3" and kinds["recording"]["link"].endswith("X_rec.pdf")
    assert kinds["presentation"]["link"].endswith("X_ppt.pdf") and kinds["presentation"]["pages"] == 24
    assert row["notFiled"] == {"transcript": "No transcript filed with the exchange for this call."}       # the blank says why
    soon = CC.call_row(_cards(day=TODAY + timedelta(days=3), kinds=("schedule",))[0])
    assert soon["upcoming"] and "within 5 working days" in soon["notFiled"]["transcript"] and "within 24 hours" not in json.dumps(soon["filings"])


def test_a_call_whose_filings_do_not_state_the_date_or_time_says_so():
    rows = [{"link": "https://nsearchives.nseindia.com/corporate/Y_tr.pdf", "symbol": "YCO", "kind": "transcript", "title": "Transcript",
             "filed": date(2026, 11, 20), "call_date": None, "call_time": None, "earnings": True, "quarter": None, "audio": [], "links": [], "pages": 12}]
    row = CC.call_row(S.card(S.group(rows)[0], {}, TODAY))
    assert row["date"] is None and "do not state the call's date" in row["dateNote"] and row["time"] is None and row["timeNote"] == "Time not stated in the filings"
    assert [f["kind"] for f in row["filings"]] == ["transcript"]


def test_the_summary_given_whole_is_the_asked_call_or_the_newest_stored():
    cards = [{"date": "2026-12-01", "summary": {"why": "x"}}, {"date": "2026-11-19", "summary": {"text": "## A\n- b"}},
             {"date": "2026-08-10", "summary": {"text": "## C\n- d"}}]
    assert CC.pick_summary(cards) == 1 and CC.pick_summary(cards, "2026-08-10") == 2
    assert CC.pick_summary(cards, "2026-12-01") is None and CC.pick_summary([]) is None


def test_the_route_gives_a_stored_summary_only_to_a_plan_that_opens_it():
    card = _cards()[0]
    ppt = card["ppt"]["doc"]["link"]
    assert A.summary_links(card) == [ppt]                                         # no transcript: the presentation's link
    kept = {ppt: {"link": ppt, "source_kind": "presentation", "text": SUMMARY + "- Investors should buy the stock now (p. 1)\n- High logistics costs and SA",
                  "created_at": datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)}}
    shut = A.with_summary(card, False, kept)
    assert shut["summary"] == {"why": A.NOT_OPEN, "plan": "silver"} and "115.79" not in json.dumps(shut)      # never a word of the text
    assert "sortKey" not in shut
    none = A.with_summary(card, True, {})
    assert none["summary"] == {"why": A.NOT_KEPT} and "not written here" in A.NOT_KEPT
    got = A.with_summary(card, True, kept)["summary"]
    assert got["source"] == "presentation" and got["written"].startswith("2026-11-20") and "115.79" in got["text"]
    assert "buy the stock" not in got["text"] and "logistics costs and SA" not in got["text"]   # advice and a point cut mid-word, as the page drops them
    bare = {k: v for k, v in card.items() if k not in ("transcript", "ppt")}
    assert A.with_summary(bare, True, kept)["summary"]["why"]                     # nothing to write from: the page's own reason


def test_the_tool_is_listed_after_the_filing_history_reads_only_and_describes():
    names = [d["name"] for d in T.definitions(False)]
    # with the company tools: after the filing history, the unlisted-company tool (task #806) and #842's insider-trades and official-data
    # tools, which came in first (23 Dec 2026, merged over main)
    i = names.index("search_company_filings")
    assert names[i + 1:i + 5] == ["get_unlisted_company", "get_insider_trades", "get_official_monthly_data", "get_earnings_calls"] and len(names) == len(set(names))
    t = T.BY_NAME["get_earnings_calls"]
    lst = t.listing()
    assert lst["annotations"]["readOnlyHint"] is True and lst["annotations"]["destructiveHint"] is False and lst["inputSchema"]["required"] == ["symbol"]
    from finlit.ask.service import reads_like_advice
    assert not reads_like_advice(t.description)
    for w in ("buy", "sell", "hold", "target", "best", "recommend"):
        assert f" {w} " not in f" {t.description.lower()} "
    assert T.label("get_earnings_calls", {"symbol": "tcs"}) == "Reading the earnings calls (TCS)"
    from finlit.ask.pages import page_links
    assert {"to": "/concalls", "label": "Concall monitor"} in page_links([("get_earnings_calls", {"symbol": "TCS"})])


def test_the_coverage_check_now_finds_a_tool_for_the_calls():
    fam = next(f for f in C.FAMILIES if f.key == "concalls")
    assert fam.tools == ("get_earnings_calls",)
    r = C.check_family(fam, C.tool_names(), {}, {}, {}, {}, datetime.now(timezone.utc))
    assert r["read"] == "yes" and "FinLit AI has no tool that reads it." not in r["gaps"]


class Planted:
    """The two routes, as a member's plan would see them; records what was asked."""

    def __init__(self, body, ec=None):
        self.body, self.ec, self.asked = body, ec, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.asked.append((method, path, params))
        if path.startswith("/api/earnings-calls/"):
            if self.ec is None:
                from finlit.mcp.gateway import ToolError
                raise ToolError("not found")
            return self.ec
        return self.body


async def test_the_tool_gives_one_summary_whole_names_the_others_and_lists_the_question_quarters():
    cards = [A.with_summary(c, True, {}) for c in _cards()]
    cards[0]["summary"] = {"source": "presentation", "link": "https://nsearchives.nseindia.com/corporate/X_ppt.pdf", "text": SUMMARY, "written": "2026-11-20T09:00:00+00:00"}
    older = dict(cards[0], date="2026-08-10", summary=dict(cards[0]["summary"]))
    gw = Planted({"symbol": "XCO", "name": "X Company", "calls": [cards[0], older], "total": 2, "summariesOpen": True, "readAt": "2026-12-20T08:00:00+05:30"},
                 {"calls": [{"label": "Q2 FY27", "callDate": "2026-11-19", "filedAt": "2026-11-21", "transcriptUrl": "https://nsearchives.nseindia.com/t.pdf", "pages": 18}]})
    out = await T.run(gw, "get_earnings_calls", {"symbol": "xco"})
    assert not out["error"]
    env = json.loads(out["text"])
    d = env["data"]
    assert d["calls"][0]["summary"]["lines"][0] == {"heading": "Quarter figures", "text": "Total income was Rs 115.79 crore", "pages": [1]}
    assert d["calls"][0]["summary"]["writtenFrom"] == "Investor presentation" and d["calls"][0]["summary"]["written"] == "2026-11-20"
    assert d["calls"][1]["summary"]["stored"] is True and "call_date 2026-08-10" in d["calls"][1]["summary"]["how"] and "lines" not in d["calls"][1]["summary"]
    assert d["questionTranscripts"][0]["quarter"] == "Q2 FY27" and env["asOf"].startswith("2026-12-20")
    assert any("[<writtenFrom>, <the call's date>, p.<page>]" in n for n in env["notes"])
    assert gw.asked == [("GET", "/api/concalls/company/XCO", {"limit": 4}), ("GET", "/api/earnings-calls/XCO", None)]    # reads only, never a POST
    asked = json.loads((await T.run(gw, "get_earnings_calls", {"symbol": "XCO", "call_date": "2026-08-10"}))["text"])["data"]
    assert "lines" in asked["calls"][1]["summary"] and "lines" not in asked["calls"][0]["summary"]
    bad = await T.run(gw, "get_earnings_calls", {"symbol": "XCO", "call_date": "19 Nov"})
    assert bad["error"] and "expected format" in bad["text"]


async def test_a_plan_without_summaries_hears_why_and_a_company_with_no_calls_says_so():
    cards = [A.with_summary(c, False, {}) for c in _cards()]
    gw = Planted({"symbol": "XCO", "name": "X Company", "calls": cards, "total": 1, "summariesOpen": False, "readAt": None})
    env = json.loads((await T.run(gw, "get_earnings_calls", {"symbol": "XCO"}))["text"])
    assert env["data"]["calls"][0]["summary"] == {"why": A.NOT_OPEN} and any("every paid plan" in n for n in env["notes"])
    assert "questionTranscripts" not in env["data"]                                # the earnings-call list was not found: left out, not an error
    empty = Planted({"symbol": "ZZ", "name": None, "calls": [], "total": 0, "summariesOpen": True, "readAt": None, "why": "No call filings of ZZ ..."})
    env = json.loads((await T.run(empty, "get_earnings_calls", {"symbol": "ZZ"}))["text"])
    assert env["data"]["calls"] == [] and "No call filings of ZZ" in env["notes"][0]


# ------------------------------------------------------------------------------------------------------------------ with Postgres and Redis
async def _plant(app, day: date):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_docs WHERE symbol = 'XCO'")
        await conn.execute("DELETE FROM concall_summaries WHERE symbol = 'XCO'")
        for r in _rows(day):
            await conn.execute("INSERT INTO concall_docs (link, symbol, kind, title, filed, call_date, call_time, earnings, quarter, audio, links, pages, status, read_at) "
                               "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb,$11::jsonb,$12,'read',now())", r["link"], r["symbol"], r["kind"], r["title"], r["filed"],
                               r["call_date"], r["call_time"], r["earnings"], r["quarter"], json.dumps(r["audio"]), json.dumps(r["links"]), r["pages"])
        await conn.execute("INSERT INTO concall_summaries (link, symbol, source_kind, text, pages, model) VALUES ($1,'XCO','presentation',$2,24,'kept')",
                           "https://nsearchives.nseindia.com/corporate/X_ppt.pdf", SUMMARY)
    await app.state.store.redis.delete(A.CACHE_KEY)


async def _gateway(app, c):
    from finlit.ask.gateway import MemberGateway
    from finlit.auth.service import cookie_name
    me = (await c.get("/api/auth/me")).json()
    return MemberGateway(app, "test", "127.0.0.1", cookie_name=cookie_name(app.state.settings), cookie=c.cookies.get(cookie_name(app.state.settings)),
                         csrf=me["csrf"], origin="http://test")


async def _state(app):
    async with app.state.store.pool.acquire() as conn:
        return (await conn.fetchval("SELECT text FROM concall_summaries WHERE symbol = 'XCO'"), await conn.fetchval("SELECT count(*) FROM concall_summaries"),
                await conn.fetchval("SELECT count(*) FROM concall_summary_mine"))


@pytest.mark.integration
async def test_through_the_real_routes_a_paid_plan_reads_the_stored_summary_and_free_never_sees_it(app):
    day = date.today() - timedelta(days=9)                     # inside the page's 120 days, whatever day the test runs
    await _plant(app, day)
    before = await _state(app)

    visitor = (await new_client(app).get("/api/concalls/company/xco")).json()
    assert visitor["calls"] and visitor["calls"][0]["summary"] == {"why": A.NOT_OPEN, "plan": "silver"} and visitor["summariesOpen"] is False
    r = await new_client(app).get("/api/concalls/company/XCO")
    assert "no-store" in r.headers["cache-control"] and "115.79" not in r.text           # plan-dependent: never kept by a shared cache

    free = await signed_in(app, "cc882f@example.com")
    gw = await _gateway(app, free)
    try:
        out = await T.run(gw, "get_earnings_calls", {"symbol": "XCO"})
    finally:
        await gw.aclose()
    assert not out["error"] and "115.79" not in out["text"] and "Order book" not in out["text"]
    env = json.loads(out["text"])
    call = env["data"]["calls"][0]
    assert call["date"] == day.isoformat() and call["time"] == "04:00 PM" and call["summary"]["why"] == A.NOT_OPEN
    assert {f["kind"] for f in call["filings"]} == {"schedule", "recording", "presentation"}

    silver = await signed_in(app, "cc882s@example.com", plan="silver")
    gw = await _gateway(app, silver)
    try:
        out = await T.run(gw, "get_earnings_calls", {"symbol": "XCO"})
    finally:
        await gw.aclose()
    env = json.loads(out["text"])
    s = env["data"]["calls"][0]["summary"]
    assert s["writtenFrom"] == "Investor presentation" and s["link"].endswith("X_ppt.pdf")
    assert [ln["pages"] for ln in s["lines"]] == [[1], [2, 3], [2, 5], []]
    assert await _state(app) == before                     # nothing written: the summary, the summaries and the member's own list are as they were
    assert (await new_client(app).get("/api/concalls/company/NOSUCHCO")).json()["why"].startswith("No call filings of NOSUCHCO")
