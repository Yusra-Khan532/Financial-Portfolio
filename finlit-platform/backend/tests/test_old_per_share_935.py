"""Task #935, the third step (27 Dec 2026): a company whose market value was settled after a bonus or split, while its accounts are still per old share. Bosch:
market value right on 58.99 crore shares, earnings of Rs 940.27 a share on 2.95 crore, a dividend yield of 9.28% and a 52-week high of 8,998.47."""
import copy
import json
from dataclasses import replace
from datetime import date

import pytest

from finlit import settled_shares as SS
from finlit import worker
from finlit.ask import ladder
from finlit.mcp import tools
from finlit.screener import compute as SC
from finlit.snapshot import build

SEVEN = {"BOSCHLTD": (2.95, "split and bonus of 23 Dec 2026"), "CHOICEIN": (22.28, "bonus of 18 Dec 2026"), "SBCL": (5.76, "bonus of 24 Dec 2026"), "KAPSTON": (3.04, "split of 10 Dec 2026"),
         "VGL": (5.15, "split of 27 Nov 2026"), "CKKRETAIL": (1.94, "bonus of 8 Dec 2026"), "512014": (1.04, "bonus of 18 Dec 2026")}


# the highs FinLit's pages showed on 28 Dec 2026: only Bosch's was on the old shares
HIGHS = {"BOSCHLTD": 8998.47, "CHOICEIN": 430.0, "SBCL": 429.33, "KAPSTON": 159.75, "VGL": 32.24, "CKKRETAIL": 54.88, "512014": 226.35}
FITS = {"CHOICEIN", "SBCL", "KAPSTON", "VGL", "CKKRETAIL", "512014"}


def report(base, sym, count=None, high=None, dividends=True):
    """The recorded report under another symbol, its accounts stating `count` crore shares, with a dividend paid and a high from the provider."""
    b = copy.deepcopy(base)
    if not dividends:
        b["dividends"], b["corporate_actions"] = {}, {}
    r = SS.ROWS.get(sym)
    b["symbol"], b["symbol_row"] = sym, {**(b.get("symbol_row") or {}), "symbol": sym}
    b["quote"] = {sym: {**b["quote"]["RELIANCE"], "current_price": (r.price if r else None) or b["quote"]["RELIANCE"]["current_price"], **({} if high is None else {"high52": high})}}
    s = build(b)
    if count is None:
        return s
    from finlit.normalize import statements
    real = statements.profit_and_loss

    def with_count(rows, freq, *a, **kw):
        t = real(rows, freq, *a, **kw)
        t["rows"]["diluted_shares_cr"] = [count] * len(t["periods"])
        return t
    statements.profit_and_loss = with_count
    try:
        s = build(b)
    finally:
        statements.profit_and_loss = real
    s["summary"]["profile"]["symbol"] = sym                       # the recorded profile names Reliance
    return s


@pytest.mark.parametrize("sym", sorted(SEVEN))
def test_each_settled_company(reliance_bundle, sym):
    count, said = SEVEN[sym]
    s = report(reliance_bundle, sym, count, HIGHS[sym])
    summ, fin, view = s["summary"], s["financials"], s["ratios"]
    note = f"Earnings per share are on the shares before the {said}; the new shares are not counted yet."
    assert fin["perShareNote"] == note and fin["perShareOld"] is True and note in summ["dataQuality"]["notes"]
    assert [v for v in fin["yearly"]["pl"]["rows"]["eps"] if v] and summ["quote"]["marketCapCr"]                 # as reported, and the value stands
    if sym in FITS:                                               # it fits the year's prices on today's shares: shown, and no word about it
        assert summ["range52"]["high"] == summ["quote"]["high52"] == HIGHS[sym] and "perShareNote" not in summ["profile"]
    else:
        assert summ["range52"]["high"] is summ["quote"]["high52"] is None
        assert summ["profile"]["perShareNote"] == f"The 52-week high is not shown: it is from before the {said}."
    assert summ["range52"]["low"] is not None
    assert "dividend_yield" not in view["latest"] and view["blanks"]["dividend_yield"] == f"The dividend yield is not shown: the dividends were paid on the shares before the {said}." and "pe" in view["latest"]
    assert not any(m["key"] == "dividend_yield" and m["value"] is not None for m in summ["keyMetrics"])
    m = SC.compute(s)
    assert all((m.get(k) is None) == (sym not in FITS) for k in ("high_52w", "pct_from_high"))
    assert all(m.get(k) is None for k in SC.OLD_PER_SHARE) and m["pe"] and m["market_cap"] and m["low_52w"]


@pytest.mark.parametrize("sym", sorted(SEVEN))
def test_it_ends_by_itself_with_the_new_count(reliance_bundle, sym, monkeypatch):
    monkeypatch.setitem(SS.ROWS, sym, replace(SS.ROWS[sym], price=None, top=100.0))                      # the recorded candles are Reliance's: at its own price they make one series
    s = report(reliance_bundle, sym, round(SS.ROWS[sym].full / 1e7, 2), high=120.0)      # the provider's high is on the new shares too
    m = SC.compute(s)
    assert "perShareNote" not in s["financials"] and "perShareNote" not in s["summary"]["profile"]
    assert "dividend_yield" in s["ratios"]["latest"] and s["summary"]["range52"]["high"] and m["eps"] and m["high_52w"] and m["graham_value"]


@pytest.mark.parametrize("sym", ["CHOICEIN", "KAPSTON", "VGL", "CKKRETAIL"])
def test_a_company_that_paid_no_dividend_keeps_its_zero(reliance_bundle, sym):
    """28 Dec 2026, live: these four paid none in 12 months, and the page said their dividends were paid on the shares before the bonus."""
    s = report(reliance_bundle, sym, SEVEN[sym][0], HIGHS[sym], dividends=False)
    s = json.loads(json.dumps(s, default=str))
    summ = json.dumps(s["summary"]).encode()
    served = {k: json.loads(SS.guard_body(k, json.dumps(s[k]).encode(), "e", sym, summ, date(2026, 12, 28))[0]) for k in ("summary", "ratios")}
    for view in (s["ratios"], served["ratios"]):
        assert view["latest"]["dividend_yield"]["value"] == 0 and "dividend_yield" not in view["blanks"]
    assert [m["value"] for m in served["summary"]["keyMetrics"] if m["key"] == "dividend_yield"] == [0]
    assert SC.compute(s)["dividend_yield"] == 0
    ratios = {"latest": {"dividend_yield": 0.0}, "blanks": {}}
    SS.on_parts(dict(s["summary"]["profile"]), dict(s["summary"]["quote"]), ratios, sym, date(2026, 12, 28))
    assert ratios["latest"]["dividend_yield"] == 0 and "dividend_yield" not in ratios["blanks"]


def test_a_row_nobody_has_read_the_year_for_says_may_be(reliance_bundle, monkeypatch):
    monkeypatch.setitem(SS.ROWS, "CKKRETAIL", replace(SS.ROWS["CKKRETAIL"], top=None))
    s = report(reliance_bundle, "CKKRETAIL", 1.94, 54.88)["summary"]
    assert s["range52"]["high"] is None and s["profile"]["perShareNote"] == "The 52-week high is not shown: it may be from before the bonus of 8 Dec 2026."


def test_which_high_fits():
    assert all(SS.high_fits(s, h, SS.ROWS[s].price) == (s in FITS) for s, h in HIGHS.items())
    assert SS.high_fits("CHOICEIN", 650.0, 600.0) and not SS.high_fits("CHOICEIN", 650.0, 365.0)                # the price itself has risen since: its high is the new one
    assert SS.high_fits("BOSCHLTD", 3330.0, 2790.0)                                                            # the provider's figure on today's shares comes back by itself
    assert SS.high_fits("RELIANCE", 9e9) and SS.high_fits("EVONILE", 9e9) and SS.high_fits("BOSCHLTD", None)


@pytest.mark.parametrize("high,shown", [(430.0, 430.0), (860.0, None)])
def test_a_stored_report_keeps_a_high_that_fits(high, shown):
    s = {"quote": {"price": 363.5, "marketCapCr": 1.0, "high52": high}, "range52": {"high": high, "low": 284.27}, "profile": {"symbol": "CHOICEIN", "accountsShares": 22.28}, "keyMetrics": []}
    worker.one_market_cap(s)
    assert s["quote"]["high52"] == s["range52"]["high"] == shown and ("perShareNote" in s["profile"]) == (shown is None)
    assert SS.on_quote({"price": 363.5, "marketCapCr": 1.0, "high52": high}, "CHOICEIN", date(2026, 12, 28))["high52"] == shown


def _no_high(base, sym, closes_top):
    """The report of a company whose provider sends no 52-week high at all; the year's closes top out at `closes_top` times the price."""
    b = copy.deepcopy(base)
    p = SS.ROWS[sym].price
    b["quote"] = {sym: {**{k: v for k, v in b["quote"]["RELIANCE"].items() if k != "high52"}, "current_price": p}}
    b["symbol"], b["symbol_row"] = sym, {**(b.get("symbol_row") or {}), "symbol": sym}
    rows = sorted(b["daily_quotes"]["price"], key=lambda r: str(r["quote_date"]))
    for i, r in enumerate(rows):
        for k in ("open_price", "high_price", "low_price", "close_price"):
            r[k] = round(p * (closes_top if len(rows) - 60 < i < len(rows) - 50 else 1.0), 2)
    return b


@pytest.mark.parametrize("top,shown", [(1.1, True), (1.3, False)])
def test_a_provider_that_sends_no_high_leaves_the_years_own(reliance_bundle, monkeypatch, top, shown):
    """Task #942: the words say a high was from before the bonus; with none sent, the stored closes' high stands when it fits, and nothing is said."""
    from finlit.normalize import statements
    real = statements.profit_and_loss

    def old(rows, freq, *a, **kw):
        t = real(rows, freq, *a, **kw)
        t["rows"]["diluted_shares_cr"] = [22.28] * len(t["periods"])
        return t
    monkeypatch.setattr(statements, "profit_and_loss", old)
    monkeypatch.setitem(SS.ROWS, "CHOICEIN", replace(SS.ROWS["CHOICEIN"], top=365.55))
    s = json.loads(json.dumps(build(_no_high(reliance_bundle, "CHOICEIN", top))["summary"], default=str))
    s["profile"]["symbol"] = "CHOICEIN"
    for _ in range(2):                                    # as built, and again as served
        assert s["range52"]["high"] == (round(365.55 * top, 2) if shown else None) and ("perShareNote" in s["profile"]) == (not shown), s["range52"]
        worker.one_market_cap(s)


def test_no_high_anywhere_is_not_explained_by_the_bonus():
    s = {"quote": {"price": 2910.0, "marketCapCr": 1.0, "high52": None}, "range52": {"high": None, "low": 2700.0}, "profile": {"symbol": "BOSCHLTD", "accountsShares": 2.95}, "keyMetrics": []}
    worker.one_market_cap(s)
    assert "perShareNote" not in s["profile"]


def test_the_lists_leave_out_only_a_high_that_does_not_fit():
    from finlit.screener import listing
    recs = [{"symbol": s, "price": p, "change_pct": None, "market_cap": 1.0, "high52": HIGHS[s], "low52": 1.0, "volume": 1, "traded_at": None} for s, p in (("BOSCHLTD", 2790.0), ("CHOICEIN", 363.5))]
    listing.settle_counts(recs, {}, {}, {})
    assert [r["high52"] for r in recs] == [None, 430.0]


def test_no_other_company_changes(reliance_bundle, monkeypatch):
    with_rows = build(copy.deepcopy(reliance_bundle))
    monkeypatch.setattr(SS, "ROWS", {})
    without = build(copy.deepcopy(reliance_bundle))
    for s in (with_rows, without):
        for part in s.values():
            (part.get("meta") or {}).pop("generatedAt", None) if isinstance(part, dict) else None
    strip = lambda s: json.loads(json.dumps(s, default=str).replace("generatedAt", "x"))      # noqa: E731
    a, b = strip(with_rows), strip(without)
    assert a["summary"]["quote"] == b["summary"]["quote"] and a["summary"]["range52"] == b["summary"]["range52"] and a["ratios"]["latest"] == b["ratios"]["latest"]
    assert a["financials"]["yearly"] == b["financials"]["yearly"] and "perShareNote" not in json.dumps(a) and "accountsShares" not in json.dumps(a)
    assert SC.compute(with_rows)["eps"] == SC.compute(without)["eps"] is not None


@pytest.mark.parametrize("sym", ["EVONILE", "MITTAL", "JOJO"])
def test_a_row_without_a_bonus_or_split_date_or_count_is_left_as_it_was(sym):
    assert SS.per_share_old(sym, 1.0) is None and SS.per_share_old(sym, None) is None and SS.per_share_old("RELIANCE", 1.0) is None


def test_a_report_stored_before_the_row_follows_at_once(reliance_bundle):
    s = json.loads(json.dumps(build(copy.deepcopy(reliance_bundle)), default=str))
    s["summary"]["quote"].update(price=2910.0, marketCapCr=8583.37, high52=8998.47)
    s["summary"]["range52"]["high"] = 8998.47
    s["ratios"]["latest"]["dividend_yield"] = {"value": 9.28, "rule": "fallback"}
    summ = json.dumps(s["summary"]).encode()
    got = lambda k: json.loads(SS.guard_body(k, json.dumps(s[k]).encode(), "e", "BOSCHLTD", summ, date(2026, 12, 28))[0])      # noqa: E731
    page = got("summary")
    assert page["range52"]["high"] is page["quote"]["high52"] is None and page["quote"]["marketCapCr"] == 171667.3 and "23 Dec 2026" in page["profile"]["perShareNote"]
    assert "dividend_yield" not in got("ratios")["latest"] and "23 Dec 2026" in got("ratios")["blanks"]["dividend_yield"]
    assert got("financials")["perShareNote"].startswith("Earnings per share are on the shares before the split and bonus")
    body = json.dumps(s["financials"]).encode()
    assert SS.guard_body("financials", body, "e", "RELIANCE", summ) == (body, "e")                                   # byte for byte


def test_the_quote_job_does_not_bring_the_old_high_back():
    s = {"quote": {"price": 2910.0, "marketCapCr": 1.0, "high52": 8998.47}, "range52": {"high": 8998.47, "low": 2700.0}, "profile": {"symbol": "BOSCHLTD", "accountsShares": 2.95}, "keyMetrics": []}
    worker.one_market_cap(s)
    assert s["quote"]["high52"] is s["range52"]["high"] is None and s["range52"]["low"] == 2700.0
    assert SS.on_quote({"price": 2910.0, "marketCapCr": 1.0, "high52": 8998.47, "low52": 2700.0}, "BOSCHLTD", date(2026, 12, 28)) == {"price": 2910.0, "marketCapCr": 171667.3, "high52": None, "low52": 2700.0}
    assert SS.on_quote({"price": 1487.0, "marketCapCr": 1.0, "high52": 1600.0}, "EVONILE", date(2026, 12, 28))["high52"] == 1600.0


# ------------------------------------------------------------------ FinLit AI

@pytest.mark.asyncio
async def test_finlit_ai_is_told_what_the_earnings_are_per(monkeypatch):
    """Its tool said of every company that figures per share are already adjusted for every later bonus and split."""
    fin = {"meta": {"statement": "standalone"}, "unit": "Cr", "yearly": {"pl": {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"eps": [683.27, 940.27], "diluted_shares_cr": [2.95, 2.95]}}},
           "quarterly": {"pl": {}}}

    async def section(_gw, _sym, part=None):
        return fin

    async def none(*a, **k):
        return None
    monkeypatch.setattr(tools, "_section", section)
    monkeypatch.setattr(tools, "_stored_only", none)
    plain = await tools.get_financials(None, {"symbol": "BOSCHLTD", "period": "annual", "limit": 5})
    assert plain.data["perShareBasis"].startswith("adjusted for every later split")
    SS.on_financials(fin, "BOSCHLTD")
    got = await tools.get_financials(None, {"symbol": "BOSCHLTD", "period": "annual", "limit": 5})
    assert got.data["perShareBasis"] == fin["perShareNote"] and any("never divide a price by it" in n for n in got.notes)
    assert not any("already adjusted for every later split" in n for n in got.notes)
    got.data["perShareBasis"] = "Other words of the split and bonus, before the split and bonus of 23 Dec 2026."      # the field decides, never the words
    said = " ".join(ladder.growth_lines("BOSCHLTD", got.data, "eps", 25, 26))
    assert "before the split and bonus of 23 Dec 2026" in said and "today's share count" not in said
    said = " ".join(ladder.growth_lines("BOSCHLTD", plain.data, "eps", 25, 26))
    assert "today's share count" in said


# ------------------------------------------------------------------ the readers past store.get_section

def _old_report(base):
    """Bosch's report as it was stored on 27 Dec, before any of this."""
    s = json.loads(json.dumps(build(copy.deepcopy(base)), default=str))
    s["summary"]["profile"].update(symbol="BOSCHLTD", marketCapCr=8583.37)
    s["summary"]["quote"].update(price=2910.0, marketCapCr=8583.37, high52=8998.47, low52=2893.4)
    s["summary"]["range52"] = {"high": 8998.47, "low": 2893.4}
    s["summary"]["keyMetrics"] = [{"key": k, "value": v, "period": p} for k, v, p in (("market_cap", 8583.37, "Today"), ("pe", 3.24, "TTM"), ("pb", 1.12, "TTM"), ("dividend_yield", 9.28, "TTM"))]
    s["ratios"]["latest"].update({"pe": {"value": 3.24, "rule": "override"}, "pb": {"value": 1.12, "rule": "finedge"}, "dividend_yield": {"value": 9.28, "rule": "fallback"}})
    return s


def test_the_portfolio_shows_no_figure_on_the_old_count(reliance_bundle):
    from finlit import portfolio_overview as PO
    s = _old_report(reliance_bundle)
    pl = s["financials"]["yearly"]["pl"]
    parts = {"summary": {"quote": s["summary"]["quote"], "profile": {k: s["summary"]["profile"].get(k) for k in ("name", "sector", "marketCapCr", "marketCapShares", "accountsShares")}},
             "ratios": {"latest": {k: s["ratios"]["latest"].get(k) for k in PO.RATIO_KEYS}, "blanks": {}},
             "financials": {"yearly": {"periods": pl["periods"], "ends": pl["periodEnds"], "rows": pl["rows"], "equity": []}, "quarterly": {}}}
    was = copy.deepcopy(parts)
    got = PO.holding("BOSCHLTD", parts, None, False)
    assert got["marketCapCr"] == 171667.3 and got["ratios"]["pe"] == {"value": None, "why": SS.REWORK} and got["ratios"]["pb"]["value"] is None
    assert got["ratios"]["dividend_yield"]["why"].endswith("the dividends were paid on the shares before the split and bonus of 23 Dec 2026.")
    assert got["financials"]["year"]["eps"]["value"] is None and "23 Dec 2026" in got["financials"]["year"]["eps"]["why"] and got["financials"]["year"]["revenue"]["value"]
    parts["summary"]["profile"].update(marketCapShares=589922000, accountsShares=2.95)                       # rebuilt on the settled count: its P/E is FinLit's own
    parts["ratios"]["latest"]["pe"] = {"value": 61.9}
    assert PO.holding("BOSCHLTD", parts, None, False)["ratios"]["pe"]["value"] == 61.9
    other = PO.holding("RELIANCE", was, None, False)
    assert other["ratios"]["pe"]["value"] == 3.24 and other["ratios"]["dividend_yield"]["value"] == 9.28 and other["financials"]["year"]["eps"]["value"]


@pytest.mark.asyncio
async def test_the_text_and_questions_search_engines_read(reliance_bundle):
    from finlit import seo, seofacts
    s = _old_report(reliance_bundle)

    class Conn:
        async def fetch(self, _sql, _sym, sections):
            return [{"statement": "consolidated", "section": k, "body": json.dumps(s[k])} for k in sections if k in s]
    text = {}
    for sym in ("BOSCHLTD", "RELIANCE"):
        facts, _ = await seofacts.company_facts(Conn(), sym, True)
        text[sym] = json.dumps(facts) + json.dumps(seo.company_answers("The company", facts))
    assert [x for x in ("9.28", "3.24", "8998.47", "8583.37") if x not in text["RELIANCE"]] == []
    assert not any(x in text["BOSCHLTD"] for x in ("9.28", "3.24", "8998.47", "8583.37")) and "171667.3" in text["BOSCHLTD"]


def test_a_company_with_no_stored_report():
    facts = {"price": 2910.0, "high52": 8998.47, "low52": 2893.4, "metrics": {"pe": {"v": 3.24, "p": "x"}, "dividend_yield": {"v": 9.28, "p": "x"}, "roe": {"v": 34.55, "p": "x"}, "market_cap": {"v": 8583.37, "p": "x"}}}
    assert SS.on_facts(facts, "BOSCHLTD", date(2026, 12, 28)) == {"price": 2910.0, "metrics": {"roe": {"v": 34.55, "p": "x"}, "market_cap": {"v": 171667.3, "p": "Today"}}}
    assert SS.on_facts(facts, "RELIANCE") is facts


@pytest.mark.asyncio
async def test_the_alert_on_the_52_week_high():
    from finlit import alertengine as AE
    closes = [54735.0] * 30 + [3270.0, 2910.0]

    class Conn:
        async def fetch(self, _sql, symbols, *a):
            return [{"symbol": s, "close": c, "high": c, "low": c, "volume": 10} for s in symbols for c in (closes if s != "SMOOTH" else [100.0] * 30 + [95.0])]
    got = await AE.load_values(Conn(), ["BOSCHLTD", "SMOOTH"], {"from_high52"})
    assert got["BOSCHLTD"]["from_high52"] is None and got["SMOOTH"]["from_high52"] == 5.0
