"""Task #786 (search plan Phase 5): a ratio or metric glossary term shows its formula worked through on two listed companies' stored figures.

Every company and figure here is made up. What must hold:
  * each example is dated (the year and its end date; the price day for price-based ones) and says where its figures come from;
  * the formula is the term's own (ROE on average equity, P/E on the last four quarters' EPS) and the arithmetic is right;
  * a missing figure means no example for that company (the next company of the fixed order is used), never an invented one;
  * companies come by the fixed rule: the order given, one per sector, at most two; a bank is skipped where its accounts have no such line;
  * no advice words anywhere in what the examples say;
  * the crawler page and the React page use the same words (the heading, and the answer the API sends);
  * the two queries work on a real database (the largest company of each sector, the basis the company page shows).
"""
import json
import os
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finlit import glossary_examples as gx, seo
from test_seo import BASE
from test_seo_company import visible

TSX = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "p1" / "gloss" / "GlossExamples.tsx")
ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|worst|good|bad|top pick|undervalued|overvalued|multibagger|cheap|expensive|"
                    r"should|strong|weak|healthy|attractive|recommend\w*)\b", re.I)
OK = re.compile(r"not a recommendation|not investment advice|shareholders'?|holding", re.I)


def fin(periods=("FY22", "FY23", "FY24", "FY25", "FY26", "FY27"), drop=(), **over):
    """Made-up yearly statements (₹ crore), newest last, and four quarters of EPS."""
    n = len(periods)
    ends = [f"20{p[2:]}-03-31" for p in periods]
    pl = {"revenue": [1000.0 + 100 * i for i in range(n)], "net_profit": [100.0 + 10 * i for i in range(n)], "operating_profit": [200.0 + 20 * i for i in range(n)],
          "profit_before_tax": [140.0 + 10 * i for i in range(n)], "finance_costs": [20.0] * n, "eps": [10.0 + i for i in range(n)], "diluted_shares_cr": [10.0] * n}
    bs = {"total_equity": [500.0 + 50 * i for i in range(n)], "borrowings": [250.0] * n, "cash": [50.0] * n, "current_assets": [400.0] * n,
          "current_liabilities": [200.0] * n, "inventories": [100.0] * n, "total_assets": [1200.0 + 100 * i for i in range(n)]}
    cf = {"operating": [150.0] * n, "capex": [-60.0] * n}
    for d in (pl, bs, cf):
        for k in list(d):
            if k in drop:
                del d[k]
            if k in over:
                d[k] = over[k]
    t = lambda rows: {"periods": list(periods), "periodEnds": ends, "rows": rows}   # noqa: E731
    return {"yearly": {"pl": t(pl), "bs": t(bs), "cf": t(cf)},
            "quarterly": {"pl": {"periods": ["Mar 2026", "Jun 2026", "Sep 2026", "Dec 2026"], "rows": {"eps": [4.0, 4.5, 5.0, 6.5]}}}}


def summ(price=400.0, bank=False, day="2026-12-17", mcap=4000.0):
    return {"quote": {"price": price, "asOf": day, "marketCapCr": mcap}, "name": "x", "isBank": bank, "priceAsOf": day}


def co(sym, name, sector, f=None, s=None, statement="consolidated"):
    return gx.Co(sym, name, sector, statement, s or summ(), f or fin())


A = co("ZZALPHA", "Alpha Made-up Industries", "Made-up Sector One")
BANK = co("ZZBANK", "Bravo Made-up Bank", "Made-up Lenders", s=summ(bank=True))
C = co("ZZCHARLIE", "Charlie Made-up Power", "Made-up Sector Two", statement="standalone")
D = co("ZZDELTA", "Delta Made-up Foods", "Made-up Sector Three")


def test_roe_is_worked_on_average_equity_and_dated():
    ex = gx.roe(A)
    # FY27: net profit 150, equity 750 at the end of FY27 and 700 at the end of FY26: average 725, ROE 150 / 725 = 20.7%
    assert ex["result"] == "20.7%" and ex["period"] == "FY27" and ex["periodEnd"] == "2027-03-31"
    assert ex["inputs"][0] == {"label": "Net profit, FY27 (year ended 31 Mar 2027)", "value": "₹150 crore"}
    assert "Average equity = (₹750 crore + ₹700 crore) ÷ 2 = ₹725 crore" in ex["working"]
    assert ex["source"] == "Alpha Made-up Industries' consolidated annual results as stored by FinLit." and ex["priceDay"] is None


def test_price_based_examples_name_the_price_day_and_the_quarters():
    ex = gx.pe(A)
    assert ex["inputs"][0]["label"] == "Share price on 17 Dec 2026" and ex["priceDay"] == "2026-12-17"
    assert ex["inputs"][1] == {"label": "EPS over the last four quarters (Mar 2026 to Dec 2026)", "value": "₹4.00 + ₹4.50 + ₹5.00 + ₹6.50 = ₹20.00"}
    assert ex["result"] == "20.00" and "the share price stored on 17 Dec 2026" in ex["source"]
    assert gx.pe(co("ZZL", "Loss Co", "S", s=summ(), f={**fin(), "quarterly": {"pl": {"periods": ["a", "b", "c", "d"], "rows": {"eps": [-1, -1, 1, 0.5]}}}})) is None  # a trailing loss: no P/E


def test_every_recipe_is_a_real_term_with_a_formula_and_gives_an_example():
    for tid, fn in gx.RECIPES.items():
        assert tid in seo.TERMS and seo.TERMS[tid].get("formula"), tid
        ex = fn(A)
        assert ex is not None, tid
        assert ex["inputs"] and ex["working"].endswith(".") and ex["result"] in ex["working"], tid
        assert re.search(r"FY\d\d", ex["sentence"] + ex["inputs"][0]["label"]) or ex["priceDay"], tid   # every example is dated


@pytest.mark.parametrize("missing,term", [("total_equity", "return-on-equity-roe"), ("current_assets", "current-ratio"), ("diluted_shares_cr", "earnings-per-share-eps"),
                                          ("operating", "free-cash-flow-fcf"), ("revenue", "operating-margin-opm"), ("cash", "net-debt")])
def test_a_missing_figure_gives_no_example_and_the_next_company_is_used(missing, term):
    gap = co("ZZGAP", "Gap Made-up Co", "Made-up Sector Zero", f=fin(drop=(missing,)))
    assert gx.RECIPES[term](gap) is None
    got = gx.pick([gap, A, C, D], term)
    assert [x["symbol"] for x in got] == ["ZZALPHA", "ZZCHARLIE"]


def test_a_figure_of_a_different_year_is_never_mixed_in():
    odd = fin()
    odd["yearly"]["bs"]["periods"] = ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]   # the balance sheet stops a year earlier
    assert gx.roe(co("ZZODD", "Odd Co", "S", f=odd)) is None and gx.current(co("ZZODD", "Odd Co", "S", f=odd)) is None


def test_the_fixed_rule_two_companies_one_per_sector_banks_only_where_they_apply():
    assert [x["symbol"] for x in gx.pick([BANK, A, C, D], "current-ratio")] == ["ZZALPHA", "ZZCHARLIE"]     # a bank has no current assets line
    assert [x["symbol"] for x in gx.pick([BANK, A, C, D], "return-on-equity-roe")] == ["ZZBANK", "ZZALPHA"]  # ROE applies to a bank
    same = co("ZZSAME", "Same Sector Co", "Made-up Sector One")
    assert [x["symbol"] for x in gx.pick([A, same, C], "return-on-assets-roa")] == ["ZZALPHA", "ZZCHARLIE"]
    assert gx.pick([A, C], "loan-spread") == [] and gx.pick([], "return-on-equity-roe") == []
    assert C.basis() == "standalone" and "standalone annual results" in gx.roe(C)["source"]
    assert gx.roe(C)["sentence"].startswith("Charlie Made-up Power's ROE")   # the possessive the company pages use


def test_negative_amounts_read_with_a_true_minus():
    rich = co("ZZCASH", "Cash Rich Co", "S", f=fin(borrowings=[0.0] * 6, cash=[900.0] * 6))
    ex = gx.net_debt(rich)
    assert ex["result"] == "−₹900 crore" and "more cash than borrowings" in ex["working"]


def test_no_advice_words_in_anything_the_examples_say():
    for tid in gx.RECIPES:
        ans = gx.answer([BANK, A, C, D], tid, "2026-12-18")
        text = OK.sub("", json.dumps(ans, ensure_ascii=False) + " " + visible(seo.term_examples(ans)[0]))
        assert not ADVICE.search(text), (tid, ADVICE.search(text))


def test_the_crawler_page_shows_the_examples_dated_with_their_source_and_links():
    tid = "return-on-equity-roe"
    r = seo.render_term(BASE, tid, gx.answer([A, C], tid, "2026-12-18"))
    own = visible(r.body.split('<nav aria-label="Main pages">')[0])
    assert "<h2>Example from listed companies</h2>" in r.body and "Worked out on 18 Dec 2026 from figures FinLit stores." in own
    assert gx.RULE in own and "Alpha Made-up Industries (ZZALPHA), Made-up Sector One" in own and "Net profit, FY27 (year ended 31 Mar 2027): ₹150 crore" in own
    assert 'href="/stocks/ZZALPHA"' in r.body and 'href="/stocks/ZZCHARLIE"' in r.body
    assert own.rstrip().endswith(seo.TERM_NOTE)   # the term's note still ends its own text (task #687)
    assert own.index(seo.TERM_EXAMPLE_NOTE) < own.index("Example from listed companies")   # after the made-up worked example


def test_no_examples_leaves_the_term_page_as_before():
    tid = "return-on-equity-roe"
    before = seo.render_term(BASE, tid)
    assert seo.render_term(BASE, tid, gx.answer([], tid, "2026-12-18")).body == before.body == seo.render_term(BASE, tid, None).body
    assert "Example from listed companies" not in before.body


def test_the_react_card_uses_the_same_heading_and_draws_the_api_answer():
    src = TSX.read_text()
    assert f'"{gx.TITLE}"' in src or "data.title" in src
    for words in ("Worked out on ", " from figures FinLit stores. ", "Working: ", " Source: "):
        assert words in src, words
    assert "/api/glossary/${encodeURIComponent(id)}/examples" in src
    listed = re.search(r"EXAMPLE_TERMS: ReadonlySet<string> = new Set\(\[(.*?)\]\)", src, re.S).group(1)
    assert set(re.findall(r'"([a-z0-9-]+)"', listed)) == set(gx.RECIPES)   # the page asks exactly for the terms that have a recipe


class _Boom:
    def acquire(self):
        raise ConnectionError("store down")


def _api(pool):
    app = FastAPI()
    app.include_router(gx.router)
    app.state.store = type("S", (), {"pool": pool})()
    return TestClient(app)


def test_api_unknown_term_is_404_and_a_failing_store_gives_no_examples(monkeypatch):
    monkeypatch.setattr(gx, "_held", {"until": 0.0, "cos": None, "asOf": None})
    c = _api(_Boom())
    assert c.get("/api/glossary/not-a-term-786/examples").status_code == 404
    r = c.get("/api/glossary/return-on-equity-roe/examples")
    assert r.status_code == 200 and r.json()["examples"] == [] and r.headers["cache-control"] == "public, max-age=300"
    r = c.get("/api/glossary/loan-spread/examples")   # a term without a formula to work: no example, never an error
    assert r.status_code == 200 and r.json()["examples"] == []


# ---------------------------------------------------------------------------------------------------------------- the queries, on a real database
SYMS = ["ZZ786A", "ZZ786B", "ZZ786C", "ZZ786D"]


@pytest.fixture
async def db():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")

    async def clean(conn):
        for t in ("snapshots", "scores", "companies"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1)", SYMS)  # nosec B608 - fixed table names

    async with st.pool.acquire() as conn:
        await clean(conn)
        # A and B share a made-up sector (A is larger); C is the only one of its sector and keeps standalone accounts; D has no stored report
        for sym, name, sector, cap, cons in (("ZZ786A", "Zz Made-up Alpha", "ZZ786 Sector P", 9e9, True), ("ZZ786B", "Zz Made-up Beta", "ZZ786 Sector P", 8e9, True),
                                             ("ZZ786C", "Zz Made-up Gamma", "ZZ786 Sector Q", 7e9, False), ("ZZ786D", "Zz Made-up Delta", "ZZ786 Sector R", 9.5e9, True)):
            await conn.execute("INSERT INTO companies (symbol, name, sector, has_consolidated) VALUES ($1, $2, $3, $4)", sym, name, sector, cons)
            for st_ in ("consolidated", "standalone"):
                await conn.execute("INSERT INTO scores (symbol, statement, model, market_cap, macro_sector) VALUES ($1, $2, 'v1', $3, $4)", sym, st_, cap, sector)
            if sym == "ZZ786D":
                continue
            for st_ in ("consolidated", "standalone"):
                full = {"meta": {"statement": st_}, "profile": {"name": name}, "quote": {"price": 400.0, "asOf": "2026-12-17", "marketCapCr": 4000.0},
                        "dataQuality": {"isBank": False, "priceAsOf": "2026-12-17"}, "sparkline": {"t": [1] * 50}}
                f = fin() if st_ == "consolidated" else fin(net_profit=[1.0] * 6)
                for sec, body in (("summary", full), ("financials", {"meta": {}, "unit": "Cr", **f}), ("ratios", {"latest": {}})):
                    await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, $2, $3, $4, 'e', now())",
                                       sym, st_, sec, json.dumps(body))
    try:
        yield st
    finally:
        async with st.pool.acquire() as conn:
            await clean(conn)
        await st.close()


async def test_the_queries_pick_the_largest_of_each_sector_on_the_basis_the_page_shows(db):
    cos = [c for c in await gx.read(db.pool) if c.symbol in SYMS]
    assert [c.symbol for c in cos] == ["ZZ786A", "ZZ786C"]      # B is not its sector's largest; D (the largest of all) has no stored report
    a, c = cos
    assert (a.statement, c.statement) == ("consolidated", "standalone") and a.name == "Zz Made-up Alpha" and a.sector == "ZZ786 Sector P"
    assert a.price == 400.0 and str(a.price_day) == "2026-12-17" and a.periods[-1] == "FY27" and a.row("pl", "net_profit") == 150.0
    assert c.row("pl", "net_profit") == 1.0                       # the standalone statements, as the company's page shows them
    ans = gx.answer(cos, "return-on-equity-roe", "2026-12-18")
    assert [x["symbol"] for x in ans["examples"]] == ["ZZ786A", "ZZ786C"]


async def test_the_term_page_its_markdown_copy_and_the_api_say_the_same_through_the_app(db, tmp_path, monkeypatch):
    import httpx
    from finlit.web import mount_frontend
    monkeypatch.setattr(gx, "_held", {"until": 0.0, "cos": None, "asOf": None})
    (tmp_path / "index.html").write_text((Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text())

    class S:
        public_site_url = BASE
    app = FastAPI()
    app.include_router(gx.router)
    app.state.settings, app.state.store = S(), db
    assert mount_frontend(app, tmp_path)
    seo._cache.clear()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        page = await c.get("/glossary/return-on-equity-roe", headers={"user-agent": "Mozilla/5.0 (compatible; bingbot/2.0)"})
        md = await c.get("/glossary/return-on-equity-roe.md")
        api = (await c.get("/api/glossary/return-on-equity-roe/examples")).json()
        plain = await c.get("/glossary/loan-spread")
    assert page.status_code == 200 and "<h2>Example from listed companies</h2>" in page.text
    first = api["examples"][0]   # D, the largest, has no stored report, so A then C
    assert first["symbol"] == "ZZ786A" and api["examples"][1]["symbol"] == "ZZ786C"
    for x in api["examples"]:
        assert x["working"] in visible(page.text) and x["working"] in md.text.replace("\\", "")
    assert "Example from listed companies" not in plain.text and plain.status_code == 200
