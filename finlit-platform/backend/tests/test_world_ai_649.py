"""Global Desk Part 20 (docs/WORLD.md D121-D124, task #649): FinLit AI and MCP integration.

"FinLit AI answers questions about world stories, drivers, sector heat, analogs and a stock's global links from the desk's own data (tools in
finlit/ask, the page register), within the plan allowances (D4), with the fixed labels and the wording checker; the same tools are exposed
read-only through FinLit's MCP server. Hidden while the desk is closed."

What must hold:
- the seven desk tools read only the desk's own routes (no other host), each answer names its desk page, AI text keeps D5's fixed label;
- the tool list sent to the model has them only while the desk is open to the member; the list without them is byte for byte the old one;
- a written answer that read the desk passes the desk's wording checker or is withheld, and carries "AI-assisted · not reviewed";
- written questions are counted by the ask route's own allowance (ask/quota.py); pre-answered story questions answer for every plan and count nothing;
- MCP lists the same tools read-only only while the desk is open, and a call while it is closed gets the desk's closed line;
- the question set: 26 fixed questions, each with the desk tools it must read first and a grounded answer, with a mocked model (no AI is called)."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import world_strings as WS
from finlit.ask import pages as P, service, tools as T, world as W
from finlit.mcp import server as mcp_server
from finlit.mcp.gateway import ToolError
from finlit.world import api as wapi
from finlit.world import questions as Q
from finlit.world import wording as WW
from test_ask import FakeClient, FakeGateway, ask, enable
from test_auth import anon, app, make_admin, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_ask_sectors import TOOLS_SHA256


@pytest.fixture(autouse=True)
def _mcp_admin_gate_open(monkeypatch):
    """21 Dec 2026: POST /mcp answers administrators only (finlit/mcp/server.py admin_allowed). These tests check the protocol and the tools,
    so their anonymous test client is let through; the gate itself is tested in test_mcp_admin_only.py."""
    from finlit.mcp import server as _srv

    async def _yes(request):
        return True
    monkeypatch.setattr(_srv, "admin_allowed", _yes)

pg = pytest.mark.integration
BACKEND = Path(__file__).resolve().parents[1]

# ------------------------------------------------------------------------------------------------ the desk's answers, planted
STORY = {"id": 501, "title": "OPEC+ agrees deeper output cuts from January",
         "summary": {"text": "OPEC+ members agreed to deeper output cuts from January, several outlets report.", "label": "AI-assisted · Not reviewed"},
         "facts": "Reported by 7 outlets since 05:30 IST. Names: OPEC+, Saudi Arabia.", "outletsText": "7 outlets · first reported 05:30 IST",
         "firstSeenText": "05:30 IST", "lastSeenText": "08:10 IST", "official": False, "officialSource": None, "hiddenText": None,
         "lead": {"outlet": "Reuters", "url": "https://example.org/opec-cuts", "kind": "media", "kindLabel": "Media report"},
         "importance": {"score": 71.4, "level": "high", "label": "High"},
         "drivers": [{"code": "crude-oil", "name": "Crude oil"}, {"code": "opec", "name": "OPEC+ supply"}],
         "sectors": [{"code": "IN0301", "name": "Oil, Gas & Consumable Fuels"}], "countries": ["SA"],
         "reports": [{"outlet": "Reuters", "title": "OPEC+ agrees deeper cuts", "url": "https://example.org/opec-cuts", "publishedAt": "2026-12-11T00:00:00Z"}],
         "timeline": {"steps": [{"text": "First reported by Reuters (media report)"}]}}
STORY2 = {**STORY, "id": 502, "title": "US Treasury yields climb after the Fed minutes", "summary": None, "facts": "Reported by 4 outlets since 01:10 IST.",
          "outletsText": "4 outlets · first reported 01:10 IST", "drivers": [{"code": "us-yields", "name": "US yields"}], "sectors": []}
IMPACT = {"storyId": 501, "title": STORY["title"], "state": "linked", "signedIn": True, "companiesNote": "", "caveats": ["A rule describes a channel, not a forecast."],
          "noLink": None, "asOf": {"taggedAt": "2026-12-11T02:00:00Z", "rules": "2026-12-01", "library": "2026-12-01"},
          "drivers": [{"code": "crude-oil", "name": "Crude oil", "familyLabel": "Energy", "moveLine": "When crude oil prices rise", "matchLabel": "Strong match",
                       "href": "/world/drivers/crude-oil", "because": [{"method": "keyword", "label": "Words", "items": ["output cuts"], "line": "The headline names OPEC+ output cuts."}],
                       "channels": [{"code": "input-cost", "name": "Input cost", "mechanismLabel": "Input cost", "line": "What a business pays for raw materials, fuel and power.",
                                     "rules": [{"name": "Paints", "levelLabel": "Basic industry", "effectLabel": "Headwind", "strengthLabel": "Direct link",
                                                "line": "When crude oil prices rise, companies in Paints tend to pay more for raw materials.",
                                                "why": "Crude-linked solvents and monomers are a large part of raw materials.", "caveat": ""}]},
                                    {"code": "realisation", "name": "Realisation", "mechanismLabel": "Revenue", "line": "What a business earns per unit sold.",
                                     "rules": [{"name": "Oil, Gas & Consumable Fuels", "levelLabel": "Sector", "effectLabel": "Tailwind", "strengthLabel": "Clear link",
                                                "line": "When crude oil prices rise, companies in Oil, Gas & Consumable Fuels tend to earn more per barrel.",
                                                "why": "Upstream producers sell at world prices.", "caveat": "Refiners' margins can move the other way."}]}]}],
          "v2": {"state": "card", "engine": "v2", "cardId": 9, "label": "AI-assisted · not reviewed", "event": {"name": "Supply decision"}, "tierLabel": "Medium",
                 "criteria": ["A direct link in FinLit's rules."], "evidence": [{"id": "r1", "kindLabel": "Rule", "line": "Rule 41: crude oil and Paints, input cost."}],
                 "sectors": [], "companies": [], "caveats": [], "reviewed": False}}
STORIES = {"stories": [STORY, STORY2], "count": 2, "total": 2, "totals": {"updatedText": "Updated 08:12 IST"}, "asOf": "2026-12-11T02:42:00+00:00"}
DRIVERS = {"drivers": [{"code": "crude-oil", "name": "Crude oil", "familyLabel": "Energy", "moveLine": "When crude oil prices rise", "channels": [{"name": "Input cost"}]},
                       {"code": "rupee", "name": "Rupee", "familyLabel": "Currency and flows", "moveLine": "When the rupee weakens", "channels": [{"name": "Export earnings"}]}],
           "reverseNote": "A fall tends to work the other way.", "asOf": "2026-12-01T00:00:00Z"}
DRIVER = {"code": "crude-oil", "name": "Crude oil", "what": "The price of Brent crude, India's main import.", "reading": {"latest": 84.2, "unit": "US$ a barrel", "source": "EIA"},
          "channels": [{"name": "Input cost", "rules": [{"name": "Paints", "line": "When crude oil prices rise, companies in Paints tend to pay more for raw materials."}]}],
          "asOf": "2026-12-10T00:00:00Z"}
HEAT = {"window": "24h", "label": "Exposure map, not a forecast", "asOf": "2026-12-11T02:40:00Z",
        "sectors": [{"code": "IN0202", "name": "Consumer Durables", "cells": [{"driver": "crude-oil", "intensity": 62, "rules": ["Paints: Headwind"]}]}],
        "drivers": [{"code": "crude-oil", "name": "Crude oil", "stories": 3, "moveLine": "Brent moved 4.1% in 24 hours, against a usual move of 1.6%."}]}
ANALOGS = {"trigger": "brent_up_5pct_week", "label": "Brent up 5% or more in a week", "horizon": 5, "asOf": "2026-12-10",
           "rows": [{"sector": "Paints", "n": 14, "median": -1.8, "iqr": [-3.2, 0.4], "above": 4, "sample": "2012-2026"}]}
EVENTS = {"kind": "usfda", "label": "US FDA warning letters and import alerts", "asOf": "2026-12-10", "rows": [{"window": "[0,+5]", "n": 23, "meanCar": -2.1}]}
BRIEF = {"edition": "morning", "title": "India pre-open brief", "asOf": "2026-12-11T02:20:00Z", "label": "Automated brief",
         "lines": ["GIFT Nifty last traded at 24,310, 0.4% above the Nifty 50's close.", "Brent settled at US$84.2 a barrel."]}
EVENING = {**BRIEF, "edition": "evening", "title": "Evening wrap", "lines": ["The Nifty 50 closed at 24,215."]}


def links_view(name, key):
    return {"kind": "stock", "key": key, "name": name, "title": f"Global links: {name}", "asOf": "2026-12-11T02:00:00Z",
            "drivers": [{"code": "crude-oil", "name": "Crude oil", "routes": [{"line": f"When crude oil prices rise, companies in Paints tend to pay more for raw materials."}]}],
            "stories": [{"id": 501, "title": STORY["title"], "how": "Linked through a channel rule"}]}


ROUTES = {"/api/world/stories": STORIES, "/api/world/stories/501": {"stories": [STORY], "asOf": STORIES["asOf"]}, "/api/world/stories/501/impact": IMPACT,
          "/api/world/drivers": DRIVERS, "/api/world/drivers/crude-oil": DRIVER, "/api/world/sector-heat": HEAT, "/api/world/analogs": ANALOGS,
          "/api/world/events": EVENTS, "/api/world/brief": BRIEF, "/api/world/links/stock/ASIANPAINT": links_view("Asian Paints", "ASIANPAINT"),
          "/api/world/links/stock/RELIANCE": links_view("Reliance Industries", "RELIANCE"), "/api/world/links/fund/119551": links_view("A flexi cap fund", "119551"),
          "/api/world/links/etf/NIFTYBEES": links_view("Nippon India ETF Nifty 50 BeES", "NIFTYBEES"), "/api/world/links/sector/paints": links_view("Paints", "paints")}


class DeskGateway(FakeGateway):
    """The desk's routes with their parameters: the evening edition of the brief answers with the wrap."""

    def __init__(self, answers=ROUTES):
        super().__init__(answers)
        self.params = []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.params.append((path, params))
        if path == "/api/world/brief" and (params or {}).get("edition") == "evening":
            self.paths.append(path)
            return EVENING
        return await super().json(path, params, method=method, body=body, subject=subject)


# ------------------------------------------------------------------------------------------------ constants and the tool list
def test_the_closed_line_and_the_label_are_the_desks_own():
    assert W.CLOSED == wapi.CLOSED and W.LABEL == WW.LABEL_AI_NOT_REVIEWED == "AI-assisted · not reviewed"
    assert not W.check(W.WITHHELD) and not W.check(W.NOTE) and not W.check(W.LABEL_NOTE)


def test_the_tool_list_has_the_desk_tools_only_while_the_desk_is_open():
    closed, opened = T.definitions(False), T.definitions(True)
    assert T.definitions() == closed                                     # no member answered yet: the desk's tools are not offered
    assert hashlib.sha256(json.dumps(closed, ensure_ascii=False, sort_keys=True).encode()).hexdigest() == TOOLS_SHA256   # byte for byte the old list
    names = [d["name"] for d in opened]
    assert names[:len(closed)] == [d["name"] for d in closed] and "web_search" not in names     # WRITER PR 2: no web search, so the desk's come last
    assert names[len(closed):] == [t.name for t in W.TOOLS] and len(W.TOOLS) == 7
    assert not any(n in W.NAMES for n in (d["name"] for d in closed))
    token = W.OPEN.set(True)
    try:
        assert T.definitions() == opened
    finally:
        W.OPEN.reset(token)
    for t in W.TOOLS:                                                     # read-only, closed world, every string describes
        lst = t.listing()
        assert lst["annotations"]["readOnlyHint"] is True and lst["annotations"]["destructiveHint"] is False and lst["annotations"]["openWorldHint"] is False
        assert not WW.check(t.description, "desk") and json.dumps(lst)
    assert hashlib.sha256(json.dumps(opened, ensure_ascii=False, sort_keys=True).encode()).hexdigest() == OPEN_SHA256


OPEN_SHA256 = "e612b07c79b3223baa0f9a72645ba0f484843258345dd580e8757341dd0e6ef2"   # WRITER PR 2 (26 Dec 2026): no web search, so the desk's tools close the list (tests/test_ask_sectors.py says what else changed); was f09aada0…, from task #882 (23 Dec 2026, merged over main): get_earnings_calls after get_official_monthly_data, before screen_shareholding (a company's earnings calls, their filings and the stored call summary; plan A8; checked: the list without it hashes to f2853cd7…, main's); was f2853cd7…, from task #884 (23 Dec 2026, merged over main): get_trade_policy (DGFT's trade-policy notices; checked: the list without it hashes to ab7d00b1…, main's); was ab7d00b1…, from task #842 (21 Dec 2026): get_insider_trades and get_official_monthly_data, after get_unlisted_company (checked: the list without them hashes to db447c1c…); was db447c1c…, from task #806 (21 Dec 2026): get_unlisted_company (checked: the list without it hashes to af4d678e…); was af4d678e…, from task #867 point 7 (21 Dec 2026): get_my_past_chats after get_my_watchlists; was fbb5fd96…, from task #883 (21 Dec 2026): get_company_brief (was bbb772ed…); task #839 (D3, 20 Dec 2026): the company report's sections add "promises" (was 8be72fd7…); task #867 (20 Dec 2026): the web search never reads a competitor's site (blocked_domains); was 29f3b948…, from task #825 (plan A6, 18 Dec 2026): get_government_schemes before the risk tools (was 743073d6…); task #769 (18 Dec 2026): get_my_exposure after get_my_watchlists (was 6194d8ce…); task #760 (18 Dec 2026): read_finlit_page says the Learn docs answer a query with their parts too (was f1047d58…); before that, the owner (15 Dec 2026): the forecast tool says "(Platinum)", not "(Gold)" (was a7af4c40…); before that, task #719: the MCP tool descriptions say only what they return (was 391248…). Before that: the list with the desk's seven tools (task #649), on top of task #640's FinLit Learn docs in read_finlit_page (was e7966d4e…; main moved under it, 893091… → 391248…)


# ------------------------------------------------------------------------------------------------ the tools, on planted routes
async def run(name, args, gw=None):
    gw = gw or DeskGateway()
    out = await T.run(gw, name, args)
    return out, gw


async def test_stories_read_the_desk_route_with_its_filters_and_cite_the_desk():
    out, gw = await run("get_world_stories", {"hours": 24, "driver": "crude-oil", "importance": "high", "limit": 5})
    assert not out["error"]
    env = json.loads(out["text"])
    assert gw.params == [("/api/world/stories", {"hours": 24, "limit": 5, "driver": "crude-oil", "importance": "high"})]
    assert env["data"]["page"] == {"title": "Global Desk", "link": "/world"} and "Cite this FinLit page in the answer: Global Desk (/world)." in env["notes"]
    s = env["data"]["stories"][0]
    assert s["page"] == "/world/story/501" and s["summary"]["label"] == "AI-assisted · not reviewed" and s["drivers"] == ["Crude oil", "OPEC+ supply"]
    assert env["source"] == W.SOURCE and env["asOf"] == STORIES["asOf"]
    assert (await run("get_world_stories", {"hours": 30}))[0]["text"] == "Invalid arguments: hours is 6, 24, 48 or 72."


async def test_one_story_carries_its_impact_card_with_channels_sectors_evidence_and_labels():
    out, gw = await run("get_world_story", {"story_id": 501})
    env = json.loads(out["text"])
    assert gw.paths == ["/api/world/stories/501", "/api/world/stories/501/impact"]
    card = env["data"]["howItReachesIndia"]
    ch = card["drivers"][0]["channels"]
    assert [c["channel"] for c in ch] == ["Input cost", "Realisation"] and ch[0]["sectors"][0]["sector"] == "Paints"
    assert ch[1]["sectors"][0]["caveat"] == "Refiners' margins can move the other way." and card["drivers"][0]["page"] == "/world/drivers/crude-oil"
    assert card["v2"]["label"] == "AI-assisted · not reviewed" and card["v2"]["evidence"][0]["line"].startswith("Rule 41") and "cardId" not in card["v2"]
    assert env["data"]["page"]["link"] == "/world/story/501"
    # a plan without the card part still gets the story; a closed desk ends the answer with the desk's own line
    gw2 = DeskGateway({**ROUTES, "/api/world/stories/501/impact": ToolError("This is part of the Gold plan. It is not included in this member's plan.")})
    env2 = json.loads((await run("get_world_story", {"story_id": 501}, gw2))[0]["text"])
    assert env2["data"]["howItReachesIndia"] == {"unavailable": "This is part of the Gold plan. It is not included in this member's plan."}
    assert (await run("get_world_story", {"story_id": 0}))[0]["text"].startswith("Invalid arguments") is False   # clamped to 1: not on the desk
    closed = DeskGateway({p: ToolError(W.CLOSED + " It is not included in this member's plan.") for p in ROUTES})
    for name, args in (("get_world_story", {"story_id": 501}), ("get_world_stories", {}), ("get_sector_heat", {}), ("get_global_links", {"kind": "stock", "id": "ASIANPAINT"})):
        got = (await run(name, args, closed))[0]
        assert got == {"text": W.CLOSED, "error": True}, name


async def test_driver_heat_analogs_brief_and_links_read_their_routes():
    env = json.loads((await run("get_world_driver", {}))[0]["text"])
    assert [d["code"] for d in env["data"]["drivers"]] == ["crude-oil", "rupee"] and env["data"]["page"]["link"] == "/world/drivers"
    env = json.loads((await run("get_world_driver", {"code": "crude-oil"}))[0]["text"])
    assert env["data"]["reading"]["latest"] == 84.2 and env["data"]["page"]["link"] == "/world/drivers/crude-oil"
    assert (await run("get_world_driver", {"code": "Crude Oil!"}))[0]["error"]
    out, gw = await run("get_sector_heat", {"window": "7d"})
    assert gw.params == [("/api/world/sector-heat", {"window": "7d"})] and json.loads(out["text"])["data"]["page"]["link"] == "/world/sectors?window=7d"
    out, gw = await run("get_world_analogs", {"trigger": "brent_up_5pct_week", "horizon": 5, "event_kind": "usfda"})
    assert gw.params == [("/api/world/analogs", {"trigger": "brent_up_5pct_week", "horizon": 5}), ("/api/world/events", {"kind": "usfda"})]
    assert (await run("get_world_analogs", {"horizon": 3}))[0]["text"] == "Invalid arguments: horizon is 1, 5 or 20 sessions."
    assert (await run("get_world_analogs", {"trigger": "nifty_up"}))[0]["error"]
    out, gw = await run("get_world_brief", {"edition": "evening"})
    assert json.loads(out["text"])["data"]["lines"] == ["The Nifty 50 closed at 24,215."]
    for args, path, page in (({"kind": "stock", "id": "asianpaint"}, "/api/world/links/stock/ASIANPAINT", "/stocks/ASIANPAINT"),
                             ({"kind": "fund", "id": "119551"}, "/api/world/links/fund/119551", "/funds/119551"),
                             ({"kind": "etf", "id": "niftybees"}, "/api/world/links/etf/NIFTYBEES", "/etfs/NIFTYBEES"),
                             ({"kind": "sector", "id": "Paints"}, "/api/world/links/sector/paints", "/sectors/paints")):
        out, gw = await run("get_global_links", args)
        assert gw.paths == [path] and json.loads(out["text"])["data"]["page"]["link"] == page, args
    for bad in ({"kind": "fund", "id": "abc"}, {"kind": "stock", "id": "BAD SYMBOL"}, {"kind": "sector", "id": "../x"}, {"kind": "stock"}):
        assert (await run("get_global_links", bad))[0]["error"], bad


def test_every_desk_tool_links_its_desk_page_under_the_answer():
    calls = [("get_world_story", {"story_id": 501}), ("get_sector_heat", {}), ("get_global_links", {"kind": "stock", "id": "asianpaint"}),
             ("get_world_driver", {"code": "crude-oil"})]
    assert P.page_links(calls) == [{"to": "/world/story/501", "label": "Global Desk story"}, {"to": "/world/sectors", "label": "Sector heat from world events"},
                                   {"to": "/stocks/ASIANPAINT", "label": "Global links: ASIANPAINT"}, {"to": "/world/drivers/crude-oil", "label": "World driver"}]
    assert P.page_links([("get_world_brief", {}), ("get_world_analogs", {}), ("get_world_stories", {})]) == [
        {"to": "/world/brief", "label": "India pre-open brief"}, {"to": "/world/sectors?tab=analogs", "label": "Analogs and event studies"}, {"to": "/world", "label": "Global Desk"}]
    assert T.label("get_world_story", {"story_id": 501}) == "Reading the story and how it reaches India"


# ------------------------------------------------------------------------------------------------ the question set (no AI is called)
# (question, the page it is asked from, companies it names, the desk tools read before the model starts, a fact the answer must quote from them)
QUESTION_SET = [
    ("What are today's market-moving world stories?", None, [], [("get_world_stories", {"hours": 24})], "OPEC+ agrees deeper output cuts from January"),
    ("Show me today's global news about crude", None, [], [("get_world_stories", {"hours": 24, "driver": "crude-oil"})], "7 outlets · first reported 05:30 IST"),
    ("How does this story reach India?", "/world/story/501", [], [("get_world_story", {"story_id": 501})], "companies in Paints tend to pay more for raw materials"),
    ("Which sectors does this touch?", "/world/story/501", [], [("get_world_story", {"story_id": 501})], "Oil, Gas & Consumable Fuels"),
    ("What is the evidence behind this card?", "/world/story/501", [], [("get_world_story", {"story_id": 501})], "Rule 41: crude oil and Paints, input cost."),
    ("Who reported it first?", "/world/story/501", [], [("get_world_story", {"story_id": 501})], "Reuters"),
    ("What caveat does the realisation channel carry?", "/world/story/501", [], [("get_world_story", {"story_id": 501})], "Refiners' margins can move the other way."),
    ("How does this driver reach Indian companies?", "/world/drivers/crude-oil", [], [("get_world_driver", {"code": "crude-oil"})], "84.2"),
    ("What are the channel rules for this driver?", "/world/drivers/crude-oil", [], [("get_world_driver", {"code": "crude-oil"})], "Input cost"),
    ("Which sectors are touched by world events today?", "/world/sectors", [], [("get_sector_heat", {"window": "24h"})], "Consumer Durables"),
    ("Show the sector heat map for the last 7 days", None, [], [("get_sector_heat", {"window": "7d"})], "Exposure map, not a forecast"),
    ("What did sectors do in the past when Brent rose 5% in a week?", None, [], [("get_world_analogs", {"trigger": "brent_up_5pct_week"})], "-1.8"),
    ("What happened after past episodes when the rupee weakened?", None, [], [("get_world_analogs", {"trigger": "rupee_down_2pct_month"})], "Brent up 5% or more in a week"),
    ("Show the event study for US FDA warning letters", None, [], [("get_world_analogs", {"event_kind": "usfda"})], "-2.1"),
    ("What did similar events show for Paints, in the analog explorer?", "/world/sectors", [], [("get_world_analogs", {})], "2012-2026"),
    ("What does the pre-open brief say this morning?", None, [], [("get_world_brief", {})], "GIFT Nifty last traded at 24,310"),
    ("Give me the evening wrap", None, [], [("get_world_brief", {"edition": "evening"})], "The Nifty 50 closed at 24,215."),
    ("What is in this brief?", "/world/brief", [], [("get_world_brief", {})], "Brent settled at US$84.2 a barrel."),
    ("Which world drivers reach Asian Paints?", "/stocks/ASIANPAINT", ["ASIANPAINT"], [("get_global_links", {"kind": "stock", "id": "ASIANPAINT"})], "Linked through a channel rule"),
    ("How do global events affect this fund?", "/funds/119551", [], [("get_global_links", {"kind": "fund", "id": "119551"})], "A flexi cap fund"),
    ("Which world drivers reach this ETF?", "/etfs/NIFTYBEES", [], [("get_global_links", {"kind": "etf", "id": "NIFTYBEES"})], "Nippon India ETF Nifty 50 BeES"),
    ("Do world events reach the paints group?", "/sectors/paints", [], [("get_global_links", {"kind": "sector", "id": "paints"})], "Crude oil"),
    ("Which world news is linked to Reliance?", None, ["RELIANCE"], [("get_global_links", {"kind": "stock", "id": "RELIANCE"})], "Reliance Industries"),
    ("How does crude oil affect Indian sectors?", None, [], [("get_world_driver", {"code": "crude-oil"})], "The price of Brent crude, India's main import."),
    # not desk questions: nothing of the desk is read before the model (it may still call a desk tool itself)
    ("What is TCS's P/E ratio?", None, ["TCS"], [], None),
    ("What are the latest quarterly results?", "/world/story/501", [], [], None),
]


def test_the_question_set_has_more_than_twenty_questions_and_covers_every_tool():
    assert len(QUESTION_SET) >= 20
    assert {n for *_, reads, _ in QUESTION_SET for n, _ in reads} == set(W.NAMES)


@pytest.mark.parametrize("question,page,named,reads,fact", QUESTION_SET, ids=[q[0][:40] for q in QUESTION_SET])
async def test_the_question_set_reads_the_right_desk_tools_and_answers_grounded(question, page, named, reads, fact):
    assert W.preread(question, page, named) == reads
    if not reads:
        return
    gw = DeskGateway()
    got = [await T.run(gw, n, a) for n, a in reads]
    assert not any(g["error"] for g in got) and all(p.startswith("/api/world/") for p in gw.paths)   # only the desk's own routes: no web call
    text = " ".join(g["text"] for g in got)
    assert fact in text
    link, label = W.links(*reads[0])
    # the mocked model: it answers from what was read before it started (one turn, no tool call), quoting the fact and naming the desk page
    answer = f"From FinLit's Global Desk: {fact} (FinLit {label}, {link})."
    client = FakeClient([{"text": [answer]}])
    msgs = service.build_messages([], question, None, "gold", None, W.note(question, page))
    service.with_prefetches(msgs, [(n, a, g) for (n, a), g in zip(reads, got)])
    token = W.OPEN.set(True)
    try:
        res = await service.answer(client, "test-model", gw, msgs, _quiet, prefetched=reads)
    finally:
        W.OPEN.reset(token)
    assert [t["name"] for t in client.calls[0]["tools"]][-7:] == [t.name for t in W.TOOLS]         # the desk's tools were offered (last: no web search)
    assert any(isinstance(x["content"], str) and W.NOTE in x["content"] for x in client.calls[0]["messages"])   # and the desk's rules came with the question
    assert res["text"] == answer and W.used(res["tools"]) and W.check(res["text"]) == []            # passes the desk's wording check
    assert W.ungrounded(res["text"], [g["text"] for g in got]) == []                                  # every figure is one the desk gave
    assert {"to": link, "label": label} in P.page_links(res["calls"])                                # the answer links the desk page it read


async def _quiet(event, data):
    return None


@pytest.mark.parametrize("text", ["Investors should buy oil marketing companies now.", "Paints stocks will fall tomorrow on the oil spike.",
                                  "The most impacted sectors are Paints and Aviation.", "Nifty is set to open lower after the OPEC+ cut.",
                                  "Asian Paints is a top pick to accumulate.", "Winners and losers of the OPEC+ cut: OMCs gain.",
                                  "Answer (AI-assisted · Not reviewed): oil rose."])
def test_answers_that_advise_forecast_or_rank_are_withheld(text):
    assert W.check(text), text


def test_the_grounding_check_finds_a_made_up_figure():
    assert W.ungrounded("Brent rose 9.7% and GIFT Nifty was at 24,310 in 2026.", [json.dumps(BRIEF)]) == ["9.7"]


async def test_the_model_can_call_a_desk_tool_itself_while_the_desk_is_open():
    client = FakeClient([{"tools": [("get_world_story", {"story_id": 501})]}, {"text": ["It reaches India through input cost (FinLit Global Desk story, /world/story/501)."]}])
    token = W.OPEN.set(True)
    try:
        res = await service.answer(client, "test-model", DeskGateway(), service.build_messages([], "How does the OPEC+ story reach India?", None, "gold"), _quiet)
    finally:
        W.OPEN.reset(token)
    assert res["tools"] == ["get_world_story"] and "Paints" in client.calls[1]["messages"][-1]["content"][0]["content"]


# ------------------------------------------------------------------------------------------------ pre-answered story questions (D4: every plan)
def test_pre_answered_questions_come_from_the_story_and_its_card():
    out = Q.build(STORY, IMPACT)
    assert [x["id"] for x in out["questions"]] == ["reach", "sectors", "driver", "evidence", "who"]
    by = {x["id"]: x for x in out["questions"]}
    assert "Crude oil: Strong match, through Input cost, Realisation." in by["reach"]["a"] and "Exposure, not a forecast" in by["reach"]["a"]
    assert "companies in Paints tend to pay more for raw materials" in by["sectors"]["a"] and "not by any figure" in by["sectors"]["a"]
    assert by["evidence"]["label"] == "AI-assisted · not reviewed" and "Rule 41" in by["evidence"]["a"] and "Confidence: Medium." in by["evidence"]["a"]
    assert by["who"]["a"].startswith("7 outlets · first reported 05:30 IST.") and "Led by Reuters (Media report)." in by["who"]["a"]
    assert by["driver"]["cite"] == {"to": "/world/drivers/crude-oil", "label": "Open Crude oil in the driver library"}
    for x in out["questions"]:
        assert not WW.check(x["q"], "desk") and not WW.check(x["a"], "desk") and not WW.label_problems(x["a"]), x
        assert x["cite"]["to"].startswith("/world/")
    assert out["disclaimer"] == WW.DISCLAIMER and not WW.check(out["note"], "desk")


def test_a_line_that_would_advise_is_left_out_and_empty_cards_say_why():
    bad = json.loads(json.dumps(IMPACT))
    bad["drivers"][0]["channels"][0]["rules"][0]["line"] = "Investors should sell paint makers now."
    a = {x["id"]: x["a"] for x in Q.build(STORY, bad)["questions"]}["sectors"]
    assert "sell" not in a and "Oil, Gas & Consumable Fuels" in a
    pending = Q.build(STORY, {"state": "pending", "drivers": []})["questions"]
    assert pending[0]["id"] == "reach" and "has not matched this story" in pending[0]["a"] and [x["id"] for x in pending] == ["reach", "who"]
    none = Q.build(STORY2, {"state": "none", "drivers": [], "noLink": {"title": "No world driver in this story", "why": "It names no driver of the library."}})
    assert none["questions"][0]["a"] == "No world driver in this story\nIt names no driver of the library."
    assert [x["id"] for x in Q.build(STORY, None)["questions"]] == ["reach", "who"]


def test_every_string_of_the_ai_tools_passes_the_desk_checker():
    """ask/world.py is outside finlit/world/ (which test_world_wording walks); its strings are walked here with the same rule."""
    bad = [(line, s) for line, s, name in WS.py_strings(BACKEND / "finlit" / "ask" / "world.py") if WS.is_text(s) and (WW.check(s, "desk") or WW.label_problems(s))]
    assert bad == []
    names = {p.name for p in WS.frontend_files()}
    assert {"AskWorld.tsx", "worldAsk.ts"} <= names                  # the frontend's new strings are in the desk's walk


# ------------------------------------------------------------------------------------------------ the routes (Postgres, Redis, members)
RT = datetime(2035, 3, 10, 6, 0, tzinfo=timezone.utc)      # far from every other test's stories


async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


async def _drop_story(conn):
    """The story is removed again, so the jobs' tests that run after this file never meet it."""
    await conn.execute("UPDATE news_items SET story_id = NULL WHERE published_at BETWEEN '2035-03-01' AND '2035-03-31'")
    await conn.execute("DELETE FROM news_stories WHERE first_seen BETWEEN '2035-03-01' AND '2035-03-31'")
    await conn.execute("DELETE FROM news_items WHERE published_at BETWEEN '2035-03-01' AND '2035-03-31'")


async def _story(store):  # noqa: F811
    from finlit.world import channels as C, register, wire
    await register.sync(store.pool)
    await C.sync_seed(store.pool)
    async with store.pool.acquire() as conn:
        await _drop_story(conn)
        at = RT - timedelta(hours=2)
        url = "https://example.org/t649-opec"
        title = "OPEC+ agrees deeper output cuts from January"
        iid = await conn.fetchval(
            "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, tip_flag, "
            "outlet, country) VALUES ('et-markets', $1, $2, $2, $3, $4, $5, $5, 'en', 'media', false, 'The Economic Times', 'IN') RETURNING id",
            wire.digest(url), url, title, wire.simhash(title), at)
        sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item, outlets, status) "
                                  "VALUES ($1, $2, $2, $3, 1, 'open') RETURNING id", title, at, iid)
        await conn.execute("UPDATE news_items SET story_id = $1 WHERE id = $2", sid, iid)
    return sid


@pg
async def test_the_questions_route_is_open_like_the_story_and_counts_nothing(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store
    sid = await _story(store)
    monkeypatch.setattr(wapi, "clock", lambda: RT)
    m = await signed_in(app, "q649@example.com", plan="basic")
    try:
        await _desk(app, False)
        for c in (anon, m):
            r = await c.get(f"/api/world/stories/{sid}/questions")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        boss = await make_admin(app, "boss649@example.com")
        r = await boss.get(f"/api/world/stories/{sid}/questions")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
        await _desk(app, True)
        for c in (anon, m):                                   # every plan, visitors too
            r = await c.get(f"/api/world/stories/{sid}/questions")
            assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60", r.text
            body = r.json()
            assert body["storyId"] == sid and body["questions"][0]["id"] == "reach" and body["questions"][-1]["id"] == "who"
            assert "The Economic Times" in body["questions"][-1]["a"] and body["disclaimer"] == WW.DISCLAIMER
        assert (await anon.get("/api/world/stories/999999999/questions")).status_code == 404
        assert (await anon.get("/api/world/stories/0/questions")).status_code == 404
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT count(*) FROM ai_usage u JOIN users x ON x.id = u.user_id WHERE x.email = 'q649@example.com'") == 0
    finally:
        await _desk(app, False)
        async with store.pool.acquire() as conn:
            await _drop_story(conn)


@pg
async def test_mcp_lists_the_desk_tools_only_while_the_desk_is_open(app):  # noqa: F811
    from test_mcp import rpc
    from test_auth import new_client
    async with new_client(app) as c:
        try:
            await _desk(app, False)
            names = [t["name"] for t in (await c.post("/mcp", json=rpc("tools/list"))).json()["result"]["tools"]]
            assert len(names) == 21 and not set(names) & W.NAMES
            assert W.NAMES.isdisjoint((await c.get("/.well-known/mcp.json")).json()["toolNames"])
            r = (await c.post("/mcp", json=rpc("tools/call", {"name": "get_world_driver", "arguments": {}}))).json()["result"]
            assert r["isError"] is True and r["content"][0]["text"] == W.CLOSED
            await _desk(app, True)
            tools = (await c.post("/mcp", json=rpc("tools/list"))).json()["result"]["tools"]
            assert [t["name"] for t in tools][21:] == [t.name for t in W.TOOLS] and all(t["annotations"]["readOnlyHint"] for t in tools)
            assert (await c.get("/.well-known/mcp.json")).json()["tools"] == 28
            r = (await c.post("/mcp", json=rpc("tools/call", {"name": "get_world_driver", "arguments": {}}))).json()["result"]
            assert r["isError"] is False and r["structuredContent"]["data"]["page"]["link"] == "/world/drivers"
            r = (await c.post("/mcp", json=rpc("tools/call", {"name": "get_sector_heat", "arguments": {}}))).json()["result"]
            assert r["isError"] is True and "Gold" in r["content"][0]["text"]            # an anonymous visitor: the heat map's plan applies
            stats = await app.state.store.redis.hgetall(f"mcp:calls:{datetime.now(mcp_server.IST).date().isoformat()}")
            assert any((k.decode() if isinstance(k, bytes) else k).startswith("get_world_driver") for k in stats)
        finally:
            await _desk(app, False)


@pg
async def test_a_written_answer_that_read_the_desk_is_labelled_counted_and_checked(app, monkeypatch):  # noqa: F811
    from test_ask_engine import fresh_switch
    await fresh_switch(app)
    seen = []

    async def fake_story(gw, a):
        seen.append(a)
        return await W.get_world_story(DeskGateway(), a)
    monkeypatch.setattr(W.BY_NAME["get_world_story"], "handler", fake_story)
    m = await signed_in(app, "w649@example.com", plan="gold")
    try:
        # closed: the desk's tools are not offered and nothing of the desk is read
        await _desk(app, False)
        client = FakeClient([{"text": ["The desk is not open yet."]}])
        enable(app, client)
        r, ev = await ask(m, "How does this story reach India?", page="/world/story/501")
        assert r.status_code == 200 and not W.NAMES & {t["name"] for t in client.calls[0]["tools"]} and seen == []
        assert "label" not in ev[-1][1] and ev[0][1]["used"] == 1
        # open: the story is read first, the answer is labelled and links the story page; the question is the month's second
        await _desk(app, True)
        client = FakeClient([{"text": ["It reaches India through input cost: companies in Paints tend to pay more for raw materials (FinLit Global Desk story)."]}])
        enable(app, client)
        r, ev = await ask(m, "Which sectors does this story reach?", page="/world/story/501")
        assert r.status_code == 200 and seen == [{"story_id": 501}]
        assert [t["name"] for t in client.calls[0]["tools"]][-7:] == [t.name for t in W.TOOLS]         # WRITER PR 2: last, no web search
        done = ev[-1]
        assert done[0] == "done" and done[1]["label"] == "AI-assisted · not reviewed" and {"to": "/world/story/501", "label": "Global Desk story"} in done[1]["pages"]
        assert ev[0][1]["used"] == 2
        # the same question again is replayed with its label, and not counted
        r, ev = await ask(m, "Which sectors does this story reach?", page="/world/story/501")
        assert ev[0][1]["cached"] is True and ev[-1][1]["label"] == "AI-assisted · not reviewed" and ev[0][1]["used"] == 2
        # an answer that ranks sectors fails the desk's check: withheld, no label
        client = FakeClient([{"text": ["The most impacted sectors are Paints and Aviation; the winners are upstream producers."]}])
        enable(app, client)
        r, ev = await ask(m, "Who gains most from this story?", page="/world/story/501")
        assert ("replace", {"text": W.WITHHELD}) in ev and ev[-1][0] == "done" and "label" not in ev[-1][1]
    finally:
        await _desk(app, False)
