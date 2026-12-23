"""Task #890 (FinLit AI A14, step e): a deep report's Quick view (about 10 minutes) and Full report from one source with one data date
(finlit/learn/quickview.py, api.stored_doc). The Quick view's text is the Full report's own; its live blocks stay; each section keeps the Full
report's access; both views carry the same date and the same live figures."""
import re
import uuid

import pytest

from finlit.auth.service import Ctx
from finlit.learn import api as learn_api, loader, pack, quickview, tree

BANKS = "A-I-financial-services--banks"


def test_opening_keeps_whole_paragraphs_within_the_budget_and_never_a_table():
    body = "<p>" + "a " * 60 + "</p><table><tr><td>1</td></tr></table><ul><li>" + "b " * 30 + "</li></ul><p>" + "c " * 30 + "</p>"
    assert quickview.opening(body, 95) == "<p>" + "a " * 60 + "</p><ul><li>" + "b " * 30 + "</li></ul>"         # a list counts, a table never
    assert quickview.opening("<p>" + "x " * 200 + "</p>", 50) == "<p>" + "x " * 200 + "</p>"       # at least the first paragraph
    assert quickview.opening("<table><tr><td>9</td></tr></table>", 50) == ""


def _sections(doc_id):
    full = [dict(s, live=None) for s in pack.doc(doc_id, "full")["sections"]]
    quick = [dict(s, live=("x" if s["key"] in ("glance", "changed", "now", "you", "src") else None)) for s in pack.doc(doc_id, "quick")["sections"]]
    return full, quick


def test_compose_keeps_the_live_blocks_and_takes_every_written_section_from_the_full_report():
    full, quick = _sections(BANKS)
    out = quickview.compose(full, quick, "/learn/sectors/financial-services/banks?view=full")
    keys = [s["key"] for s in out]
    assert keys[0] == "glance" and keys[1] == "key" and keys[2] == "changed" and keys[-2:] == ["you", "src"]
    assert "now" in keys and keys.index("now") == keys.index("quarter") + 1
    assert not {"cos", "gloss", "meth"} & set(keys)
    assert not {"what", "inside", "read", "buy"} & set(keys)                       # the pack's own written sections are not shown
    by = {s["key"]: s for s in out}
    f = {s["key"]: s for s in full}
    assert by["key"]["body_html"] == f["key"]["body_html"]                          # Key highlights whole
    assert by["faq"]["body_html"] == f["faq"]["body_html"]                          # and Questions people ask
    for k in ("overview", "quarter", "val", "money"):
        assert by[k]["lead"] == f[k]["lead"] and by[k]["access"] == f[k]["access"] and by[k]["from_full"]
        assert by[k]["body_html"].endswith(f'<p class="lkq-more"><a href="/learn/sectors/financial-services/banks?view=full#{k}">Read the whole section in the full report</a></p>')
        assert "<table" not in by[k]["body_html"]
        first = quickview.PARA.search(f[k]["body_html"]).group(0)
        assert by[k]["body_html"].startswith(first) or not quickview.words(first)


def test_the_quick_views_what_changed_names_a_section_it_does_not_carry_without_a_lock():
    from datetime import datetime, timezone
    from finlit.learn import whatchanged as wc
    t = lambda d: datetime.fromisoformat(d + "T05:00:00+00:00").astimezone(timezone.utc)        # noqa: E731
    rows = [{"section_key": "cos", "title": "Company snapshots", "version": 2, "access": "paid", "as_of": t("2026-12-18"), "body_html": "<p>5.0%</p>",
             "answer_line": "", "prev_version": 1, "prev_as_of": t("2026-12-11"), "prev_body": "<p>4.0%</p>", "prev_line": ""}]
    s = wc.build(rows, {"key": True})["sections"][0]                    # the Quick view's sections: no "cos"
    assert s["key"] == "cos" and "locked" not in s and "figures_new" not in s


def _audit():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("deep_report_audit", Path(__file__).resolve().parents[1] / "scripts" / "deep_report_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _facts_of(doc_id):
    import json
    from pathlib import Path
    p = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / f"{doc_id}.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def test_every_deep_reports_quick_view_reads_in_about_ten_minutes():
    # 8 to 12 minutes; a thin A3-extra doc (deep_report_audit.thin_extra, the coordinator's rule of 21 Dec 2026) may read shorter, never longer
    au = _audit()
    for doc_id in pack.deep_ids():
        full, quick = _sections(doc_id)
        m = learn_api.reading(quickview.compose(full, quick, "/x?view=full"))["minutes"]
        lo, hi = au.quick_minutes({"doc_id": doc_id}, _facts_of(doc_id))
        assert lo <= m <= hi, (doc_id, m, (lo, hi))


def test_only_a_thin_a3_extra_doc_may_read_under_eight_minutes():
    au = _audit()
    thin = {"aggregate": {"total_value_cr": 56}, "pack": {"quick": {"sections": [{"key": "what", "text": "word " * 450}]}}}
    cycles = {"doc_id": "A-B-consumer-durables--consumer-durables--cycles"}          # an A3-extra doc: no Full report in the team's pack
    assert au.quick_minutes(cycles, thin) == (1, 12)
    assert au.quick_minutes(cycles, dict(thin, aggregate={"total_value_cr": 1000})) == (8, 12)      # worth ₹1,000 Cr: not thin
    assert au.quick_minutes(cycles, None) == (8, 12)                                                 # no fact file: never thin
    assert au.quick_minutes({"doc_id": BANKS}, thin) == (8, 12)                                     # a doc with a Full report
    assert all(au.quick_minutes({"doc_id": d}, _facts_of(d)) == (8, 12) for d in pack.deep_ids() if not au.thin_extra({"doc_id": d}, _facts_of(d)))


@pytest.mark.integration
async def test_both_views_carry_one_text_and_one_date_and_paid_text_stays_paid(app):  # noqa: F811
    pool = app.state.store.pool
    await loader.sync(pool, force=True)
    d = tree.by_id()[BANKS]
    gold = Ctx(user_id=str(uuid.uuid4()), plan="gold", plan_key="gold")
    async with pool.acquire() as conn:
        q = await learn_api.doc_payload(conn, d, "quick", gold, record=False)
        f = await learn_api.doc_payload(conn, d, "full", gold, record=False)
        out = await learn_api.doc_payload(conn, d, "quick", Ctx(), record=False)
    assert q["as_of"] == f["as_of"]                                                  # one data date
    # step d's panel lists the Full report's revisions in both views: the same sections and days (the Quick view names a section it leaves to the
    # Full report without its figures)
    pick = lambda c: [(x["key"], x["on"], x["kind"]) for x in (c or {}).get("sections", [])]                     # noqa: E731
    assert pick(q.get("changed")) == pick(f.get("changed")) and (q.get("changed") or {}).get("latest") == (f.get("changed") or {}).get("latest")
    qk, fk = {s["key"]: s for s in q["sections"]}, {s["key"]: s for s in f["sections"]}
    assert qk["key"]["body_html"] == fk["key"]["body_html"]                          # the same words and the same filled figures
    assert qk["quarter"]["lead"] == fk["quarter"]["lead"]
    assert "glance" in qk and "src" in qk                                             # the live blocks stay
    assert 7 <= q["reading"]["minutes"] <= 12
    # the Quick view's cut sections carry the Full report's charts and their reasons too (the same builder, the same sections)
    assert [c["id"] for c in qk["quarter"].get("charts") or []] == [c["id"] for c in fk["quarter"].get("charts") or []]
    assert (qk["profit"].get("chart_notes") or []) == (fk["profit"].get("chart_notes") or [])
    assert "total income" in qk["profit"]["chart_notes"][0]                         # a bank's margin chart explains itself on the Quick view too
    sk = {s["key"]: s for s in out["sections"]}
    assert sk["quarter"]["locked"] and "body_html" not in sk["quarter"]              # signed out: a paid section stays a stub
    assert not any(s.get("charts") or s.get("chart_notes") for s in out["sections"] if s.get("locked"))   # and carries no chart
    assert not sk["key"]["locked"]


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, store  # noqa: E402,F401
