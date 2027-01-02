"""WRITER W1b (the coordinator, 24 Dec 2026): account data stays home (finlit/ask/owndata.py, tools.definitions(account=False), tools.run_outside(),
ask/api.py).

The outside writer must never receive the member's portfolio, holdings, funds, watchlists, alerts, saved facts, past chats, name, email, phone or
member id. Checked at the network layer: the real SDK client runs over an httpx transport that keeps every request's bytes and answers with a
scripted stream, and every byte of every request is searched for the member's own values (first turn, follow-up, the portfolio page, a tool call
the writer asks for). A question about the member's own data, or a chat that carries one, is answered on FinLit's own server (reason "own_data")
and no request is made at all."""

import json
import re
from typing import Any, Dict, List

import anthropic
import httpx2 as httpx   # the SDK speaks httpx2
import pytest

from finlit.ask import api as ask_api, ladder, openai_engine, owndata, perplexity_engine, tools as T
from test_ask import enable
from test_ask_holdings import alert, closes, put_state, h, clear_cache  # noqa: F401
from test_ask_memory import asked, memtable, uid_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401


EARLIER_68 = re.compile(r"(?<![\d.])68(?:\.\d+)?(?!\d|,\d{3}\b)")      # the earlier Prism score as a figure of its own, never inside another number


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("memtable")(f))


# ------------------------------------------------------------------------------------------------------------------ 1. the rules (no database)

@pytest.mark.parametrize("q", [
    "what is in my portfolio and my watchlist", "how is my portfolio doing today", "show my holdings", "what do I own", "stocks I hold",
    "which of my shares fell today", "my watchlist", "is TCS on my watch list?", "my mutual funds", "my alerts", "what did I ask last week",
    "my past chats", "anything new in my holdings?", "mere stocks kaise hain", "meri watchlist dikhao", "what is my portfolio's beta",
    "how much of my money is exposed to US sales", "How is TCS doing? Do I hold it?", "what's new for me", "what is my email", "my saved facts", "what is my P&L",
])
def test_a_question_about_the_members_own_data_stays_home(q):
    assert owndata.is_own(q) and owndata.asks(q), q


@pytest.mark.parametrize("q", [
    "how is reliance doing?", "what is P/E?", "and its margins?", "compare TCS and Infosys", "what does this page show",
    "if you hold a share for a year, how is the gain taxed?", "what is a portfolio manager", "how do mutual funds work",
    "explain beta of a portfolio", "what is a watchlist",
])
def test_a_general_question_still_goes_to_the_writer(q):
    assert not owndata.is_own(q) and not owndata.asks(q), q


def test_a_chat_that_carries_the_members_own_data_stays_home():
    plain = [{"role": "user", "content": "how is reliance doing?"}, {"role": "assistant", "content": "Reliance's figures read as steady."}]
    assert not owndata.asks("and its margins?", plain)
    assert owndata.asks("and its margins?", [{"role": "user", "content": "what is in my portfolio"}, {"role": "assistant", "content": "x"}])
    for a in ("- Your Equity portfolio on FinLit holds 3 companies, worth ₹1.2 Cr", "- Your watchlists on FinLit, as you saved them",
              "You hold 40 shares of Reliance.", "you hold BSE on your Equity portfolio", "Compared all 5 of your companies"):
        assert owndata.asks("and TCS?", [{"role": "user", "content": "tell me"}, {"role": "assistant", "content": a}]), a
    assert not owndata.asks("and TCS?", [{"role": "user", "content": "tax?"}, {"role": "assistant", "content": "If you hold a share for a year ..."}])
    assert owndata.asks("how is reliance doing?", [], whatsnew={"companies": []})                    # the route found a what's-new question
    assert "own_data" in ladder.REASONS


def test_the_outside_tool_lists_carry_no_account_tool_and_the_default_list_is_unchanged():
    default = [d["name"] for d in T.definitions()]
    outside = T.definitions(account=False)
    names = [d["name"] for d in outside]
    assert T.ACCOUNT == {"get_my_portfolio", "get_my_funds", "get_my_watchlists", "get_my_past_chats", "get_my_exposure"}
    assert T.ACCOUNT <= set(default) and not T.ACCOUNT & set(names)
    assert names == [n for n in default if n not in T.ACCOUNT]                                      # same order: one fixed list, one cache entry
    risk = next(d for d in outside if d["name"] == "portfolio_risk")
    assert "use_my_portfolio" not in risk["input_schema"]["properties"] and "holdings" in risk["input_schema"]["properties"]
    assert "use_my_portfolio" in next(d for d in T.definitions() if d["name"] == "portfolio_risk")["input_schema"]["properties"]
    assert T.ACCOUNT_WORDS["portfolio_risk"] in next(d for d in T.definitions() if d["name"] == "portfolio_risk")["description"]   # the words dropped exist
    assert "use_my_portfolio" not in json.dumps(outside) and "member's own portfolio" not in risk["description"]
    assert json.dumps(T.definitions(account=False)) == json.dumps(outside)                          # byte for byte the same each time
    for flavour in (openai_engine.definitions(), perplexity_engine.definitions()):
        fn = [d.get("name") for d in flavour if d.get("type") == "function"]
        assert fn and not T.ACCOUNT & set(fn)
        assert "use_my_portfolio" not in json.dumps(flavour)


async def test_the_runner_refuses_account_tools_for_the_writer_without_reading_anything():
    class NoGateway:
        async def json(self, *a, **k):
            raise AssertionError("an account read was made for the writer")
    for name in sorted(T.ACCOUNT):
        out = await T.run_outside(NoGateway(), name, {})
        assert out["error"] is True and "not read for this answer" in out["text"]
    out = await T.run_outside(NoGateway(), "portfolio_risk", {"use_my_portfolio": True})
    assert out["error"] is True and "not read for this answer" in out["text"]


# ------------------------------------------------------------------------------------------------------------------ 2. the network layer

def _sse(blocks: List[Dict[str, Any]], stop: str) -> bytes:
    """A scripted Messages stream: each block is {"text": "..."} or {"tool": name, "input": {...}}."""
    ev = [("message_start", {"type": "message_start", "message": {"id": "msg_w1b", "type": "message", "role": "assistant", "model": "m",
                                                                  "content": [], "stop_reason": None, "stop_sequence": None,
                                                                  "usage": {"input_tokens": 10, "output_tokens": 1}}})]
    for i, b in enumerate(blocks):
        if "tool" in b:
            ev.append(("content_block_start", {"type": "content_block_start", "index": i,
                                               "content_block": {"type": "tool_use", "id": f"toolu_{i}", "name": b["tool"], "input": {}}}))
            ev.append(("content_block_delta", {"type": "content_block_delta", "index": i,
                                               "delta": {"type": "input_json_delta", "partial_json": json.dumps(b["input"])}}))
        else:
            ev.append(("content_block_start", {"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}}))
            ev.append(("content_block_delta", {"type": "content_block_delta", "index": i, "delta": {"type": "text_delta", "text": b["text"]}}))
        ev.append(("content_block_stop", {"type": "content_block_stop", "index": i}))
    ev.append(("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 20}}))
    ev.append(("message_stop", {"type": "message_stop"}))
    return "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in ev).encode()


ANSWER = ("**Reliance's** latest quarter, as filed, shows revenue and profit described below.\n\n- Revenue: as reported in the latest results.\n"
          "- Net profit: as reported in the latest results.\n\nWhat it means: the figures are those filed.")


class Wire:
    """The real SDK client over a transport that keeps the bytes of every request and answers each with the next scripted turn."""

    def __init__(self, turns: List[bytes]):
        self.turns, self.bodies, self.hosts = list(turns), [], []

        def handle(request: httpx.Request) -> httpx.Response:
            self.hosts.append(request.url.host)
            self.bodies.append(request.read().decode())
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=self.turns.pop(0))
        self.client = anthropic.AsyncAnthropic(api_key="sk-test", max_retries=0,
                                               http_client=httpx.AsyncClient(transport=httpx.MockTransport(handle)))

    @property
    def everything(self) -> str:
        return "\n".join(self.bodies)


async def holder(app, email: str):
    """A Gold member with every kind of account data, each value one that appears nowhere else: their name, phone, holdings (47 RELIANCE at
    ₹24,17,963), a watchlist named "Quillfeather Picks", a price alert at ₹31,23,759 and a saved fact. Seven digits each, so a time's six digits
    of microseconds can never hold one by chance."""
    m = await signed_in(app, email, plan="gold")
    uid = await uid_of(m)
    async with app.state.store.pool.acquire() as c:
        await c.execute("UPDATE users SET name = 'Zorawar Quillfeather' WHERE id::text = $1", uid)
    await closes(app, {"RELIANCE": 2950, "TCS": 3500})
    await put_state(app, uid, [h("RELIANCE", 47, 2417963, owned=True), h("TCS", 13, 3111847, owned=True)],
                    lists=[{"id": "q1", "name": "Quillfeather Picks", "symbols": ["RELIANCE", "INFY"]}])
    await alert(app, uid, value=3123759)
    r = await m.post("/api/ask/facts", json={"text": "I am a retired schoolteacher saving for my granddaughter Ishvari"})
    assert r.status_code == 201, r.text
    await clear_cache(app)
    async with app.state.store.pool.acquire() as c:
        row = dict(await c.fetchrow("SELECT * FROM users WHERE id::text = $1", uid))
    return m, uid, row


def private_values(uid: str, row: Dict[str, Any]) -> List[str]:
    """Every value of the member's own that must never leave: their id, every text field of their account row of 5 characters or more (email, name,
    phone ...), and the values of their lists, alert and saved fact."""
    out = [uid, "Zorawar", "Quillfeather", "Ishvari", "schoolteacher", "2417963", "24,17,963", "2,417,963", "3123759", "31,23,759", "3,123,759", "1,38,650", "138650", "3111847", "31,11,847", "3,111,847",
           "47 shares", "13 shares", "member_relation", "get_my_", "use_my_portfolio"]
    out += [str(v) for k, v in row.items() if isinstance(v, str) and len(v) >= 5 and k not in ("plan", "status", "role", "tier", "plan_legacy")
            and not v.startswith("$")]                                                                # the password hash is never read; skipped
    return out


def assert_clean(wire: Wire, uid: str, row: Dict[str, Any]) -> None:
    assert wire.bodies, "the writer was not asked"
    text = wire.everything
    leaked = [v for v in private_values(uid, row) if v in text]
    assert not leaked, f"account data in the request to the writer: {leaked}"
    # the plan is not named (the coordinator: the tools apply it on FinLit's server), nor an earlier chat ("since you last asked")
    assert "The member's plan: " not in text and "plan: Gold" not in text and '"plan": "gold"' not in text and '"plan":"gold"' not in text
    assert "<since_last_asked" not in text and "<said_before>" not in text and "<whats_new_for_you>" not in text
    for body in wire.bodies:
        sent = json.loads(body)
        last = next(m["content"] for m in reversed(sent["messages"]) if m["role"] == "user" and isinstance(m["content"], str))
        assert re.match(r"\[Today is \d{2} \w{3} \d{4} \(India\)\.(?: The member (?:is on|opened FinLit AI on) the page of [A-Z0-9&-]+[^\]]*)?\]", last), last[:200]
        names = {t.get("name") for t in sent.get("tools", [])}
        assert not names & T.ACCOUNT and "metadata" not in sent


@pg
async def test_first_turn_a_holder_watcher_and_alert_setter_sends_no_account_data(app):
    m, uid, row = await holder(app, "w1b-first@example.com")
    wire = Wire([_sse([{"text": ANSWER}], "end_turn")])
    enable(app, wire.client)
    r, ev = await asked(m, "how is reliance doing?", symbol="RELIANCE")
    assert r.status_code == 200 and ev[-1][0] == "done" and ev[-1][1]["engine"] == "claude" and len(wire.bodies) == 1
    assert_clean(wire, uid, row)
    names = [e for e, _ in ev]
    assert "relation" in names                       # the member still sees their own tags; they are built here and never sent
    assert any(t["text"] == "You hold this" for t in dict(ev)["relation"]["tags"])


@pg
async def test_a_follow_up_sends_no_account_data(app):
    m, uid, row = await holder(app, "w1b-follow@example.com")
    wire = Wire([_sse([{"text": ANSWER}], "end_turn")])
    enable(app, wire.client)
    history = [{"role": "user", "content": "how is reliance doing?"}, {"role": "assistant", "content": ANSWER}]
    r, ev = await asked(m, "and its margins?", symbol="RELIANCE", history=history)
    assert r.status_code == 200 and ev[-1][0] == "done" and ev[-1][1]["engine"] == "claude" and len(wire.bodies) == 1
    assert_clean(wire, uid, row)


@pg
async def test_asked_from_the_portfolio_page_sends_no_account_data(app):
    m, uid, row = await holder(app, "w1b-page@example.com")
    wire = Wire([_sse([{"text": ANSWER}], "end_turn")])
    enable(app, wire.client)
    r, ev = await asked(m, "what does this page show?", page="/portfolio")
    assert r.status_code == 200 and ev[-1][0] == "done" and len(wire.bodies) == 1
    assert_clean(wire, uid, row)
    assert '"/portfolio' not in wire.everything and "/portfolio)" not in wire.everything and "asked from FinLit's" not in wire.everything


@pg
async def test_an_earlier_chat_is_shown_to_the_member_but_never_sent(app):
    from test_ask import store_prism
    from test_ask_since import earlier
    await store_prism(app, final=71, label="Strong")
    m, uid, row = await holder(app, "w1b-since@example.com")
    await earlier(app, uid)                                            # "prism score?" on Reliance, two hours ago, Prism 68 then
    wire = Wire([_sse([{"text": ANSWER}], "end_turn")])
    enable(app, wire.client)
    r, ev = await asked(m, "prism score?", symbol="RELIANCE")
    assert r.status_code == 200 and ev[-1][0] == "done" and "since" in [e for e, _ in ev]   # the member still sees what changed
    assert_clean(wire, uid, row)
    # the earlier figure is not in the question's turn: 68 as a figure of its own (68, 68.0, 68/100), not two digits inside another number. The turn
    # carries clock times with microseconds, and "23:06:53.976874" failed a plain "68" search on the train of 24 Dec 2026.
    turn = json.dumps([json.loads(b)["messages"][-1] for b in wire.bodies])
    assert not EARLIER_68.search(turn), EARLIER_68.search(turn)


@pytest.mark.parametrize("text,leaks", [
    ("Prism was 68 then", True), ("68/100", True), ('\\"final\\":68.0,', True), ("from 68, now 71", True), ("(68)", True),
    ("2026-12-24T23:06:53.976874+00:00", False), ("high 1168.5", False), ("volume 866833", False), ("up 0.68%", False),
    ("Rs 1,68,234 Cr", False), ("[71,68]", True), ("68 then 71", True)])
def test_the_earlier_figure_is_found_as_a_figure_never_inside_another_number(text, leaks):
    assert bool(EARLIER_68.search(text)) is leaks


@pg
async def test_an_account_tool_the_writer_asks_for_is_refused_and_nothing_is_read(app):
    m, uid, row = await holder(app, "w1b-tool@example.com")
    wire = Wire([_sse([{"tool": "get_my_portfolio", "input": {}}, {"tool": "portfolio_risk", "input": {"use_my_portfolio": True}}], "tool_use"),
                 _sse([{"text": ANSWER}], "end_turn")])
    enable(app, wire.client)
    r, ev = await asked(m, "how is reliance doing?", symbol="RELIANCE")
    assert r.status_code == 200 and ev[-1][0] == "done" and len(wire.bodies) == 2
    second = json.loads(wire.bodies[1])
    results = [b for msg in second["messages"] if isinstance(msg.get("content"), list) for b in msg["content"]
               if b.get("type") == "tool_result" and b.get("tool_use_id") in ("toolu_0", "toolu_1")]          # the writer's two calls (not the reads made first)
    assert len(results) == 2 and all(b.get("is_error") for b in results)
    assert all("not read for this answer" in json.dumps(b) for b in results)
    leaked = [v for v in private_values(uid, row) if v not in ("get_my_", "use_my_portfolio") and v in wire.everything]
    assert not leaked, leaked                        # the tool names come back in the writer's own tool_use turn; no value does


@pg
@pytest.mark.parametrize("q,kw", [
    ("what is in my portfolio and my watchlist", {}),
    ("how is my portfolio doing today", {"page": "/portfolio"}),
    ("what is on my watchlist", {"page": "/watchlist"}),
    ("anything new in my holdings?", {}),
    ("and how is TCS doing?", {"history": [{"role": "user", "content": "what do I own"},
                                           {"role": "assistant", "content": "- Your Equity portfolio on FinLit holds 2 companies."}]}),
    ("and its margins?", {"symbol": "RELIANCE", "history": [{"role": "user", "content": "how is reliance doing?"},
                                                             {"role": "assistant", "content": "You hold 47 shares of Reliance."}]}),
])
async def test_a_question_about_the_members_own_data_is_answered_at_home_with_no_request(app, q, kw):
    m, uid, row = await holder(app, f"w1b-own-{abs(hash(q)) % 100000}@example.com")
    wire = Wire([])
    enable(app, wire.client)
    r, ev = await asked(m, q, **kw)
    assert r.status_code == 200 and ev[-1][0] == "done", r.text
    done = ev[-1][1]
    assert wire.bodies == [] and done["reason"] == "own_data" and done["engine"] != "claude", done
    assert "".join(d["text"] for e, d in ev if e == "text").strip()


@pg
async def test_the_members_own_portfolio_is_still_answered_from_their_lists(app):
    m, uid, row = await holder(app, "w1b-mine@example.com")
    wire = Wire([])
    enable(app, wire.client)
    r, ev = await asked(m, "what is in my portfolio")
    words = "".join(d["text"] for e, d in ev if e == "text")
    assert wire.bodies == [] and ev[-1][1]["reason"] == "own_data"
    assert "RELIANCE" in words or "Reliance" in words, words


# ------------------------------------------------------------------------------------------------------------------ 3. fail closed

def test_every_tool_is_classed_public_or_account_and_an_unclassed_one_never_reaches_the_writer(monkeypatch):
    from finlit.ask import world as W
    names = [t.name for t in T.TOOLS + W.TOOLS]
    unclassed = sorted(set(names) - T.PUBLIC - T.ACCOUNT)
    assert not unclassed, f"class these tools in ask/tools.py (PUBLIC or ACCOUNT) before they ship: {unclassed}"
    assert not T.PUBLIC & T.ACCOUNT and T.PUBLIC | T.ACCOUNT == set(names)
    # a tool added later and not classed: never offered to the outside writer, refused if asked, still offered to FinLit's own uses
    new = T.Tool("get_member_notes", "Notes", "The member's notes.", {}, T.TOOLS[0].handler)
    monkeypatch.setattr(T, "TOOLS", [*T.TOOLS, new])
    assert "get_member_notes" in [d["name"] for d in T.definitions()]
    assert "get_member_notes" not in [d["name"] for d in T.definitions(account=False)]


async def test_an_unclassed_tool_is_refused_without_a_read():
    class NoGateway:
        async def json(self, *a, **k):
            raise AssertionError("read")
    out = await T.run_outside(NoGateway(), "get_member_notes", {})
    assert out["error"] is True and "not read for this answer" in out["text"]


def test_the_note_is_built_from_listed_blocks_only():
    b = owndata.Blocks()
    for name in ("route", "since", "relation", "facts", "whatsnew", "a_new_block_nobody_listed", "depth", "followup"):
        b.add(name, f"<{name}>")
    assert b.text() == "<route>\n<depth>\n<followup>"
    assert b.dropped == ["since", "relation", "facts", "whatsnew", "a_new_block_nobody_listed"]
    assert not {"since", "relation", "facts", "whatsnew"} & owndata.OUTSIDE_BLOCKS
    b.add("page", "")                                   # an empty block adds nothing
    assert b.text() == "<route>\n<depth>\n<followup>"


@pytest.mark.parametrize("page,named", [("/portfolio", None), ("/holdings", None), ("/watchlist", None), ("/watchlists", None), ("/alerts", None),
                                        ("/account/ai", None), ("/mf-portfolio", None), ("/world/alerts", None), ("/world/digest", None),
                                        ("/brief", None), ("/my-investments", None), ("/console", None), ("/dashboard", None),
                                        ("/a-member-page-added-later", None), ("/stocks/RELIANCE/../../portfolio", None), ("", None), (None, None),
                                        ("/stocks/RELIANCE", "/stocks/RELIANCE"), ("/stocks/RELIANCE?tab=holdings&u=42", "/stocks/RELIANCE"),
                                        ("/learn/banks", "/learn/banks"), ("/funds/120503", "/funds/120503"), ("/etfs/NIFTYBEES", "/etfs/NIFTYBEES"),
                                        ("/ipo/all", "/ipo/all"), ("/sectors/banks", "/sectors/banks"), ("/news#top", "/news"),
                                        ("/results/quarter", "/results/quarter"), ("/glossary/roe", "/glossary/roe"), ("/world", "/world"),
                                        ("/world/drivers/US10Y", "/world/drivers/US10Y")])
def test_only_a_page_on_the_public_list_is_named_to_the_writer(page, named):
    """Fail closed (the coordinator's review): a page not on owndata.PUBLIC_PAGE, a member page added later included, is never named, and a
    public page goes without its query string."""
    assert owndata.public_page(page) == named


# ------------------------------------------------------------------------------------------------------------------ 4. our own templates stay home

def _own_templates() -> List[str]:
    """Every answer of ours that writes a member's own data, as the member gets it: the portfolio and watchlist answers (ladder.my_lines, all
    their cases), what's new (whatsnew.answer), and the relation lines (mine.lines)."""
    import datetime as dt
    from finlit.ask import mine, whatsnew
    held = {"holdings": [{"symbol": "RELIANCE", "quantity": 47, "figures": {"name": "Reliance Industries", "price": 2950.0, "changePct": 1.2,
                                                                         "priceAsOf": "2026-12-24", "status": "ready"}},
                         {"symbol": "TCS", "quantity": None, "figures": {"name": "TCS", "price": 3500.0, "status": "ready"}}]}
    full = {"holdings": [dict(held["holdings"][0])]}
    lists = {"lists": [{"name": "Quillfeather Picks", "companies": [{"symbol": "INFY", "name": "Infosys"}]}]}
    out = ["\n".join(ladder.my_lines("portfolio", held)), "\n".join(ladder.my_lines("portfolio", full)),
           "\n".join(ladder.my_lines("watchlist", lists)), "\n".join(ladder.my_lines("portfolio", {"holdings": []})),
           "\n".join(ladder.my_lines("watchlist", {"lists": []})), "\n".join(ladder.my_lines("portfolio", held, plan="free")), whatsnew.NOTHING_KEPT]
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    for how, link in (("hold", "you hold 47 shares; 100.0% of your Equity portfolio by value, close 24 Dec 2026"),
                      ("list", "on your Equity portfolio, no quantity saved"), ("watch", "on your watchlist 'IT'")):
        plan = {"companies": [{"symbol": "TCS", "how": how, "link": link, "since": since, "row": None, "before": None, "now": None}]}
        entries, _ = whatsnew.build(plan, [], "gold")
        out.append(whatsnew.answer(entries))
    eq = {"qty": 47, "value": 138650.0, "close": 2950.0, "closeOn": "2026-12-24", "weight": 62.0, "rank": 1, "of": 2}
    fund = {"name": "Quill Flexi Cap", "pct": 4.2, "asOf": "2026-11-30", "amount": 21000.0, "navOn": "2026-12-23"}
    for f in ({"equity": {**eq, "cost": {"kind": "entered", "avg": 2417.0, "invested": 113599.0}}},
              {"equity": {**eq, "weight": None, "cost": {"kind": "statement", "avg": 2417.0, "on": "2026-03-31"}}},
              {"equity": {"qty": None, "closeOn": "2026-12-24"}}, {"equity": {"qty": None, "sold": True, "closeOn": "2026-12-24"}},
              {"funds": [fund]}, {"etfs": [{**fund, "priceOn": "2026-12-23"}]},
              {"watchlists": ["Quillfeather Picks"]}, {"watchlists": ["A", "B"]},
              {"alerts": [{"label": "Price", "op": "above", "value": 3123, "unit": "₹"}]},
              {"alerts": [{"label": "Results", "op": "event", "value": None, "firedAt": "2026-12-20"}]}):
        out.append(" ".join(mine.lines(f, "RELIANCE")))
    return out


def test_every_template_of_ours_that_writes_a_members_own_data_keeps_the_chat_home():
    """A follow-up after any of these answers is answered at home: a changed template that stops matching fails here instead of leaking."""
    for text in _own_templates():
        assert text.strip(), "a template wrote nothing"
        assert owndata.asks("and how is TCS doing?", [{"role": "user", "content": "tell me more"}, {"role": "assistant", "content": text}]), text
