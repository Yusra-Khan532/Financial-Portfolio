"""Task #349 PR 5: Sector Pulse and Sector Rotation tools for FinLit AI (finlit/ask/sectors.py; docs/ASK-AI.md "Sector Pulse and Sector Rotation").

No database and no model here: the routes answer with copies of the live site's own answers (tests/fixtures/ask_sectors, saved 23 Nov 2026 from
https://finlitventures.com as a visitor, so the Basic view: states and breadth open, the ranked stocks and leader flags locked to Silver) through a
fake gateway. What must hold: each tool reads the page's own route with `show`, as the member (the plan is the route's business; a lock is said);
the board, one group by a loose name, several matches never guessed; rotation boxes, ranks and "what happened next" from /api/rotation's
`what_next`; the Sectors view not loaded falls back to Industries and says so; sector questions are routed to these tools first; the tool list is
one fixed list for every kind of question (its new hash is recorded below, on purpose)."""

import hashlib
import re
import json
from pathlib import Path
from typing import Any, Dict

import pytest

from finlit.ask import memory, pages as P, routing as R, sectors as S, service, tools as T
from finlit.mcp.gateway import ToolError

FIX = Path(__file__).parent / "fixtures" / "ask_sectors"
load = lambda n: json.loads((FIX / n).read_text(encoding="utf-8"))   # noqa: E731


class Gw:
    def __init__(self, answers: Dict[str, Any]):
        self.answers, self.calls = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.calls.append((path, dict(params or {})))
        a = self.answers.get((path, (params or {}).get("show"))) or self.answers.get(path)
        if isinstance(a, Exception):
            raise a
        if a is None:
            raise ToolError(f"{subject} was not found in FinLit's data.")
        return a


def live() -> Gw:
    return Gw({("/api/sectors", "industries"): load("pulse_industries.json"), ("/api/sectors", "sectors"): load("pulse_sectors.json"),
               "/api/sectors/banks": load("pulse_banks.json"), "/api/sectors/pharmaceuticals-biotechnology": load("pulse_pharma.json"),
               ("/api/rotation", "industries"): load("rotation_industries.json"), ("/api/rotation", "sectors"): load("rotation_sectors.json"),
               "/api/rotation/banks": load("rotation_banks.json")})


async def run(gw, name, args):
    r = await T.run(gw, name, args)
    assert not r["error"], r["text"]
    assert len(r["text"].encode()) <= T.RESULT_CAP + 2000
    return json.loads(r["text"])


# ------------------------------------------------------------------------------------------------------------------ 1. Sector Pulse

async def test_the_board_gives_every_groups_state_and_breadth_with_the_date():
    gw = live()
    out = await run(gw, "get_sector_pulse", {"show": "industries"})
    d = out["data"]
    assert gw.calls == [("/api/sectors", {"show": "industries"})]
    assert d["date"] == "20 Nov 2026" and d["market"] == "The Nifty 50 is 7.3% above its long-term trend." and d["counts"]["Washout"] == 18
    assert len(d["groups"]) == 38 and out["truncated"] is False
    banks = next(g for g in d["groups"] if g["slug"] == "banks")
    assert banks == {"name": "Banks", "slug": "banks", "state": "Confirmed", "aboveShort/Near/MediumTrend": "81/92/86", "vs52wHighPct": 0.0, "stocks": 36,
                     "lastThrust": "C 10 Jul 2026", "box": "Ahead and gaining"}
    assert d["stateMeanings"]["Confirmed"] == "Most stocks trending up together"
    assert "Services" in d["tooFewStocksForAReading"] and "Sector Pulse" in out["source"]
    assert any("leader flags is part of every paid plan" in n for n in out["notes"])          # the Basic view's lock, said
    sectors = (await run(live(), "get_sector_pulse", {}))["data"]                             # the default view: NSE's sectors
    assert sectors["show"] == "sectors" and {g["name"] for g in sectors["groups"]} >= {"Construction", "Information Technology"}
    assert next(g for g in sectors["groups"] if g["name"] == "Information Technology")["industries"] == ["IT - Hardware", "IT - Services", "IT - Software"]


@pytest.mark.parametrize("asked,slug", [("pharma", "pharmaceuticals-biotechnology"), ("banking", "banks"), ("Banks", "banks"), ("banks", "banks")])
async def test_one_group_by_a_loose_name(asked, slug):
    gw = live()
    d = (await run(gw, "get_sector_pulse", {"show": "industries", "slug": asked}))["data"]
    assert gw.calls[-1] == (f"/api/sectors/{slug}", {"show": "industries"})
    g = d["group"]
    assert g["slug"] == slug and g["state"] and g["date"] == "20 Nov 2026" and g["summary"]
    if slug == "banks":
        assert g["state"] == "Confirmed" and g["since"] == "11 Nov 2026" and g["breadth"] == {"shortTerm": 80.6, "nearTerm": 91.7, "mediumTerm": 86.1}
        assert g["lastThrust"] == "C on 10 Jul 2026 (92 sessions ago)" and "stocks" not in d                    # Basic: the table is Silver


async def test_several_matches_are_listed_never_guessed_and_the_sectors_view_finds_an_industry_inside():
    d = (await run(live(), "get_sector_pulse", {"show": "industries", "slug": "IT"}))["data"]
    assert d["found"] is False and {m["slug"] for m in d["matches"]} == {"it-software", "it-services"}
    d = (await run(live(), "get_sector_pulse", {"show": "industries", "slug": "auto"}))["data"]
    assert {m["name"] for m in d["matches"]} == {"Auto Components", "Automobiles"}
    hit, _ = S.pick_group(load("pulse_sectors.json")["rows"], "cement")
    assert hit["name"] == "Construction Materials"                                           # by the industry inside the sector
    assert S.pick_group(load("pulse_industries.json")["rows"], "zzz") == (None, [])


async def test_silver_sees_the_ranked_stocks_strongest_first():
    page = load("pulse_banks.json")
    page = {**page, "stocks": [{"symbol": f"B{i}", "name": f"Bank {i}", "rank_6m": 20 - i, "return_6m_pct": float(i), "peer_label": "Leader", "close": 1.0}
                               for i in range(20)], "locked": {}}
    gw = Gw({**live().answers, "/api/sectors/banks": page})
    d = (await run(gw, "get_sector_pulse", {"show": "industries", "slug": "banks"}))["data"]
    assert len(d["stocks"]) == S.STOCKS and d["stocks"][0] == {"symbol": "B19", "name": "Bank 19", "return_6m_pct": 19.0, "rank_6m": 1, "peer_label": "Leader"}


async def test_the_sectors_view_not_loaded_falls_back_to_industries_and_says_so():
    gw = live()
    gw.answers[("/api/sectors", "sectors")] = ToolError("The Sectors view is not loaded yet.")
    out = await run(gw, "get_sector_pulse", {"show": "sectors"})
    assert out["data"]["show"] == "industries" and any("Sectors view could not be read" in n for n in out["notes"])


async def test_washout_is_said_consistently_and_no_day_count_reaches_the_model():
    """Task #349 fix I: "Financial Services: Washout" beside "56.2% of its stocks above their 50-day average" read as a contradiction, and printed
    a scoring rule. A Washout group (live fixture: Cement, 68 of every 100 above the medium-term trend) is said in one consistent sentence, and
    no "N-day average" is in any Sector Pulse result the model reads."""
    board = load("pulse_industries.json")
    wash = next(r for r in board["rows"] if r.get("state_code") == "washout" and r["slug"] == "cement-cement-products")
    page = {**load("pulse_banks.json"), "name": wash["name"], "slug": wash["slug"], "state": "Washout", "state_code": "washout", "breadth": wash["breadth"],
            "summary": "Cement & Cement Products stocks have been sold broadly: 68% of them are above their 50-day average today, and no broad rebound has followed yet."}
    gw = Gw({**live().answers, f"/api/sectors/{wash['slug']}": page})
    out = await run(gw, "get_sector_pulse", {"show": "industries", "slug": "cement"})
    g = out["data"]["group"]
    assert g["summary"] == ("Cement & Cement Products was sold broadly in recent weeks (Washout), and no broad rebound has followed yet. "
                            "Today 68 of every 100 of its stocks are above their medium-term trend.")
    assert S.PLAIN_NOTE in out["notes"] and "never as a contradiction" in S.PLAIN_NOTE
    for args in ({"show": "industries"}, {"show": "sectors"}, {"show": "industries", "slug": "banks"}, {"show": "industries", "slug": "cement"}):
        r = await T.run(gw, "get_sector_pulse", args)
        body = json.loads(r["text"])
        assert not re.search(r"\b\d+-day average", json.dumps(body["data"])), args
    assert S.plain("above their 9, 20 and 50-day averages; the 200-day average") == "above their short, near and medium-term trends; the long-term trend"


async def test_a_route_that_refuses_is_said_in_plain_words():
    gw = Gw({"/api/sectors": ToolError("Sector data is not loaded yet: the nightly run has not finished.")})
    r = await T.run(gw, "get_sector_pulse", {"show": "industries"})
    assert r["error"] and "not loaded yet" in r["text"]


# ------------------------------------------------------------------------------------------------------------------ 2. Sector Rotation

async def test_rotation_gives_box_rank_and_what_happened_next():
    gw = live()
    out = await run(gw, "get_sector_rotation", {"show": "industries"})
    d = out["data"]
    assert gw.calls == [("/api/rotation", {"show": "industries"})] and d["date"] == "20 Nov 2026" and d["weekClosed"] is True
    assert len(d["groups"]) == 38 and out["truncated"] is False                                # every group fits one result
    banks = next(g for g in d["groups"] if g["slug"] == "banks")
    assert banks == {"name": "Banks", "slug": "banks", "box": "Ahead and gaining", "weeksInBox": 2, "rank": "1 of 37", "rankChange1w": 2,
                     "rankChange4w": 10, "vsAverage6mPts": 12.6, "vsAverage1mPts": 6.6, "breadth": "Broad"}
    wn = d["whatHappenedNext"]
    assert wn["from"] == "29 May 2026" and wn["to"] == "20 Nov 2026" and "what did happen, not what will" in wn["caption"]
    ag = next(b for b in wn["boxes"] if b["box"] == "Ahead and gaining")
    assert ag["timesEntered"] == 36 and ag["typicalWeeks"] == 5 and ag["wentNext"][0] == {"box": "Ahead but slowing", "times": 17}
    assert d["movedThisWeek"][0] == {"name": "Petroleum Products", "from": "Ahead and gaining", "to": "Ahead but slowing"}
    assert any("never what will" in n for n in out["notes"])


async def test_one_groups_rotation_with_what_happened_next_after_its_box():
    gw = live()
    out = await run(gw, "get_sector_rotation", {"show": "industries", "slug": "banking"})
    assert gw.calls == [("/api/rotation", {"show": "industries"}), ("/api/rotation/banks", {"show": "industries"})]
    r = out["data"]["rotation"]
    assert r["box"] == "Ahead and gaining" and r["since"] == "13 Nov 2026" and r["rank"] == "1 of 37" and r["previousBox"] == "Behind but gaining"
    assert r["lastWeeks"][-1] == {"date": "20 Nov 2026", "box": "Ahead and gaining"} and r["asOf"] == "20 Nov 2026"
    nx = out["data"]["whatHappenedNextAfterThisBox"]
    assert [b["box"] for b in nx["boxes"]] == ["Ahead and gaining"] and nx["boxes"][0]["staysEnded"] == 27
    # the box is kept with the answer's figures, so "since you last asked" can say when it changes (task #349 PR 3)
    figs = memory.extract_figures([("get_sector_rotation", {"slug": "banking"}, json.dumps(out))])
    assert figs["sector"] == {"box": "Ahead and gaining", "name": "Banks", "asOf": "20 Nov 2026"}


async def test_rotation_in_the_sectors_view():
    d = (await run(live(), "get_sector_rotation", {}))["data"]
    assert d["show"] == "sectors" and len(d["groups"]) == 19 and d["whatHappenedNext"]["boxes"]


# ------------------------------------------------------------------------------------------------------------------ 3. routing, links, the tool list

@pytest.mark.parametrize("q", ["which sectors are strong right now", "sector rotation kya hai", "banking sector breadth", "which industries are lagging"])
def test_sector_questions_go_to_the_sector_tools_first(q):
    kinds = R.classify(q)
    assert kinds == ["sectors"]
    assert "sectors and industries: FinLit first (get_sector_pulse, get_sector_rotation, get_sector_history)" in R.note(kinds)   # #562: and their history


def test_a_named_sector_also_reads_the_sector_pages_first():
    assert R.classify("pharma sector outlook") == ["sector:pharma"]
    assert "pharma and healthcare: FinLit first (get_sector_pulse, get_sector_rotation, get_sector_history, get_finance_framework)" in R.note(["sector:pharma"])
    assert R.classify("how is TCS doing") == [] and "sectors" not in R.classify("what is the repo rate")


def test_the_answer_links_the_sector_pages():
    assert P.page_links([("get_sector_pulse", {"slug": "pharma"}), ("get_sector_rotation", {"show": "industries"})]) == \
        [{"to": "/sectors?show=sectors", "label": "Sector Pulse"}, {"to": "/sectors/rotation?show=industries", "label": "Sector Rotation"}]
    assert T.label("get_sector_pulse", {}) == "Reading Sector Pulse" and T.label("get_sector_rotation", {}) == "Reading Sector Rotation"


# Task #349 PR 5: adding the two tools changed the tool list once (deliberately). Task #410 changed it once more (the sector tool says "on the paid plans",
# not "on Silver"). Bulk & Block Deals (27 Nov 2026) added get_bulk_block_deals. Task #495 follow-up (4 Dec 2026): the Discover tool's themes are the 35
# of the Extended directory (a company can be placed in any of them). This is its hash now; it must be the same for every question.
TOOLS_SHA256 = "ec485dd12c7d944a8e16db74fdbe1617127fc144c4ff0a7b33eaf1f2046456e6"   # 26 Dec 2026: the Prism tool says "safety index" for the fourth part and names Prism Fundamental (checked: only that one description differs); was 07f1abed…, from task #882 (23 Dec 2026, merged over main): get_earnings_calls after get_official_monthly_data, before screen_shareholding (a company's earnings calls, their filings and the stored call summary; plan A8; checked: the list without it hashes to 81f4d59e…, main's); was 81f4d59e…, from task #884 (23 Dec 2026, merged over main): get_trade_policy after get_my_exposure, before get_government_schemes (DGFT's trade-policy notices; checked: the list without it hashes to 03a15666…, main's); was 03a15666…, from task #842 (21 Dec 2026): get_insider_trades and get_official_monthly_data, after get_unlisted_company (checked: the list without them hashes to ea73729c…); was ea73729c…, from task #806 (21 Dec 2026): get_unlisted_company after search_company_filings (unlisted companies and their reported figures; checked: the list without it hashes to 2f30f9ca…); was 2f30f9ca…, from task #867 point 7 (21 Dec 2026): get_my_past_chats after get_my_watchlists (the member's own Chat History search); was f8fa737a…, from task #883 (21 Dec 2026): get_company_brief after get_company_section (the published brief, each line with its sources), and get_company_section loses its company_brief entry; was 269cc4ef…, from task #839 (D3, 20 Dec 2026): the company report's sections add "promises" (what management said in its calls beside what the company reported next); was 70c1ea27…, from task #867 (20 Dec 2026): the web search never reads a competitor's site (blocked_domains); was 917c3ce4…, from task #825 (plan A6, 18 Dec 2026): get_government_schemes before the risk tools (central schemes from official PIB releases); was ccfe4d8e…, from task #769 (18 Dec 2026): get_my_exposure after get_my_watchlists (the member's holdings joined with results, disclosed exposures and filings); was 8cfef38f…, from task #760 (18 Dec 2026): read_finlit_page says the Learn docs answer a query with their parts too (each sub-heading, company profile or question), across every doc when no id is given; was 2c026078…, from the owner (15 Dec 2026): forecasting is Platinum, so the forecast tool says "(Platinum)", not "(Gold)"; was cab9e517…, from task #719: search_stocks, get_financials, get_fund_details and get_bulk_block_deals say what they return, with no instruction to the model and no other tool named (get_financials names the quarterly revenue and net profit); was 81fd2d3a…, from task #621 part D: read_finlit_page names Seasonality and cycles (/markets/seasonality); was 500c373b…, from task #640: read_finlit_page names FinLit Learn docs (/learn), on top of main (ef9b03e0…); before that, task #647: read_finlit_page names Global links on the company, sector, fund and ETF pages, on top of task #646 (eecb5698…: read_finlit_page says the Global Desk lists only market-moving world news, each story with the Indian sectors and listed shares it reaches) and task #642 (f351cecb…: read_finlit_page names Sector heat from world events (the heat map and the analog explorer), on top of task #641 (ecdac202…: the India pre-open brief) and task #637 (61137500…: the Global Desk methodology); was 8c53e25e… (task #588: read_finlit_page names the World markets screen); before that 6b359256… (task #591: read_finlit_page names the Global Desk, its feed and one story); before that 8871e2d6…; before that: task #618: search_documents narrows first (company, kind, period; a period field); was 0c908995…; before that: task #615: search_documents before the filing history; was a3c577aa…; before that: task #614: read_finlit_page (every other FinLit page) before the web; was c88dc17a… (task #562: get_sector_history (Sector Pulse history and NSDL FPI flows by sector), after the sector tools, on top of task #564 (PR #1297); was 4d2d97ee… (task #564, PR #1297: NSDL figures by trade date), ad464402… (task #563), 98812dfb… (task #561), d44de85b… (task #560), 68457827… (task #564), 8c90f4d2… (task #537), ed9b392f…


def test_the_tool_list_is_one_fixed_list_with_the_sector_tools():
    d = T.definitions()
    names = [x["name"] for x in d]
    assert names.index("get_sector_pulse") == names.index("screen_by_finlit_score") + 1 and names[names.index("get_sector_pulse") + 1] == "get_sector_rotation"
    assert names[-1] == "web_search" and len(names) == len(set(names))
    assert hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode()).hexdigest() == TOOLS_SHA256
    assert "Sector" not in service.SYSTEM.split("FinLit's pages")[1].split("Answer every question")[0]   # the system prompt is unchanged
    assert hashlib.sha256(service.SYSTEM.encode()).hexdigest() == SYSTEM_SHA256


SYSTEM_SHA256 = "0ee2e524ff4a8ed8066452ec802964c334f15bc3a6d7f5f8c7c10485cb77d2ad"   # 2 Jan 2027: both changes below, together (task #961 and task #660). task #961, fix 2 (1 Jan 2027): a figure is never called "not printed" or "not disclosed"; the one sentence is "I could not find this in the documents I read."; the other side: 26 Dec 2026: the FinLit Prism line says what Prism Fundamental and the Safety index are, and that the list of measures is not published (checked: only that line differs); was 48a57b6d…, from W2 merged into W1b (24 Dec 2026): both changes below, together. W1b side: WRITER W1b (24 Dec 2026): account data stays home: the member's own lists, alerts and past chats are never read by the writer (FinLit answers them on its own server), in place of the get_my_* lines; was dcabfcc4…, from task #867 point 6 (21 Dec 2026): one date per event, from its official statement; was 24850f61…, from task #867 point 5 (21 Dec 2026): every profit, EPS and P/E figure names its basis, both given when both are filed; was 68ef2ba8…, from task #867 point 7 (21 Dec 2026): the member's own past questions: get_my_past_chats, never "cannot search past chats"; was 57ba9269…, from task #867 (20 Dec 2026): never use or cite a competitor's site or answer; was cfc025b0…, from service.SYSTEM since task #628 (10 Dec 2026): bold only the headline figure and labels, one Sources line, no "supplied excerpts"; was 5be3b1bc…; before that: since task #615 (7 Dec 2026): search_documents first for anything a filing says; was 88f52c7c…; before that: service.SYSTEM since task #614 (7 Dec 2026): read_finlit_page reads any FinLit page; was 4e7dd9b4… (task #613: answering levels, no 200-word cap), 43649169… (task #601: every comparison in one table), 43cd9cb0… (task #574: formulas in plain text, never LaTeX), 1fe5de83… (task #560: search_company_filings for several quarters), 8ec11ad9… (task #564: flow totals are quoted with their source, never summed from days), ac2926c2… (task #559: before "not disclosed", read the three documents), 4d25a8f2… (task #557), a4fbe273… (task #538) || W2 side: W2 after B7's review (24 Dec 2026): the closing parts take at most two points for What it means and What to watch, three for Context (as answershape.MOST), and habit 10 writes no next-question line (the panel offers the next questions; parse() would file it as a What-to-watch point); was a998319f…, from W2 (25 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md S3/S4): the ten habits of a FinLit answer, the closing parts (What it means, Context, What to watch, "To go deeper:"), question-shaped headings, the member's script, the depth in words; was dcabfcc4…, from task #867 point 6 (21 Dec 2026): one date per event, from its official statement; was 24850f61…, from task #867 point 5 (21 Dec 2026): every profit, EPS and P/E figure names its basis, both given when both are filed; was 68ef2ba8…, from task #867 point 7 (21 Dec 2026): the member's own past questions: get_my_past_chats, never "cannot search past chats"; was 57ba9269…, from task #867 (20 Dec 2026): never use or cite a competitor's site or answer; was cfc025b0…, from service.SYSTEM since task #628 (10 Dec 2026): bold only the headline figure and labels, one Sources line, no "supplied excerpts"; was 5be3b1bc…; before that: since task #615 (7 Dec 2026): search_documents first for anything a filing says; was 88f52c7c…; before that: service.SYSTEM since task #614 (7 Dec 2026): read_finlit_page reads any FinLit page; was 4e7dd9b4… (task #613: answering levels, no 200-word cap), 43649169… (task #601: every comparison in one table), 43cd9cb0… (task #574: formulas in plain text, never LaTeX), 1fe5de83… (task #560: search_company_filings for several quarters), 8ec11ad9… (task #564: flow totals are quoted with their source, never summed from days), ac2926c2… (task #559: before "not disclosed", read the three documents), 4d25a8f2… (task #557), a4fbe273… (task #538)
