"""Task #802 (FinLit AI plan C1, 18 Dec 2026): nightly facts from the database for every Learn doc with a Full report; a doc whose written figures
moved is flagged (doc_facts, GET /api/admin/learn/facts). Also task #789 point 3: the quarter's sums on two bases, as reported and from continuing
operations, with each one-off named (Tata Motors PV's Jul-Sep 2025 profit of Rs 76,170 Cr held a Rs 82,616 Cr demerger gain)."""

import json

import pytest

from finlit.learn import groups, nightfacts, tree
from test_auth import anon, make_admin  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
BANKS = "A-I-financial-services--banks"
Q = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


# (22 Dec 2026: the net profit varies from quarter to quarter in the bodies below, so identical quarters are not taken as copies of the first by
# the run rule, normalize/duplicates.RUN_MIN; the revenue sums the test reads are unchanged)
def _q(rev, np_, cont=None, disc=None):
    rows = {"revenue": rev, "net_profit": np_, "tax": [1.0] * len(rev)}   # a line more, as every full report holds (a table with revenue and net profit alone is the second source's, whose figure is total income: task #944)
    if cont:
        rows["net_profit_continuing"] = cont
    if disc:
        rows["discontinued_profit"] = disc
    return {"periods": Q, "rows": rows}


def test_the_quarter_sums_are_given_as_reported_and_from_continuing_operations():
    tmpv = nightfacts.results_of("TMPV", _q([72349, 70108, 105447, 95799, 96920], [76170, -3486, 5783, 775, -5531],
                                            [-6446, -3486, 5783, 775, -5531], [82616, 0, 0, 0, 0]))
    mm = nightfacts.results_of("M&M", json.dumps(_q([30000] * 5, [3673, 4675, 4668, 5455, 4588])))
    s = nightfacts.quarter_sums([tmpv, mm], [])
    assert s["net_profit"][0] == 79843 and s["net_profit_continuing"][0] == -2773
    assert s["one_offs"] == [{"symbol": "TMPV", "quarter": "Sep 2025", "reported": 76170, "continuing": -6446}]
    assert nightfacts.quarter_sums([tmpv, mm], ["TMPV"])["companies"] == 1        # a company inside another's results is left out
    assert nightfacts.results_of("X", {"periods": Q[:3], "rows": {}}) is None
    rel = nightfacts.results_of("RELINFRA", {"periods": Q, "rows": {"revenue": [5000] * 5, "net_profit": [1911.19, 11.12, 918.07, 371.78, 233.93],
                                                                    "exceptional_items": [1508.95, 20.0, -496.1, 140.56, -16.49]}})
    got = nightfacts.quarter_sums([rel], [])["exceptional"]
    assert [(x["quarter"], x["exceptional"]) for x in got] == [("Sep 2025", 1508.95), ("Dec 2025", 20.0), ("Mar 2026", -496.1), ("Jun 2026", 140.56)]


def test_the_split_uses_the_first_level_down_with_two_labels_and_adds_up():
    g = groups.of({"level": "industry", "industry": "Banks", "name": "Banks"})
    rows = [{"symbol": s} for s in ("A", "B", "C", "D")]
    cls = {"A": {"basic_industry": "Private Sector Bank"}, "B": {"basic_industry": "Public Sector Bank"}, "C": {"basic_industry": "Private Sector Bank"}}
    sp = nightfacts.split_of(rows, g, cls)
    assert sp == {"by": "basic_industry", "total": 4, "rows": {"Private Sector Bank": 2, "Not classified": 1, "Public Sector Bank": 1}}
    assert sum(sp["rows"].values()) == 4


def test_only_figures_written_in_words_flag_a_doc():
    fp = {"companies": 41, "latest": {"HDFCBANK": ["Sep 2026", 95131.6, 20700.0]},
          "sums": {"quarter": "Sep 2026", "companies": 24, "revenue": 627938.3, "net_profit": 122534.4, "net_profit_continuing": 122534.4},
          "split": {"Private Sector Bank": 19}}
    assert nightfacts.moved(None, fp) == [] and nightfacts.moved(fp, fp) == []
    tiny = json.loads(json.dumps(fp))
    tiny["sums"]["revenue"] = 627940.0                                                   # a rupee restated: not a rewrite
    assert nightfacts.moved(fp, tiny) == []
    nxt = json.loads(json.dumps(fp))
    nxt["latest"]["HDFCBANK"] = ["Dec 2026", 99000.0, 21000.0]
    nxt["sums"].update(quarter="Dec 2026", revenue=650000.0)
    got = nightfacts.moved(fp, nxt)
    assert any("new quarter" in m and "HDFCBANK" in m for m in got) and any("quarter's sums" in m for m in got)
    assert nightfacts.digest(fp) == nightfacts.digest(json.loads(json.dumps(fp))) != nightfacts.digest(nxt)


@pg
async def test_the_night_keeps_every_docs_facts_and_flags_the_one_whose_results_moved(app, anon):  # noqa: F811
    import time
    from finlit.auth import crypto
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_facts")
        await conn.execute("DELETE FROM company_classification WHERE industry = 'Banks'")
        for sym, cap in (("HDFCBANK", 1400000), ("SBIN", 1000000)):
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
            await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                                  VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', $2, 'test', 1)
                                  ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry""",
                               sym, "Private Sector Bank" if sym == "HDFCBANK" else "Public Sector Bank")
            await conn.execute("""INSERT INTO scores (symbol, statement, model, name, market_cap, pe, metrics, updated_at)
                                  VALUES ($1, 'consolidated', 'v1', $1, $2, 15, '{}'::jsonb, '2026-12-18 10:00+00')
                                  ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap, updated_at = EXCLUDED.updated_at""", sym, cap)
            await conn.execute("""INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'financials', $2, 'e802', now())
                                  ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body, etag = EXCLUDED.etag""",
                               sym, json.dumps({"quarterly": {"pl": _q([100.0] * 5, [10.0, 11.0, 12.0, 13.0, 14.0])}}))
    d = tree.by_id()[BANKS]
    first = await nightfacts.run(st.pool, [d])
    assert first["built"] == 1 and first["moved"] == 0                                  # the first night keeps the fingerprint, flags nothing
    async with st.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT facts, moved_at FROM doc_facts WHERE doc_id = $1", BANKS)
        f = json.loads(row["facts"])
        assert row["moved_at"] is None and f["aggregate"]["companies"] == 2 and f["split"]["rows"] == {"Private Sector Bank": 1, "Public Sector Bank": 1}
        assert f["quarter_sums"]["revenue"][-1] == 200.0
        await conn.execute("UPDATE snapshots SET body = $1 WHERE symbol = 'SBIN' AND etag = 'e802'",
                           json.dumps({"quarterly": {"pl": {"periods": Q[1:] + ["Dec 2026"], "rows": {"revenue": [100.0] * 5, "net_profit": [10.0, 11.0, 12.0, 13.0, 14.0], "tax": [1.0] * 5}}}}))
    second = await nightfacts.run(st.pool, [d])
    assert second["moved"] == 1
    try:
        assert (await anon.get("/api/admin/learn/facts")).status_code in (401, 403)
        a = await make_admin(app, "facts802@example.com")
        secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
        assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
        body = (await a.get("/api/admin/learn/facts")).json()
        item = next(x for x in body["items"] if x["docId"] == BANKS)
        assert item["movedAt"] and any("SBIN" in m for m in item["moved"])
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM snapshots WHERE etag = 'e802'")
            await conn.execute("DELETE FROM doc_facts")
