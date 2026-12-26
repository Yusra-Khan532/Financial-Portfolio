"""Task #935, part B: a market value whose share count was settled by hand from the company's filing (finlit/settled_shares.py). Evonile's row is the
real one; the page is built from the recorded Reliance bundle under a made-up symbol."""
import copy
import json
from datetime import date

import pytest

from finlit import livequote, seo, worker
from finlit import settled_shares as SS
from finlit.normalize import market
from finlit.screener import compute as screener_compute
from finlit.screener import listing
from finlit.snapshot import build

DAY = date(2026, 12, 26)
LINK = "https://example.com/filing.pdf"


@pytest.fixture
def rows(monkeypatch):
    """ZZSET: settled; ZZCHK: being checked. Dates far ahead, so the tests never end with a real row."""
    monkeypatch.setattr(SS, "ROWS", {
        "ZZSET": SS.Settled(full=10_00_00_000, partly=2_50_00_000, day=date(2026, 12, 4), until=date(2999, 1, 1), link=LINK),
        "ZZCHK": SS.Settled(full=None, day=date(2026, 12, 4), until=date(2999, 1, 1), link=LINK)})


def test_evoniles_row_is_the_filings_own():
    r = SS.ROWS["EVONILE"]
    assert r.full * 5 + r.partly * 3.75 == 162033355        # the paid-up capital the same filing states: Rs 16,20,33,355
    assert r.link.startswith("https://evonilepharma.com/")
    cap, source, words = SS.value("evonile", 1473.8, DAY)
    assert (cap, source) == (3638.93, "filing")
    assert words == "2,46,90,797 fully paid shares x the price (filing of 4 Dec 2026); without 1,02,87,832 partly paid rights shares."


def test_a_row_ends_in_being_checked_and_never_in_the_providers_figure():
    assert SS.value("EVONILE", 1473.8, SS.ROWS["EVONILE"].until)[1] == "filing"
    for price, day in ((1473.8, date(2027, 4, 1)), (736.9, DAY), (2947.6, DAY), (None, DAY), (0, DAY)):     # after its last day; a split or bonus; no price
        assert SS.value("EVONILE", price, day) == (None, "checking", SS.CHECKING)
        assert SS.on_quote({"price": price, "marketCapCr": 6371.53}, "EVONILE", day)["marketCapCr"] is None
    assert SS.value("RELIANCE", 100.0) is None and SS.value(None, 100.0) is None


def test_every_other_company_keeps_the_very_same_quote():
    q = {"price": 100.0, "marketCapCr": 5.0}
    assert SS.on_quote(q, "RELIANCE") is q
    s = {"quote": dict(q), "profile": {"symbol": "RELIANCE", "marketCapCr": 4.0}}
    before = copy.deepcopy(s)
    assert SS.on_summary(s, "RELIANCE") is False and s == before
    view = {"latest": {"pb": {"value": 1.0}}}
    SS.on_ratios(view, "RELIANCE", 100.0)
    assert view == {"latest": {"pb": {"value": 1.0}}}


def test_the_providers_quote_is_settled_where_it_is_read(rows):
    raw = {"current_price": 200.0, "change": 1.0, "market_cap": 9999.0, "tradetime": "2026-12-24T15:30:00Z"}
    assert market.quote({"ZZSET": raw}, "ZZSET")["marketCapCr"] == 2000.0
    assert market.quote({"ZZCHK": raw}, "ZZCHK")["marketCapCr"] is None
    assert market.quote({"ZZX": raw}, "ZZX")["marketCapCr"] == 9999.0
    got = {r["symbol"]: r["market_cap"] for r in listing.parse({s: raw for s in ("ZZSET", "ZZCHK", "ZZX")}, {s: s for s in ("ZZSET", "ZZCHK", "ZZX")})}
    assert got == {"ZZSET": 2000.0, "ZZCHK": None, "ZZX": 9999.0}             # the screener, the lists and the size class


def _page(bundle, symbol):
    b = copy.deepcopy(bundle)
    b["quote"][symbol] = b["quote"].pop("RELIANCE")
    b["symbol"] = symbol
    return build(b)


def test_the_page_built_on_a_settled_count_agrees_everywhere(rows, reliance_bundle):
    s, plain = _page(reliance_bundle, "ZZSET"), _page(reliance_bundle, "ZZPLAIN")
    price = s["summary"]["quote"]["price"]
    cap = round(price * 10, 2)                                                 # 10 crore fully paid shares
    prof, latest = s["summary"]["profile"], s["ratios"]["latest"]
    assert cap == s["summary"]["quote"]["marketCapCr"] == prof["marketCapCr"] == latest["market_cap"]["value"]
    assert prof["marketCapSource"] == "filing" and "without 2,50,00,000 partly paid rights shares" in prof["marketCapNote"] == latest["market_cap"]["note"]
    factor = cap / plain["summary"]["quote"]["marketCapCr"]
    for k in ("pb", "ps"):                                                     # the provider's own multiple is set aside; FinLit's rests on the new count
        assert plain["ratios"]["latest"][k]["rule"] == "finedge" and latest[k]["rule"] != "finedge"
        assert latest[k]["value"] == pytest.approx(plain["ratios"]["latest"][k]["value"] * factor, rel=0.25)
        assert "FinEdge sent no" not in latest[k]["note"] and latest[k]["note"].startswith("Worked out by FinLit on the share count above: market cap")
    assert latest["pe"]["value"] == pytest.approx(plain["ratios"]["latest"]["pe"]["value"] * factor, abs=0.02)
    m = screener_compute.compute(s)
    assert m["market_cap"] == cap and m["pb"] == latest["pb"]["value"] and m["enterprise_value"] == pytest.approx(cap + m["net_debt"])
    assert "marketCapNote" not in plain["summary"]["profile"] and plain["summary"]["profile"]["marketCapSource"] == "quote"
    facts = seo.company_facts(s)
    assert facts["capNote"] == prof["marketCapNote"] and "capNote" not in seo.company_facts(plain)


def test_while_it_is_checked_nothing_is_built_on_it(rows, reliance_bundle):
    s = _page(reliance_bundle, "ZZCHK")
    prof, view = s["summary"]["profile"], s["ratios"]
    assert s["summary"]["quote"]["marketCapCr"] is None and prof["marketCapCr"] is None and prof["marketCapNote"] == SS.CHECKING
    for k in ("market_cap", *SS.MULTIPLES):
        assert k not in view["latest"] and view["blanks"][k] == SS.CHECKING, k
    m = screener_compute.compute(s)
    for k in ("market_cap", "enterprise_value", "pe", "pb", "ps", "pfcf", "ev_ebitda", "ev_sales", "price_cfo", "fcf_yield"):
        assert m.get(k) is None, k
    assert all(x.get("value") is None for x in s["summary"]["keyMetrics"] if x["key"] in ("market_cap", *SS.MULTIPLES))
    json.dumps(s, default=str)


def test_a_report_stored_before_the_row_follows_at_the_next_price(rows, reliance_bundle):
    for sym, cap, source in (("ZZSET", 2000.0, "filing"), ("ZZCHK", None, "checking")):
        s = _page(reliance_bundle, "ZZPLAIN")                                  # stored before: the provider's count and multiples
        s["summary"]["profile"]["symbol"] = sym
        s["summary"]["quote"] = {**s["summary"]["quote"], "price": 200.0, "previousClose": 199.0}
        worker.one_market_cap(s["summary"])
        assert s["summary"]["quote"]["marketCapCr"] == s["summary"]["profile"]["marketCapCr"] == cap and s["summary"]["profile"]["marketCapSource"] == source
        assert next(x for x in s["summary"]["keyMetrics"] if x["key"] == "market_cap")["value"] == cap
        m = screener_compute.compute(s)
        assert m.get("market_cap") == cap and m.get("pb") is None and m.get("ps") is None    # the provider's multiples wait, blank, for the rebuild
        live = livequote.overlay(s["summary"]["quote"], {"price": 210.0, "previousClose": 200.0, "asOf": "2999-01-01T10:00:00+05:30"})
        assert live["marketCapCr"] == (2100.0 if cap else None)                # the header between two runs


def test_a_row_that_ended_leaves_no_words_behind():
    s = {"quote": {"price": 10.0, "marketCapCr": 50.0}, "profile": {"symbol": "ZZOLD", "marketCapCr": 40.0, "marketCapSource": "filing", "marketCapNote": "old"}}
    worker.one_market_cap(s)
    assert s["profile"] == {"symbol": "ZZOLD", "marketCapCr": 50.0, "marketCapSource": "quote"}
