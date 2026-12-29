"""Task #766 (18 Dec 2026): the team's comparison of the five deep reports found eight mistakes. Each is fixed where it starts (the fact builder,
the nightly figures, the page, the standard) and each has a check here that fails if it comes back, so the 227 reports still to be written
(plan A3) cannot repeat them:

1. a bank's interest earned labelled "interest plus other income"       -> measures named in the facts; the audit refuses the label
2. "Data as of 16 Dec" over figures of 17 Dec                           -> the page's date is the figures' date (api.stored_doc)
3. "41 listed banks" over a split of 19 + 12 + 9                         -> the facts' split adds up; the audit checks tables and words
4. P/E on mixed bases (M&M 22.2× vs 20.12×, TCS 18.0× vs 17.41×)        -> one basis, pe_ttm, in the facts, the night and the audit
5. net profit's basis not named                                          -> "attributable to shareholders" required by the audit
6. cement totals counting UltraTech twice through Grasim                -> one overlap list, used by the facts and the night; the audit
7. two Banks sections held live, unseen                                  -> GET /api/admin/learn/held and scripts/deep_report_live_check.py
8. charts and length                                                     -> decided in STANDARD.md (no test)
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from finlit.learn import figures, measures, pack, tree
from finlit.learn import api as learn_api
from test_auth import anon, make_admin, new_client  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "backend" / "scripts"
BANKS = "A-I-financial-services--banks"
CEMENT = "A-I-construction-materials--cement-cement-products"
PILOT = (BANKS, CEMENT, "A-I-information-technology--it-software", "A-I-healthcare--pharmaceuticals-biotechnology",
         "A-I-automobile-and-auto-components--automobiles")


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _report(doc_id):
    return json.loads((pack.DEEP / f"{doc_id}.json").read_text(encoding="utf-8"))


def _facts(doc_id):
    return json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text(encoding="utf-8"))


def _audit_with(tmp_path, doc_id, change):
    """The audit's errors for the report after `change(sections_by_key)`."""
    audit = _load("deep_report_audit")
    doc = _report(doc_id)
    change({s["key"]: s for s in doc["sections"]})
    p = tmp_path / "r.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return audit.run(p, ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json")[0]


# ------------------------------------------------------------------------------------------------ the shared pieces
def test_a_banks_revenue_is_its_interest_earned_and_total_income_is_its_own_line():
    m = measures.of("Banks")
    assert m["revenue"].startswith("interest earned") and "other income" in m["total_income"]
    assert "total income" in m["op_margin"] and measures.BASIS_NET_PROFIT in m["net_profit"] and "last four quarters" in m["pe"]
    assert measures.of("IT - Software")["revenue"].startswith("revenue from operations")
    assert measures.is_lender("Banks") and not measures.is_lender("Cement & Cement Products")


def test_one_overlap_list_leaves_the_holding_company_out_of_every_sum():
    rows = [{"symbol": "ULTRACEMCO", "market_cap": 355236, "pe": 50.0, "ttm_net_profit": 7000},
            {"symbol": "GRASIM", "market_cap": 211511, "pe": 40.0, "ttm_net_profit": 5000},
            {"symbol": "SHREECEM", "market_cap": 100000, "pe": 54.4, "ttm_net_profit": 1880}]
    assert [e["leave_out"] for e in measures.left_out(r["symbol"] for r in rows)] == ["GRASIM"]
    assert measures.left_out(["GRASIM", "SHREECEM"]) == []                # only when the company it holds is in the group too
    g = figures.group_of(rows)
    assert g["total_value_cr"] == 455236 and g["total_value_cr_gross"] == 666747 and g["left_out"] == ["GRASIM"]
    assert g["companies"] == 3                                               # counts and medians keep every company
    c = figures.companies_of(rows)
    assert c["GRASIM"]["share_of_value_pct"] is None and c["ULTRACEMCO"]["share_of_value_pct"] == 78.0
    assert c["ULTRACEMCO"]["pe_ttm"] == round(355236 / 7000, 2) and c["SHREECEM"]["pe_ttm"] == round(100000 / 1880, 2)


def test_the_pe_basis_is_market_value_over_four_quarters_attributable_profit():
    assert figures.ttm_of([1, 2, 3, 4, 5]) == 14 and figures.ttm_of("[1, 2, 3, 4]") == 10
    assert figures.ttm_of([1, 2, 3]) is None and figures.ttm_of([1, None, 3, 4]) is None and figures.ttm_of(None) is None
    assert figures.pe_ttm({"market_cap": 430161.49, "ttm_net_profit": 19385}) == 22.19       # M&M, the team's point 4
    assert figures.pe_ttm({"market_cap": 100, "ttm_net_profit": -5}) is None                  # a loss has no P/E
    assert figures.check_key("c:M&M:pe_ttm:1") and figures.check_key("a:median_pe_ttm:1") and figures.check_key("a:with_pe_ttm:0")


# ------------------------------------------------------------------------------------------------ the fact files
@pytest.mark.parametrize("doc_id", PILOT)
def test_every_fact_file_names_its_measures_and_agrees_with_the_nightly_formulas(doc_id):
    f = _facts(doc_id)
    assert f["measures"] == measures.of(f["industry"])
    grp, per = figures.group_of(f["companies"]), figures.companies_of(f["companies"])
    a = f["aggregate"]
    for k in ("total_value_cr", "top5_share_pct", "top10_share_pct", "median_pe_ttm", "with_pe_ttm", "rose_1y", "fell_1y"):
        assert a[k] == grp[k], k
    for c in f["companies"]:
        assert c["pe_ttm"] == per[c["symbol"]]["pe_ttm"] and c["share_of_value_pct"] == per[c["symbol"]]["share_of_value_pct"]
    split = a.get("split")
    if split:                                                               # point 3: the split always adds up
        assert sum(r["companies"] for r in split["rows"]) == a["companies"] == split["total"]
    assert all(abs(x["differs_pct"]) > 2 for x in a["pe_stored_differs"])


def test_the_banks_facts_carry_total_income_and_a_split_that_adds_up_to_41():
    f = _facts(BANKS)
    hdfc = next(r for r in f["results_top"] if r["symbol"] == "HDFCBANK")
    assert hdfc["revenue_text"][-1] == "95,132" and hdfc["total_income_text"][-1] == "1,29,359" and hdfc["other_income_text"][-1] == "34,227"
    rows = {r["label"]: r["companies"] for r in f["aggregate"]["split"]["rows"]}
    assert rows == {"Private Sector Bank": 19, "Public Sector Bank": 12, "Other Bank": 9, "Not classified": 1}   # NSE's basic industry; RBL Bank unplaced
    assert f["aggregate"]["quarter_sums"]["total_income_text"][-1] == "8,04,615"


def test_the_cement_facts_leave_grasim_india_cements_and_acc_out_of_the_sums():
    a = _facts(CEMENT)["aggregate"]
    assert {e["leave_out"] for e in a["overlap"]} == {"GRASIM", "INDIACEM", "ACC"}
    assert a["total_value_cr"] < a["total_value_cr_with_overlap"]
    assert set(a["quarter_sums"]["left_out"]) == {"GRASIM", "INDIACEM", "ACC"}


def test_the_split_is_nses_basic_industry_and_always_adds_up():
    facts = _load("deep_report_facts")
    cos = [{"symbol": "A", "basic_industry": "Private Sector Bank", "sector": "Financial Services", "market_cap": 300},
           {"symbol": "B", "basic_industry": "Public Sector Bank", "market_cap": 200},
           {"symbol": "C", "basic_industry": "Private Sector Bank", "market_cap": 50},
           {"symbol": "D", "basic_industry": None, "sector": "Private Sector Bank", "market_cap": 10}]    # the screener's label is not used
    s = facts.split_of(cos, "Banks")
    assert [(r["label"], r["companies"]) for r in s["rows"]] == [("Private Sector Bank", 2), ("Public Sector Bank", 1), ("Not classified", 1)]
    assert sum(r["companies"] for r in s["rows"]) == s["total"] == 4
    assert facts.split_of([dict(c, basic_industry="Cement & Cement Products") for c in cos], "Cement & Cement Products") is None


# ------------------------------------------------------------------------------------------------ the reports and the audit
@pytest.mark.parametrize("doc_id", PILOT)
def test_no_deep_report_reads_the_stored_pe(doc_id):
    for s in _report(doc_id)["sections"]:
        for key, _ in figures.marks((s.get("lead") or "") + (s.get("body_html") or "")):
            p = key.split(":")
            assert not (p[0] == "c" and p[2] == "pe") and not key.startswith("a:median_pe:"), (s["key"], key)


def test_the_audit_refuses_total_income_words_on_a_banks_interest_earned(tmp_path):
    def change(s):
        s["money"]["body_html"] += "<p>HDFC Bank's revenue (interest plus other income) was ₹95,132 Cr in Jul–Sep 2026.</p>"
    assert any("interest earned" in e and "money" in e for e in _audit_with(tmp_path, BANKS, change))

    def change2(s):
        s["meth"]["body_html"] = s["meth"]["body_html"].replace("interest earned", "interest")
    assert any(e.startswith("meth:") and "interest earned" in e for e in _audit_with(tmp_path, BANKS, change2))


def test_the_audit_refuses_a_split_that_does_not_add_up(tmp_path):
    def change(s):
        s["overview"]["body_html"] += ("<p>Private sector banks (19 listed), public sector banks (12 listed) and other banks (9 listed).</p>"
                                       '<div class="kd-tw"><table class="kd-t"><thead><tr><th>Group</th><th>Listed</th></tr></thead><tbody>'
                                       "<tr><td>Private sector banks</td><td>19</td></tr><tr><td>Public sector banks</td><td>12</td></tr>"
                                       "<tr><td>Other banks</td><td>9</td></tr></tbody></table></div>")
    errors = _audit_with(tmp_path, BANKS, change)          # the team's table: NSE's counts, but the bank NSE has not placed left out
    assert any("adds up to 40" in e for e in errors) and any("leaves out the row 'Not classified'" in e for e in errors)

    def wrong(s):
        s["overview"]["body_html"] = s["overview"]["body_html"].replace('<td>Private sector banks</td><td class="kd-r">19</td>',
                                                                        '<td>Private sector banks</td><td class="kd-r">20</td>')
    assert any("'Private Sector Bank' written '20'" in e for e in _audit_with(tmp_path, BANKS, wrong))


def test_the_audit_refuses_a_pe_on_another_basis(tmp_path):
    def change(s):     # the screener's stored P/E for Union Bank Of India (7.14), not the report's basis (6.9)
        s["val"]["body_html"] += '<p><a class="kd-lk2" href="/stocks/UNIONBANK">Union Bank Of India</a> trades at a P/E of 7.1×.</p>'
        s["cos"]["body_html"] += "<h3>99. Union Bank Of India</h3><p>It trades at 7.1× earnings.</p>"
    errors = _audit_with(tmp_path, BANKS, change)
    assert any(e.startswith("val: P/E") for e in errors) and any(e.startswith("cos: P/E") for e in errors)

    def marks(s):
        s["val"]["body_html"] += '<p>P/E <span class="lv" data-lv="c:HDFCBANK:pe:1">16.8</span>×.</p>'
    assert any("reads the stored P/E" in e for e in _audit_with(tmp_path, BANKS, marks))

    def meth(s):
        s["meth"]["body_html"] = s["meth"]["body_html"].replace("last four quarters", "trailing year")
    assert any(e.startswith("meth:") and "P/E" in e for e in _audit_with(tmp_path, BANKS, meth))


def test_the_audit_requires_the_net_profit_basis(tmp_path):
    def change(s):
        for k in ("key", "meth"):
            s[k]["body_html"] = s[k]["body_html"].replace("attributable to shareholders", "")
    errors = _audit_with(tmp_path, BANKS, change)
    assert any(e.startswith("meth:") and "net profit" in e for e in errors) and any(e.startswith("key:") and "first profit" in e for e in errors)


def test_the_audit_refuses_a_double_counted_total(tmp_path):
    gross = _facts(CEMENT)["aggregate"]["total_value_text_with_overlap"]

    def change(s):
        s["overview"]["body_html"] += f"<p>The industry is worth ₹{gross} Cr together.</p>"
        s["meth"]["body_html"] = s["meth"]["body_html"].replace("Grasim", "G.")
    errors = _audit_with(tmp_path, CEMENT, change)
    assert any("counts a company twice" in e for e in errors) and any(e.startswith("meth:") and "Grasim" in e for e in errors)


def test_the_audit_refuses_another_date_and_a_nested_mark(tmp_path):
    def change(s):
        s["val"]["body_html"] += '<p>It was the highest (prices of 16 Dec 2026). <span class="lv" data-lv="d">16 Dec 2026</span></p>'
        s["peer"]["body_html"] += '<p><span class="lv" data-lv="c:HDFCBANK:pb:2"><span class="lv" data-lv="c:HDFCBANK:pb:2">2.23</span></span></p>'
    errors = _audit_with(tmp_path, BANKS, change)
    assert any("prices of 16 Dec 2026" in e for e in errors) and any("date mark" in e for e in errors)
    assert any("inside another mark" in e for e in errors)


def test_the_converter_will_not_mark_a_marked_report_twice(tmp_path):
    live = _load("deep_report_live")
    rep = _report(BANKS)
    assert 'class="lv"' not in json.dumps(live.unmark_report(json.loads(json.dumps(rep))))
    assert live.unmark('<b>₹<span class="lv" data-lv="a:total_value_cr:0g">61,61,308</span></b>') == "<b>₹61,61,308</b>"
    p = tmp_path / "r.json"
    p.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    import subprocess
    import sys
    r = subprocess.run([sys.executable, str(SCRIPTS / "deep_report_live.py"), str(p), "--facts",  # nosec B603 - the repo's own script
                        str(ROOT / "docs" / "learn-deep" / "facts" / f"{BANKS}.json")], capture_output=True, text=True)
    assert r.returncode != 0 and "already marked" in (r.stderr + r.stdout)


# ------------------------------------------------------------------------------------------------ point 7: held sections are seen
def test_the_live_check_names_a_section_the_page_does_not_send():
    check = _load("deep_report_live_check")
    keys = [s["key"] for s in _report(BANKS)["sections"]]
    whole = {"eb": "Industry · Deep report", "sections": [{"key": k} for k in keys]}
    assert check.compare(BANKS, whole) == []
    held = {"eb": "Industry · Deep report", "sections": [{"key": k} for k in keys if k not in ("drivers", "faq")]}
    got = check.compare(BANKS, held)
    assert len(got) == 2 and "'drivers'" in got[0] and "'faq'" in got[1]


@pg
async def test_the_admin_sees_every_held_section_with_its_reason(app, anon):  # noqa: F811
    import time
    from finlit.auth import crypto
    await _seed(app.state.store)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE doc_section SET held = true WHERE doc_id = $1 AND view = 'full' AND section_key IN ('drivers', 'faq') AND is_current", BANKS)
        await conn.execute("INSERT INTO check_result (doc_id, view, section_key, level, rule, detail) VALUES ($1, 'full', 'faq', 'error', 'calls', 'x')", BANKS)
    try:
        assert (await anon.get("/api/admin/learn/held")).status_code in (401, 403)
        a = await make_admin(app, "held766@example.com")
        secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
        assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
        r = await a.get("/api/admin/learn/held")
        assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
        body = r.json()
        faq = next(h for h in body["held"] if h["docId"] == BANKS and h["key"] == "faq")
        assert faq["reasons"][0]["rule"] == "calls"
        banks = next(x for x in body["deep"] if x["docId"] == BANKS)
        assert banks["fileSections"] == 17 and banks["sent"] == 15 and banks["held"] == ["drivers", "faq"] and banks["missing"] == []
        # signed out, the page sends the 15 (as the team saw it live); the live check names the two
        slug = tree.by_id()[BANKS]["slug"]
        page = (await anon.get("/api/learn/doc", params={"path": slug, "view": "full"})).json()
        assert len(_load("deep_report_live_check").compare(BANKS, page)) == 2
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE doc_section SET held = false WHERE doc_id = $1 AND view = 'full' AND is_current", BANKS)
            await conn.execute("DELETE FROM check_result WHERE doc_id = $1 AND rule = 'calls'", BANKS)


# ------------------------------------------------------------------------------------------------ point 2: one date
@pg
async def test_the_page_date_is_the_date_of_the_figures_it_shows(app):  # noqa: F811
    st = app.state.store
    await _seed(st)
    slug = tree.by_id()[BANKS]["slug"]
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_figures")
        doc = await learn_api.stored_doc(conn, BANKS, "full")
        assert doc["figures_as_of"] == doc["as_of"]                         # no night's figures yet: the written date
        figs = {"as_of": "2026-12-19", "group": {}, "companies": {}}
        await figures.store(conn, BANKS, "Banks", figs)
        doc = await learn_api.stored_doc(conn, BANKS, "full")
        assert doc["figures_as_of"] == "2026-12-19"
    async with new_client(app) as out:
        r = await out.get("/api/learn/doc", params={"path": slug, "view": "full"})
        assert r.status_code == 200 and r.json()["as_of"] == "2026-12-19"
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_figures")


# ------------------------------------------------------------------------------------------------ the comparison's top-10 list (STANDARD.md)
def test_the_fact_builder_never_guesses_kpis_and_the_audit_warns_where_the_standard_asks_for_more(monkeypatch):
    facts = _load("deep_report_facts")
    assert "no KPI list" in facts.kpis_of("https://example.invalid", "Textiles")["status"]

    def refused(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", refused)
    assert facts.kpis_of("https://example.invalid", "Banks")["status"].startswith("not available")
    audit = _load("deep_report_audit")
    doc, f = _report(BANKS), _facts(BANKS)
    held = dict(f, kpis={"companies": [{"symbol": "HDFCBANK", "values": {"casa": 1}}]})
    # the Banks report carries its KPI table since standard 2 (A12b, 22 Dec 2026): no warning; the same report without that table warns
    assert not any("KPI table" in w for w in audit.depth_warnings(doc, held))
    no_table = dict(doc, sections=[dict(s, body_html=re.sub(r"<caption>[^<]*(?:KPI|operating figures)[^<]*</caption>", "<caption>Table</caption>",
                                                            s.get("body_html") or "", flags=re.I)) for s in doc["sections"]])
    assert any("KPI table" in w for w in audit.depth_warnings(no_table, held))
    # task #777: the Banks report now names every bank worth ₹10,000 Cr or more; the warning still fires for a report that leaves some out
    bare = dict(doc, sections=[dict(s, body_html=re.sub(r'href="/stocks/[^"]+"', 'href="/x"', s.get("body_html") or "")) for s in doc["sections"]])
    assert not any("₹10,000 Cr" in w for w in audit.depth_warnings(doc, f))
    assert any("₹10,000 Cr" in w for w in audit.depth_warnings(bare, f))
    assert not any("KPI table" in w for w in audit.depth_warnings(doc, dict(f, kpis={"status": "not available"})))


def test_a_listing_that_no_longer_trades_is_not_a_company_of_its_group():
    """A3 (18 Dec 2026): a listing left after a merger (ICICI Securities, Inox Wind Energy, J.B. Chemicals, Piramal Enterprises, ...) carries a
    stale value and P/E: measures.GONE leaves it out of the group altogether, counts, medians and sums, in the nightly figures too."""
    from finlit.learn import figures
    gone = {e["symbol"] for e in measures.GONE}
    assert {"ISEC", "IWEL", "JBCHEPHARM", "PEL"} <= gone and all(e["why"] and "http" in e["source"] for e in measures.GONE)
    assert not gone & {e["leave_out"] for e in measures.OVERLAP}            # one rule per symbol
    rows = [{"symbol": "ANGELONE", "market_cap": 20000, "pe": 20.0, "ttm_net_profit": 1000},
            {"symbol": "ISEC", "market_cap": 30000, "pe": 15.0, "ttm_net_profit": 2000},
            {"symbol": "CDSL", "market_cap": 30000, "pe": 60.0, "ttm_net_profit": 500}]
    g = figures.group_of(rows)
    assert g["companies"] == 2 and g["total_value_cr"] == 50000 and g["median_pe_ttm"] == 40.0
    assert "ISEC" not in figures.companies_of(measures.once(rows))


def test_the_waaree_subsidiaries_are_inside_waaree_energies():
    left = {e["leave_out"] for e in measures.left_out(["WAAREEENER", "WAAREERTL", "WAAREEINDO", "ABB"])}
    assert left == {"WAAREERTL", "WAAREEINDO"}
