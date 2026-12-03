"""Task #502 (dev pack 44, Part C D1): GET /api/stocks/{symbol}/peers carries the six companies' screener figures and FinLit Prism scores, read at
request time from the same rows as the Screener and the company page's Prism badge. Prism follows the plan: Gold and administrators see every
company's; other plans only the showcase company's (the free example); a locked entry is present and null."""
import json
from datetime import datetime, timezone

import pytest

from finlit import peer_scores as ps

# ---------------------------------------------------------------------------------------------------------------- pure helpers (no database)


def test_the_company_comes_first_then_its_peers_once_each():
    body = {"meta": {"symbol": "reliance"}, "symbols": ["IOC", "BPCL", "IOC"], "items": [{"symbol": "BPCL"}, {"symbol": "HINDPETRO"}, "junk"]}
    assert ps.symbols_of(body) == ["RELIANCE", "IOC", "BPCL", "HINDPETRO"]
    assert ps.symbols_of({"meta": {}, "symbols": []}) == []


def test_prism_is_one_decimal_with_its_word_short_and_long_term_and_when_it_was_scored():
    at = datetime(2026, 12, 1, 19, 6, tzinfo=timezone.utc)
    card = {"st": {"score": 1.04, "rating": "NEUTRAL"}, "lt": {"score": -40.0, "rating": "BEARISH"}, "technicalBarDate": "2026-11-30"}
    e = ps.prism_entry({"symbol": "IOC", "final": 86.4321, "label": "STRONG", "status": "RATED", "generated_at": at, "card": json.dumps(card)})
    assert e == {"prism_final": 86.4, "prism_label": "STRONG", "prism_status": "RATED", "prism_st_score": 1.0, "prism_lt_score": -40.0,
                 "prism_tech_at": "2026-11-30", "scored_at": "2026-12-01T19:06:00+00:00"}
    none = ps.prism_entry({"symbol": "X", "final": None, "label": "NOT RATED", "status": "NOT RATED", "generated_at": None, "card": None})
    assert none["prism_final"] is None and none["scored_at"] is None and none["prism_st_score"] is None


class _Conn:
    def __init__(self, rows):
        self.rows, self.asked = rows, []

    async def fetch(self, sql, symbols):
        self.asked.append(list(symbols))
        return [r for r in self.rows if r["symbol"] in symbols]


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Store:
    """The two reads augment() makes: scores rows (figures) and prism_cards (Prism)."""

    def __init__(self, figures, prism):
        self.conn, self.prism, self.prism_asked = _Conn(figures), prism, []

        class _Pool:
            def acquire(_self):
                return _Acquire(self.conn)
        self.pool = _Pool()

    async def prism_cards(self, symbols):
        self.prism_asked.append(list(symbols))
        return [r for r in self.prism if r["symbol"] in symbols]


AT = datetime(2026, 12, 2, 0, 39, tzinfo=timezone.utc)
FIG = [{"symbol": s, "market_cap": mc, "pe": pe, "roe": roe, "sales_cagr": sg, "debt_to_equity": de, "return_1y": r1, "updated_at": AT}
       for s, mc, pe, roe, sg, de, r1 in (("RELIANCE", 1852740.0, 23.0, 8.9, 9.1, 0.4, 12.3), ("IOC", 200860.5, 4.3, 20.25, 11.6, 0.6, -11.9))]
PRISM = [{"symbol": "RELIANCE", "final": 57.31, "label": "AVERAGE", "status": "RATED", "generated_at": AT, "card": {"st": {"score": 23}, "technicalBarDate": "2026-11-30"}},
         {"symbol": "IOC", "final": 86.44, "label": "STRONG", "status": "RATED", "generated_at": datetime(2026, 12, 1, 10, 2, tzinfo=timezone.utc), "card": {}}]


def _body():
    return {"meta": {"symbol": "RELIANCE"}, "symbols": ["IOC", "BPCL"], "items": [{"symbol": "IOC", "name": "Indian Oil"}, {"symbol": "BPCL", "name": "BPCL"}]}


async def test_gold_gets_every_companys_figures_and_prism_with_the_newest_dates():
    st = _Store(FIG, PRISM)
    out = await ps.augment(st, _body(), gold=True, showcase=["RELIANCE"])
    assert list(out["figures"]) == ["RELIANCE", "IOC", "BPCL"] and out["figures"]["BPCL"] is None          # no screener row: present and empty
    assert out["figures"]["IOC"]["sales_cagr"] == 11.6 and out["figures"]["IOC"]["as_of"] == "2026-12-02"
    assert out["prism"]["IOC"]["prism_final"] == 86.4 and out["prism"]["RELIANCE"]["prism_final"] == 57.3 and out["prism"]["BPCL"] is None
    assert out["prismLocked"] is None and out["prismAsOf"] == AT.isoformat() and out["techAsOf"] == "2026-11-30"
    assert out["items"][0]["name"] == "Indian Oil"                                                         # the stored section is kept as it was
    assert st.prism_asked == [["RELIANCE", "IOC", "BPCL"]]


async def test_a_plan_without_prism_gets_the_figures_and_only_the_showcase_companys_prism():
    st = _Store(FIG, PRISM)
    out = await ps.augment(st, _body(), gold=False, showcase=["RELIANCE"])
    assert out["figures"]["IOC"]["pe"] == 4.3                                                               # the screener's figures are open to every plan
    assert out["prism"] == {"RELIANCE": out["prism"]["RELIANCE"], "IOC": None, "BPCL": None} and out["prism"]["RELIANCE"]["prism_final"] == 57.3
    assert out["prismLocked"] == "gold"
    assert st.prism_asked == [["RELIANCE"]]                                                                 # a locked company is never even read
    out2 = await ps.augment(_Store(FIG, PRISM), {"meta": {"symbol": "IOC"}, "symbols": ["BPCL"]}, gold=False, showcase=["RELIANCE"])
    assert out2["prism"] == {"IOC": None, "BPCL": None} and out2["prismAsOf"] is None


# ---------------------------------------------------------------------------------------------------------------- the endpoint (database)

from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401


@pytest.fixture
async def seeded(app):  # noqa: F811
    peers = json.loads((await app.state.store.get_section("RELIANCE", "consolidated", "peers"))[0])
    peer = peers["symbols"][0]
    async with app.state.store.pool.acquire() as c:
        for sym, final, label in (("RELIANCE", 57.31, "AVERAGE"), (peer, 86.44, "STRONG")):
            await c.execute("""INSERT INTO prism_reports (symbol, statement, id, report, model_version, final, label, status, card) VALUES ($1, 'consolidated', $2, '{}'::jsonb, 'v1', $3, $4, 'RATED', $5::jsonb)
                               ON CONFLICT (symbol, statement) DO UPDATE SET final = EXCLUDED.final, label = EXCLUDED.label, card = EXCLUDED.card""",
                            sym, (sym.lower() + "x" * 32)[:32], final, label, json.dumps({"st": {"score": 1, "rating": "NEUTRAL"}, "lt": {"score": -40, "rating": "BEARISH"}, "technicalBarDate": "2026-11-30"}))
    yield peer
    async with app.state.store.pool.acquire() as c:
        await c.execute("DELETE FROM prism_reports WHERE symbol = ANY($1::text[])", ["RELIANCE", peer])


async def test_the_peers_answer_carries_figures_and_prism_by_plan_and_is_never_kept(app, seeded):  # noqa: F811
    peer = seeded
    gold = await signed_in(app, "peers502g@example.com", plan="gold")
    r = await gold.get("/api/stocks/RELIANCE/peers")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store" and "Cookie" in r.headers["vary"]
    j = r.json()
    assert j["items"] and next(iter(j["figures"])) == "RELIANCE" and j["figures"]["RELIANCE"]["market_cap"] is not None
    assert j["prism"]["RELIANCE"]["prism_final"] == 57.3 and j["prism"][peer]["prism_final"] == 86.4 and j["prism"][peer]["prism_label"] == "STRONG"
    assert j["prism"][peer]["prism_st_score"] == 1.0 and j["prism"][peer]["prism_lt_score"] == -40.0 and j["techAsOf"] == "2026-11-30" and j["prismAsOf"]
    for who in (new_client(app), await signed_in(app, "peers502b@example.com", plan="basic")):
        k = (await who.get("/api/stocks/RELIANCE/peers")).json()
        assert k["prism"]["RELIANCE"]["prism_final"] == 57.3                       # the showcase company: open to everyone, as on its page
        assert k["prism"][peer] is None and k["prismLocked"] == "gold"            # a peer's Prism is Gold, present and null
        assert "86.4" not in json.dumps(k["prism"]) and k["figures"]["RELIANCE"] is not None
