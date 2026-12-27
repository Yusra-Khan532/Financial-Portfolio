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
        assert m.get("market_cap") == cap and not any(m.get(k) for k in SS.MULTIPLES)    # the provider's multiples wait, blank, for the rebuild
        live = livequote.overlay(s["summary"]["quote"], {"price": 210.0, "previousClose": 200.0, "asOf": "2999-01-01T10:00:00+05:30"})
        assert live["marketCapCr"] == (2100.0 if cap else None)                # the header between two runs


def test_a_row_that_ended_leaves_no_words_behind():
    s = {"quote": {"price": 10.0, "marketCapCr": 50.0}, "profile": {"symbol": "ZZOLD", "marketCapCr": 40.0, "marketCapSource": "filing", "marketCapNote": "old"}}
    worker.one_market_cap(s)
    assert s["profile"] == {"symbol": "ZZOLD", "marketCapCr": 50.0, "marketCapSource": "quote"}


def _raw(x):
    return json.dumps(x, default=str).encode()


@pytest.mark.parametrize("sym,cap,source", [("ZZSET", 2000.0, "filing"), ("ZZCHK", None, "checking")])
def test_a_stored_report_follows_the_row_the_moment_it_is_read(rows, reliance_bundle, sym, cap, source):
    """The first read after the deploy, and the morning a settled row turns into "checking": no price has changed and nothing was rebuilt yet."""
    s = _page(reliance_bundle, "ZZPLAIN")
    s["summary"]["profile"]["symbol"] = sym
    s["summary"]["quote"].update(price=200.0, previousClose=199.0, marketCapCr=6372.0)
    raw = _raw(s["summary"])
    body, etag = SS.guard_body("summary", raw, "e1", sym)
    got = json.loads(body)
    assert got["quote"]["marketCapCr"] == got["profile"]["marketCapCr"] == cap and got["profile"]["marketCapSource"] == source and etag != "e1"
    assert all(m["value"] is None for m in got["keyMetrics"] if m["key"] in SS.MULTIPLES)      # the provider's and FinLit's own: both on the old count
    live = livequote.overlay(got["quote"], {"price": 210.0, "previousClose": 200.0, "asOf": "2999-01-01T10:00:00+05:30"})
    assert live["marketCapCr"] == (2100.0 if cap else None)                                   # the header's live price
    view = json.loads(SS.guard_body("ratios", _raw(s["ratios"]), "e1", sym, raw)[0])
    assert view["latest"].get("market_cap", {}).get("value") == cap and not set(SS.MULTIPLES) & set(view["latest"])
    assert {k: view["blanks"][k] for k in ("pe", "pb", "ev_ebitda")} == dict.fromkeys(("pe", "pb", "ev_ebitda"), SS.REWORK if cap else SS.CHECKING)
    # the quote job has priced it since, but nothing was rebuilt: the multiples stay blank
    s["summary"]["profile"].update(marketCapSource="filing", marketCapCr=2000.0)
    later = json.loads(SS.guard_body("ratios", _raw(s["ratios"]), "e1", sym, _raw(s["summary"]))[0])
    assert not set(SS.MULTIPLES) & set(later["latest"])
    # a second read of the same gives the same, and a rebuilt report is served as it was built
    assert SS.guard_body("summary", raw, "e1", sym) == (body, etag)
    built = _page(reliance_bundle, sym)
    for sec in ("summary", "ratios"):
        b = _raw(built[sec])
        assert json.loads(SS.guard_body(sec, b, "e2", sym, _raw(built["summary"]))[0]) == json.loads(b), sec


def test_no_other_company_or_section_is_read_or_changed(rows):
    assert SS.guard_body("summary", b"not json", "e", "RELIANCE") == (b"not json", "e")
    assert SS.guard_body("financials", b"not json", "e", "ZZSET") == (b"not json", "e")


@pytest.mark.asyncio
async def test_the_store_and_the_portfolio_serve_it(rows, reliance_bundle):
    from finlit import portfolio_overview
    from finlit.store import Store
    s = _page(reliance_bundle, "ZZPLAIN")
    s["summary"]["profile"]["symbol"] = "ZZSET"
    s["summary"]["quote"].update(price=200.0, marketCapCr=6372.0)

    class Fake:
        async def _section_stored(self, symbol, statement, section):
            return (_raw(s[section]), "e")
    got = {sec: json.loads((await Store.get_section(Fake(), "ZZSET", "standalone", sec))[0]) for sec in ("summary", "ratios")}
    assert got["summary"]["profile"]["marketCapCr"] == got["ratios"]["latest"]["market_cap"]["value"] == 2000.0
    parts = {"summary": {"quote": s["summary"]["quote"], "profile": s["summary"]["profile"]}}
    assert portfolio_overview.holding("ZZSET", parts, None, False)["marketCapCr"] == 2000.0
    parts["summary"]["profile"] = {**s["summary"]["profile"], "symbol": "ZZCHK"}
    assert portfolio_overview.holding("ZZCHK", parts, None, False)["marketCapCr"] is None
    assert parts["summary"]["quote"]["marketCapCr"] == 6372.0                                  # the caller's own copy is untouched


# 27 Dec 2026: the counts after a bonus or split, from the company's filing, with the price of 24 Dec 2026 and what the page showed that morning
@pytest.mark.parametrize("sym,price,shown,right", [("BOSCHLTD", 2910.0, 8583.37, 171667.3), ("CHOICEIN", 365.55, 8143.59, 16324.28), ("SBCL", 392.1, 2258.66, 6775.98),
                                                   ("KAPSTON", 120.1, 365.49, 1827.45), ("VGL", 21.56, 111.1, 277.74)])
def test_the_companies_whose_new_shares_the_provider_did_not_have(sym, price, shown, right):
    q = SS.on_quote({"price": price, "marketCapCr": shown}, sym, date(2026, 12, 27))
    assert q["marketCapCr"] == right and shown < right
    row = SS.ROWS[sym]
    assert SS.value(sym, price, date(2026, 12, 27))[1] == "filing" and row.link.startswith("https://nsearchives.nseindia.com/corporate/")
    before = {"BOSCHLTD": 147480500 / 5, "CHOICEIN": 223283812, "SBCL": 57604200, "KAPSTON": 30432183, "VGL": 51528678}[sym]      # the same filing's count of before
    factor = {"BOSCHLTD": 5 * 4, "CHOICEIN": 2, "SBCL": 3, "KAPSTON": 5, "VGL": 2.5}[sym]
    assert row.full == before * factor and shown / price == pytest.approx(before / 1e7, rel=0.003)          # what was shown rested on it
    assert SS.value(sym, price / 2, date(2026, 12, 27))[1] == "checking" and SS.value(sym, price, date(2027, 4, 1))[1] == "checking"


def test_the_second_list_of_27_december():
    day = date(2026, 12, 27)
    assert SS.ROWS["CKKRETAIL"].full == 96840000 + 96840000 // 5 and SS.ROWS["512014"].full == 103990000 + 103990000 // 10
    assert SS.value("CKKRETAIL", 45.15, day)[:2] == (524.68, "filing") and SS.value("512014", 226.35, day)[:2] == (2589.2, "filing")
    for sym, shown in (("MITTAL", {"price": 8.9, "marketCapCr": 395.16}), ("JOJO", {"price": 25.96, "marketCapCr": 716.0})):       # no count to stand on: no figure
        assert SS.on_quote(shown, sym, day)["marketCapCr"] is None and SS.value(sym, shown["price"], day) == (None, "checking", SS.CHECKING)


def test_the_page_builds_for_every_row(reliance_bundle):
    """Each row through the whole report: its own count, or nothing, and never the provider's value or multiples."""
    for sym, r in SS.ROWS.items():
        b = copy.deepcopy(reliance_bundle)
        b["symbol_row"] = {**(b.get("symbol_row") or {}), "symbol": sym}
        b["quote"] = {sym: {**b["quote"]["RELIANCE"], "current_price": r.price or 10.0}}
        b["symbol"] = sym
        s = build(b)
        cap, prof = s["summary"]["quote"]["marketCapCr"], s["summary"]["profile"]
        assert (cap, prof["marketCapSource"]) == ((round(r.price * r.full / 1e7, 2), "filing") if r.full else (None, "checking")), sym
        if not r.full:
            assert not set(SS.MULTIPLES) & set(s["ratios"]["latest"]), sym
