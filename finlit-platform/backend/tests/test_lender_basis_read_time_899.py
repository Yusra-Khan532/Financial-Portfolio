"""22 Dec 2026 (for #899, the coordinator: A3-odd's lender sample still on the old basis, generatedAt 13-19 Dec; about 571 lenders at 30-100
rebuilds an hour take days): a lender's report stored before #1845 is served with its operating profit after interest, restated from its own stored
figures (normalize/lender_basis.py), until the nightly rebuild replaces it. Figures: the five companies' stored P&L as served on 22 Dec 2026
(tests/fixtures/lender_basis_899.json, /api/batch/stocks/financials)."""
import json
from pathlib import Path

import pytest
from test_integration import store  # noqa: F401

from finlit import snapshot
from finlit.normalize import lender_basis as lb
from finlit.screener import compute as screener_compute

DATA = json.loads((Path(__file__).parent / "fixtures" / "lender_basis_899.json").read_text())
# FY26 operating margin after interest, FinLit's own (operating profit over total income): what a rebuilt report shows
AFTER = {"SHRIRAMFIN": 28.92, "CHOLAFIN": 21.53, "RECLTD": 34.83, "LICHSGFIN": 25.02, "BAJAJHFL": 30.29}


def _fin(sym):
    d = DATA[sym]
    return {"meta": {"symbol": sym, "statement": d["statement"], "generatedAt": d["generatedAt"], "version": 6}, "unit": "Cr",
            "yearly": {"pl": {**d["yearly"], "period": "yearly"}}, "quarterly": {"pl": {**d["quarterly"], "period": "quarterly"}}}


def _summary(sym, lender=True, op=None):
    meta = {"symbol": sym, "generatedAt": DATA[sym]["generatedAt"], "version": 6, **({"lenderOp": op} if op is not None else {})}
    return {"meta": meta, "iqInputs": {"lender": lender, "metrics": {"opm": 73.0}},
            "keyMetrics": [{"key": "pe", "value": 12.0}, {"key": "operating_margin", "value": 72.39, "unit": "%"}]}


def test_the_constant_is_the_snapshots():
    assert lb.LENDER_OP == snapshot.LENDER_OP


@pytest.mark.parametrize("sym", sorted(AFTER))
def test_each_of_the_five_is_restated_after_interest(sym):
    fin = _fin(sym)
    before = lb._opm(fin)
    assert before is not None and before > 60                                     # the old basis: 67-96% of total income before interest
    new, changed = lb.restate_financials(fin)
    assert changed and new is not fin and fin["yearly"]["pl"]["rows"]["operating_profit"] == DATA[sym]["yearly"]["rows"]["operating_profit"]   # input unchanged
    rows, old = new["yearly"]["pl"]["rows"], DATA[sym]["yearly"]["rows"]
    for i, (o, f) in enumerate(zip(old["operating_profit"], old["finance_costs"])):
        assert rows["operating_profit"][i] == (round(o - f, 2) if o is not None and f else o)     # operating profit minus finance costs
    assert lb._opm(new) == AFTER[sym]
    assert new["yearly"]["pl"]["lenderBasis"]["restated"] and "after interest" in new["yearly"]["pl"]["lenderBasis"]["note"]
    assert new["quarterly"]["pl"]["lenderBasis"]["restated"] == DATA[sym]["quarterly"]["periods"]
    again, more = lb.restate_financials(new)
    assert not more and again is new                                              # a restated period no longer matches the old formula


def test_a_bank_period_or_one_already_after_interest_is_never_touched():
    fin = _fin("SHRIRAMFIN")
    new, _ = lb.restate_financials(fin)
    t, done = lb.restate_table(new["yearly"]["pl"])
    assert done == []
    bank = {"periods": ["FY26"], "rows": {"revenue": [None], "total_income": [100.0], "expenses": [None], "operating_profit": [40.0],
                                          "finance_costs": [50.0], "depreciation": [1.0]}}          # income - expenditure excluding provisions
    assert lb.restate_table(bank) == (bank, [])
    bank2 = {"periods": ["FY26"], "rows": {"revenue": [100.0], "expenses": [70.0], "operating_profit": [40.0], "finance_costs": [50.0], "depreciation": [1.0]}}
    assert lb.restate_table(bank2)[1] == []                                       # 40 is not 100 - (70 - 50 - 1) = 81: not the old formula


def test_only_a_lender_built_before_1845_is_stale():
    assert lb.stale(_summary("CHOLAFIN")) and lb.stale(_summary("CHOLAFIN", op=0))
    assert not lb.stale(_summary("CHOLAFIN", op=1)) and not lb.stale(_summary("CHOLAFIN", lender=False)) and not lb.stale(None)


def test_ratios_and_summary_drop_the_providers_margin_and_take_finlits_own():
    fin = _fin("RECLTD")
    ratios = {"meta": {}, "notes": [], "latest": {"operating_margin": {"value": 92.7, "rule": "finedge"}, "opm": {"value": 95.6, "rule": "fallback"},
                                                   "roe": {"value": 20.0}},
              "history": {"periods": ["FY25", "FY26"], "rows": {"operating_margin": [91.0, 92.7], "roe": [19.0, 20.0]}}}
    new, changed = lb.restate_ratios(ratios, lb.restate_financials(fin)[0])
    assert changed and "operating_margin" not in new["latest"] and new["latest"]["opm"]["value"] == AFTER["RECLTD"]
    assert new["latest"]["opm"]["rule"] == "lender-restated" and "operating_margin" not in new["history"]["rows"] and new["history"]["rows"]["roe"] == [19.0, 20.0]
    assert lb.RATIO_NOTE in new["notes"] and ratios["latest"]["operating_margin"]["value"] == 92.7          # the stored one untouched
    s, ch = lb.restate_summary(_summary("RECLTD"), fin)
    assert ch and [m["key"] for m in s["keyMetrics"]] == ["pe"] and s["iqInputs"]["metrics"]["opm"] == 73.0   # the score's inputs: as stored
    assert lb.restate_summary(_summary("RECLTD", op=1), fin) == (_summary("RECLTD", op=1), False)


def test_served_bytes_change_only_for_a_stale_lender_and_the_etag_says_so():
    from finlit import jsonx
    fin = _fin("LICHSGFIN")
    body = jsonx.dumps(fin)
    out, tag = lb.restate_body("financials", body, '"abc"', _summary("LICHSGFIN"))
    assert tag.startswith('"abc-l') and jsonx.loads(out)["yearly"]["pl"]["lenderBasis"]["restated"]
    assert lb.restate_body("financials", body, '"abc"', _summary("LICHSGFIN", op=1)) == (body, '"abc"')
    assert lb.restate_body("price", body, '"abc"', _summary("LICHSGFIN")) == (body, '"abc"')


def test_the_screener_works_out_the_lender_on_the_restated_figures():
    fin = _fin("SHRIRAMFIN")
    secs = {"summary": _summary("SHRIRAMFIN"), "financials": fin,
            "ratios": {"latest": {"operating_margin": {"value": 72.39}, "opm": {"value": 73.58}}, "history": {"rows": {}}}}
    restated = lb.restate_sections(secs)
    assert restated["ratios"]["latest"]["opm"]["value"] == AFTER["SHRIRAMFIN"] and "operating_margin" not in restated["ratios"]["latest"]
    m = screener_compute.compute(secs)
    assert m.get("operating_margin") == AFTER["SHRIRAMFIN"]                       # the screener's figure is after interest too
    assert secs["ratios"]["latest"]["opm"]["value"] == 73.58                      # its input is not changed in place


@pytest.mark.integration
async def test_the_store_serves_a_stored_lender_restated_and_leaves_the_stored_row(store):  # noqa: F811
    from finlit import jsonx
    sym = "LBTEST"
    fin, summ = _fin("SHRIRAMFIN"), _summary("SHRIRAMFIN")
    ratios = {"meta": {}, "notes": [], "latest": {"operating_margin": {"value": 72.39}, "opm": {"value": 73.58}}, "history": {"rows": {}}}
    async with store.pool.acquire() as conn:
        for section, body in (("summary", summ), ("financials", fin), ("ratios", ratios)):
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, $4, now()) "
                               "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body, etag = EXCLUDED.etag",
                               sym, section, json.dumps(body), f'"{section}1"')
    await store.redis.delete(f"stock:{sym}:consolidated")
    try:
        got = await store.get_section(sym, "consolidated", "financials")
        assert got[1].startswith('"financials1-') and "-l" in got[1]
        assert jsonx.loads(got[0])["yearly"]["pl"]["rows"]["operating_profit"][-1] == 13939.39       # 35,460.41 - 21,521.02
        r = jsonx.loads((await store.get_section(sym, "consolidated", "ratios"))[0])
        assert "operating_margin" not in r["latest"] and r["latest"]["opm"]["value"] == AFTER["SHRIRAMFIN"]
        s = jsonx.loads((await store.get_section(sym, "consolidated", "summary"))[0])
        assert [m["key"] for m in s["keyMetrics"]] == ["pe"]
        async with store.pool.acquire() as conn:
            stored = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = $1 AND section = 'financials'", sym))
        assert stored["yearly"]["pl"]["rows"]["operating_profit"][-1] == 35460.41                     # the stored row is left as it is
        async with store.pool.acquire() as conn:                                                     # rebuilt on the new basis: served as stored
            await conn.execute("UPDATE snapshots SET body = $2, etag = '\"summary2\"' WHERE symbol = $1 AND section = 'summary'",
                               sym, json.dumps(_summary("SHRIRAMFIN", op=1)))
        await store.redis.delete(f"stock:{sym}:consolidated")
        got = await store.get_section(sym, "consolidated", "financials")
        assert got[1] == '"financials1"' and jsonx.loads(got[0])["yearly"]["pl"]["rows"]["operating_profit"][-1] == 35460.41
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1", sym)
        await store.redis.delete(f"stock:{sym}:consolidated")


def test_the_lender_flags_batch_readers_get_are_the_sites_own():
    """22 Dec 2026: /api/batch/stocks/financials's "lenders" (Store.lender_flags): the summary's iqInputs.lender, and whether the figures are restated."""
    import asyncio
    from finlit import jsonx
    from finlit.store import Store
    summaries = {"OLD": _summary("SHRIRAMFIN"), "NEW": _summary("SHRIRAMFIN", op=1), "CO": _summary("SHRIRAMFIN", lender=False)}

    class Fake:
        async def _section_stored(self, symbol, statement, section):
            s = summaries.get(symbol)
            return (jsonx.dumps(s), f'"{symbol}"') if s and section == "summary" else None

    f = Fake()
    assert asyncio.run(Store.lender_flags(f, "OLD", "consolidated")) == (True, True)       # a lender built before #1845: restated on read
    assert asyncio.run(Store.lender_flags(f, "NEW", "consolidated")) == (True, False)
    assert asyncio.run(Store.lender_flags(f, "CO", "consolidated")) == (False, False)
    assert asyncio.run(Store.lender_flags(f, "NONE", "consolidated")) == (None, False)     # no stored summary: no flag, never a guess
