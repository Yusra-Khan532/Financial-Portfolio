"""Task #614: FinLit AI reads every FinLit page (ask/site_pages.py; the owner, 7 Dec 2026: "our finlit AI not covering lot of pages on our website
also as i tested now it didn't even read result page ... please solve these kind of issues on very high level").

What must hold:
- Coverage, for good: every page of the website (frontend App.tsx) is read by FinLit AI (a registry page or another tool) or listed in NOT_READ with
  the reason; every route a registry page reads is a real API route.
- read_finlit_page reads a page as the member (through the gateway, so the plan decides), with its link; a read that needs a symbol or an id is
  left out without it and said; a refusal (a plan lock) is passed on, never hidden; big answers are made small.
- The page the member asked from: resolved from its address, named in the note, and read first when the question is about it.
- The pages a question points to (results, IPO, concalls, deals, commodities ...) are named in the note.
- The answer's "Read on FinLit" links include every page read."""

import re
from pathlib import Path

import pytest

from finlit.ask import api as ask_api, pages as P, site_pages as SP, tools as T
from finlit.mcp.gateway import ToolError
from test_ask import FakeClient, FakeGateway, ask, enable
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------------------------------------------------------ coverage, for good

def _site_routes():
    app_tsx = (ROOT / "frontend" / "src" / "App.tsx").read_text()
    return sorted({m.group(1) for m in re.finditer(r'<Route path="([^"]+)" element=\{<(?!Navigate)', app_tsx)} - {"*", "baskets", "score-screener", "screener/advanced",
                                                                                                                 "premium/fundamentals", "premium/options", "graphs/advanced",
                                                                                                                 "commodities", "pricing", "sector-rotation"})


def _covered_paths():
    out = set()
    for page in SP.PAGES:
        for rx in page.paths:
            out.add(rx)
    return out


def _route_is_read(route: str) -> bool:
    path = "/" + re.sub(r":(\w+)", lambda m: {"symbol": "RELIANCE", "id": "123", "slug": "banks", "key": "ashish-kacholia", "code": "gold",
                                                "letter": "a", "doc": "terms", "section": "x", "tab": "plan"}.get(m.group(1), "x"), route).replace("/*", "/x")
    if SP.page_for_path(path):
        return True
    return any(route in names.split("|") for names in SP.NOT_READ)


def test_every_page_of_the_website_is_read_by_finlit_ai_or_listed_with_its_reason():
    routes = _site_routes()
    assert len(routes) > 80
    missing = [r for r in routes if not _route_is_read(r)]
    assert missing == [], f"pages FinLit AI cannot read and NOT_READ does not explain: {missing}"


def _api_routes():
    out = set()
    for f in (ROOT / "backend" / "finlit").rglob("*.py"):
        s = f.read_text()
        prefixes = dict(re.findall(r'(\w+)\s*=\s*APIRouter\(\s*prefix\s*=\s*"([^"]*)"', s))
        for obj, path in re.findall(r'@(\w+)\.get\(\s*"([^"]*)"', s):
            out.add(re.sub(r"\{[^}]+\}", "{}", prefixes.get(obj, "") + path))
    return out


def test_every_route_a_page_reads_is_a_real_api_route():
    api = _api_routes()
    for page in SP.PAGES:
        for r in page.reads:
            assert re.sub(r"\{[^}]+\}", "{}", r.route) in api, (page.key, r.route)


def test_the_registry_is_well_formed():
    keys = [p.key for p in SP.PAGES]
    assert len(keys) == len(set(keys)) and len(keys) >= 30
    for p in SP.PAGES:
        assert p.title and p.shows and p.reads and p.link.startswith("/"), p.key
        if any(r.needs == "id" for r in p.reads):
            assert p.id_is or "{id}" in p.link, p.key
        if p.cues:
            re.compile(p.cues)
        assert not re.search(r"\b(buy|sell|recommend\w*|target price|you should)\b", p.shows, re.I), p.key


def test_the_tool_is_in_the_one_fixed_list_and_names_every_page():
    d = next(x for x in T.definitions() if x["name"] == "read_finlit_page")
    for p in SP.PAGES:
        assert f"- {p.key}: " in d["description"]
    assert d["input_schema"]["properties"]["page"]["enum"] == [p.key for p in SP.PAGES] and d["input_schema"]["required"] == ["page"]
    assert [x["name"] for x in T.definitions()] == [x["name"] for x in T.definitions()]      # the same list every time (the cached prefix)


# ------------------------------------------------------------------------------------------------------------------ the reader

class Gw:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.calls.append((path, params))
        a = self.answers.get(path)
        if isinstance(a, Exception):
            raise a
        if a is None:
            raise ToolError(f"{subject} has nothing here.")
        return a


async def test_the_results_page_is_read_as_the_member_with_its_calendar_declared_results_and_link():
    gw = Gw({"/api/results/calendar": {"days": [{"date": "2026-12-08", "companies": [{"symbol": "TCS"}]}]},
             "/api/results/quarter": {"rows": [{"symbol": "INFY", "verdict": "Strong"}] * 60, "total": 60},
             "/api/results/status": {"newest": "2026-12-07"}})
    out = await SP.read_finlit_page(gw, {"page": "results"})
    paths = [c[0] for c in gw.calls]
    assert paths == ["/api/results/calendar", "/api/results/quarter", "/api/results/status"]
    cal = dict(gw.calls)["/api/results/calendar"]
    assert set(cal) == {"from", "to"} and cal["from"] < cal["to"]                       # no empty symbols= sent
    rows = out.data["reads"]["/api/results/quarter"]["rows"]
    assert len(rows) == 41 and rows[-1]["more"] == 20                                      # 40 kept, the rest counted
    assert out.data["link"] == "/results" and "finlitventures.com/results" in out.source


async def test_a_read_that_needs_a_symbol_or_an_id_is_left_out_and_said():
    gw = Gw({"/api/mf/hot": {"rows": [1, 2]}})
    out = await SP.read_finlit_page(gw, {"page": "funds"})
    assert [c[0] for c in gw.calls] == ["/api/mf/hot", "/api/mf/search"] and any("needs id" in n for n in out.notes) and out.data["link"] == "/funds"
    gw2 = Gw({"/api/mf/hot": {}, "/api/mf/search": [], "/api/mf/119551": {"name": "x"}, "/api/mf/119551/facts": {}, "/api/mf/119551/score": {}, "/api/mf/119551/portfolio": {},
              "/api/mf/119551/aum-watch": {}})
    out2 = await SP.read_finlit_page(gw2, {"page": "funds", "id": "119551"})
    assert "/api/mf/119551" in out2.data["reads"] and out2.data["link"] == "/funds/119551"


async def test_a_plan_lock_is_passed_on_never_hidden():
    gw = Gw({"/api/mf/scores/categories": {"rows": []}, "/api/mf/score-screener": ToolError("The Fund Score Screener is part of the Gold plan.")})
    out = await SP.read_finlit_page(gw, {"page": "fund_scores"})
    assert out.data["reads"]["/api/mf/score-screener"] == {"error": "The Fund Score Screener is part of the Gold plan."}


async def test_through_the_tool_runner_with_a_label():
    out = await T.run(FakeGateway({"/api/concalls": {"calls": [{"symbol": "TCS"}]}}), "read_finlit_page", {"page": "concalls", "query": "TCS"})
    assert not out["error"] and "Concall monitor" in out["text"]
    assert T.label("read_finlit_page", {"page": "concalls"}) == "Reading FinLit's Concall monitor page"
    bad = await T.run(FakeGateway({}), "read_finlit_page", {"page": "nonsense"})
    assert bad["error"]


def test_big_answers_are_made_small():
    x = SP.compact({"rows": list(range(100)), "svg": "<svg/>", "text": "a" * 2000, "empty": [], "n": None, "deep": {"a": {"b": {"c": {"d": {"e": {"f": {"g": 1}}}}}}}})
    assert len(x["rows"]) == 26 and x["rows"][-1]["more"] == 75 and "svg" not in x and "empty" not in x and "n" not in x
    assert x["text"].endswith("…") and len(x["text"]) <= 601


# ------------------------------------------------------------------------------------------------------------------ the page the member is on

@pytest.mark.parametrize("path,key,args", [
    ("/results", "results", {}), ("/results/quarter", "results_quarter", {}), ("/ipo/412", "ipo", {"id": "412"}), ("/funds/119551", "funds", {"id": "119551"}),
    ("/sectors/banks", "sector", {"id": "banks"}), ("/etfs/niftybees", "etfs", {"symbol": "NIFTYBEES"}), ("/concalls", "concalls", {}),
    ("/research/stress-lab/tcs", "stress_lab", {"symbol": "TCS"}), ("/stocks/M&M", "company_brief", {"symbol": "M&M"}),
])
def test_the_page_is_found_from_its_address(path, key, args):
    page, got = SP.page_for_path(path)
    assert page.key == key and got == args


def test_an_unknown_address_is_no_page():
    assert SP.page_for_path("/login") is None and SP.page_for_path(None) is None and SP.page_for_path("/sectors/rotation") is None


def test_the_note_names_the_page_and_reads_it_first_when_the_question_is_about_it():
    note, first = SP.page_note("/results", "which of these results were strong?")
    assert "Results calendar page (/results)" in note and 'read_finlit_page(page="results")' in note and first == ("results", {})
    note2, first2 = SP.page_note("/results", "What is TCS's ROE over five years and how has its margin moved?")
    assert first2 is None and "Results calendar" in note2                                  # named, not read first, for an unrelated question
    note3, first3 = SP.page_note("/ipo/412", "is this IPO subscribed?")
    assert first3 == ("ipo", {"id": "412"}) and 'id="412"' in note3


@pytest.mark.parametrize("q,key", [
    ("Which companies declare results this week?", "results"), ("Show me the latest quarterly results with a strong verdict", "results_quarter"),
    ("What is the GMP of the upcoming IPO?", "ipo"), ("Any bulk deals in Reliance?", "deals"), ("What did management say on the concall?", "concalls"),
    ("gold price today", "commodities"), ("FII selling this month", "fii_dii"), ("Is the Nifty expensive on P/E?", "indices"),
    ("Where is SIP money going?", "sip_pulse"), ("stress test Tata Motors", "stress_lab"),
])
def test_a_question_points_to_its_pages(q, key):
    assert key in [p.key for p in SP.pages_for(q)]


def test_the_answer_links_to_every_page_read():
    links = P.page_links([("read_finlit_page", {"page": "results"}), ("read_finlit_page", {"page": "ipo", "id": "412"}),
                          ("read_finlit_page", {"page": "etfs", "symbol": "niftybees"})])
    assert links == [{"to": "/results", "label": "Results calendar"}, {"to": "/ipo/412", "label": "IPOs"}, {"to": "/etfs/NIFTYBEES", "label": "ETFs"}]


# ------------------------------------------------------------------------------------------------------------------ end to end

@pg
async def test_a_question_on_the_results_page_reads_the_page_first_and_links_it(app, monkeypatch):
    from test_ask_engine import fresh_switch
    await fresh_switch(app)
    read = []

    async def fake_read(gw, a):
        read.append(a)
        from finlit.mcp.tools import Out
        return Out({"page": "Results calendar", "link": "/results", "reads": {"/api/results/quarter": {"rows": [{"symbol": "INFY", "verdict": "Strong"}]}}},
                   source="FinLit's Results calendar page (finlitventures.com/results)")
    monkeypatch.setattr(T.BY_NAME["read_finlit_page"], "handler", fake_read)
    client = FakeClient([{"text": ["Infosys's result was Strong [FinLit Results calendar, 7 Dec 2026]."]}])
    enable(app, client)
    m = await signed_in(app, "pg614@example.com", plan="gold")
    r, ev = await ask(m, "which of these results were strong?", page="/results")
    assert r.status_code == 200 and read == [{"page": "results"}]
    assert ("status", {"text": "Reading FinLit's Results calendar page"}) in ev
    sent = str(client.calls[0]["messages"])
    assert "Results calendar page (/results)" in sent and "INFY" in sent                # named in the note, and read before the model
    assert {"to": "/results", "label": "Results calendar"} in ev[-1][1]["pages"]
    assert (await m.post("/api/ask", json={"question": "x", "page": "https://evil.example"})).status_code == 422


SAMPLE_ARGS = {"symbol": "RELIANCE", "id": "x", "query": "tata", "date": "2026-12-07"}
ID_FOR = {"indices": "NIF50", "commodities": "GOLD", "ipo": "1", "options": "NIFTY", "sector": "banks", "macro_outlook": "Banking", "world": "oil", "world_desk": "1", "world_sectors": "brent_up_5pct_week",
          "news_journal": "a-story", "superinvestors_tracked": "ashish-kacholia", "screens": "1", "funds": "119551", "fund_scores": "Flexi Cap",
          "fund_compare": "119551,120503", "results_quarter": "2026-09", "deals": "some client"}


@pg
async def test_every_page_reads_the_real_website_routes_without_a_refused_request(app):
    """Every registry page, with its symbol and id, through the real member gateway as a Gold member on the test database: a page may be empty or
    not found there, but no read may be refused for its parameters (400 or 422), the mistake that would leave a page unread in production."""
    from finlit.ask.gateway import MemberGateway
    from finlit.auth.routes import cookie_name
    st = app.state.settings
    c = await signed_in(app, "every614@example.com", plan="gold")
    me = (await c.get("/api/auth/me")).json()
    gw = MemberGateway(app, "test", "127.0.0.1", cookie_name=cookie_name(st), cookie=c.cookies.get(cookie_name(st)), csrf=me["csrf"], origin="http://test")
    refused = []
    try:
        for page in SP.PAGES:
            out = await SP.read_finlit_page(gw, {**SAMPLE_ARGS, "page": page.key, "id": ID_FOR.get(page.key, "x")})
            for route, data in out.data["reads"].items():
                if isinstance(data, dict) and "not accepted" in str(data.get("error", "")):
                    refused.append((page.key, route, data["error"]))
    finally:
        await gw.aclose()
    assert refused == []
