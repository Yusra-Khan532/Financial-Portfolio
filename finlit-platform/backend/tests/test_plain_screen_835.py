"""FinLit AI plan D2 part 3 (task #835): a screen in plain words, read by fixed rules into the free screener's filters."""
from finlit.ask import plain_screen as P
from finlit.mcp import tools as M


def test_each_phrase_becomes_a_filter_and_is_said():
    p = P.parse("Debt-free large caps with ROE above 20% and sales growth over 15%, sorted by ROCE")
    assert p["args"] == {"filters": {"debt_to_equity": {"max": 0.05}, "roe": {"min": 20.0}, "sales_cagr_5y": {"min": 15.0}}, "cap": "Large",
                         "sort_by": "roce", "order": "desc"}
    said = {r["words"]: (r["filter"], r["default"]) for r in p["read"]}
    assert said["debt-free"] == ("debt to equity at most 0.05", "yes") and said["roe above 20%"] == ("ROE at least 20%", "no")
    assert p["notScreened"] == []


def test_numbers_win_over_defaults_and_signs_are_right():
    p = P.parse("companies down more than 30% in a year with market cap above 5,000 crore and P/E below 12")
    assert p["args"]["filters"] == {"market_cap": {"min": 5000.0}, "ret_1y": {"max": -30.0}, "pe": {"max": 12.0}}
    assert P.parse("market cap above 1,00,000 cr")["args"]["filters"] == {"market_cap": {"min": 100000.0}}
    q = P.parse("high ROE stocks with low PE and high dividend, lowest P/E first")
    assert q["args"]["filters"] == {"roe": {"min": 20}, "pe": {"max": 15}, "dividend_yield": {"min": 3}}
    assert q["args"]["sort_by"] == "pe" and q["args"]["order"] == "asc"


def test_judgement_words_are_never_screened():
    p = P.parse("best undervalued multibagger stocks to buy")
    assert p["args"] == {"filters": {}} and p["notScreened"] == ["best", "buy", "multibagger", "undervalued"]


def test_sector_names_and_every_metric_is_the_screeners_own():
    p = P.parse("Information Technology companies with high margins")
    assert p["args"]["sector"] == "Information Technology" and p["args"]["filters"] == {"operating_margin": {"min": 20}}
    keys = set([t for t in M.TOOLS if t.name == "screen_stocks"][0].properties["filters"]["propertyNames"]["enum"])
    assert {r[1] for r in P.RULES} <= keys


class Gw:
    def __init__(self):
        self.bodies = []

    async def json(self, path, params=None, method="GET", body=None, **k):
        self.bodies.append(body)
        return {"total": 1, "columns": body["columns"], "rows": [{"symbol": "TCS", "name": "TCS", "sector": "Information Technology", "cap": "Large", "v": [1, 2]}]}


async def test_the_tool_runs_the_free_screener_and_says_what_it_did_not_screen():
    gw = Gw()
    out = await P.screen_in_words(gw, {"text": "best debt-free large caps"})
    assert gw.bodies[0]["filters"] == {"debt_to_equity": {"max": 0.05}} and gw.bodies[0]["cats"] == {"cap": ["Large"]}
    assert out.data["rows"][0]["symbol"] == "TCS" and out.data["notScreened"] == ["best"] and any("Not screened: best" in n for n in out.notes)
    none = await P.screen_in_words(Gw(), {"text": "good stocks"})
    assert none.data["rows"] == [] and any("nothing was screened" in n for n in none.notes)
