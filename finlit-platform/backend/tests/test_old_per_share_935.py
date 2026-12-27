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


def report(base, sym, count=None):
    """The recorded report under another symbol, its accounts stating `count` crore shares, with a dividend paid and a high from the provider."""
    b = copy.deepcopy(base)
    r = SS.ROWS.get(sym)
    b["symbol"], b["symbol_row"] = sym, {**(b.get("symbol_row") or {}), "symbol": sym}
    b["quote"] = {sym: {**b["quote"]["RELIANCE"], "current_price": (r.price if r else None) or b["quote"]["RELIANCE"]["current_price"]}}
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
    s = report(reliance_bundle, sym, count)
    summ, fin, view = s["summary"], s["financials"], s["ratios"]
    note = f"Earnings are per share as it was before the {said}; the new shares are not in it."
    assert fin["perShareNote"] == note and note in summ["dataQuality"]["notes"]
    assert [v for v in fin["yearly"]["pl"]["rows"]["eps"] if v] and summ["quote"]["marketCapCr"]                 # as reported, and the value stands
    assert summ["range52"]["high"] is summ["quote"]["high52"] is None and summ["range52"]["low"] is not None
    assert summ["profile"]["perShareNote"] == f"The 52-week high is not shown: the company's stored figures are per share as it was before the {said}; the new shares are not in it."
    assert "dividend_yield" not in view["latest"] and said in view["blanks"]["dividend_yield"] and "pe" in view["latest"]
    assert not any(m["key"] == "dividend_yield" and m["value"] is not None for m in summ["keyMetrics"])
    m = SC.compute(s)
    assert all(m.get(k) is None for k in SC.OLD_PER_SHARE) and m["pe"] and m["market_cap"] and m["low_52w"]


@pytest.mark.parametrize("sym", sorted(SEVEN))
def test_it_ends_by_itself_with_the_new_count(reliance_bundle, sym, monkeypatch):
    monkeypatch.setitem(SS.ROWS, sym, replace(SS.ROWS[sym], price=None))                      # the recorded candles are Reliance's: at its own price they make one series
    s = report(reliance_bundle, sym, round(SS.ROWS[sym].full / 1e7, 2))
    m = SC.compute(s)
    assert "perShareNote" not in s["financials"] and "perShareNote" not in s["summary"]["profile"]
    assert "dividend_yield" in s["ratios"]["latest"] and s["summary"]["range52"]["high"] and m["eps"] and m["high_52w"] and m["graham_value"]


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
    assert got("financials")["perShareNote"].startswith("Earnings are per share as it was before the split and bonus")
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
    said = " ".join(ladder.growth_lines("BOSCHLTD", got.data, "eps", 25, 26))
    assert "before the split and bonus of 23 Dec 2026" in said and "today's share count" not in said
    said = " ".join(ladder.growth_lines("BOSCHLTD", plain.data, "eps", 25, 26))
    assert "today's share count" in said
