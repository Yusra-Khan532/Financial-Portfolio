"""Task #664 (search pipeline S4, part 2): every sitemap `lastmod` is a day the page's own content really changed, and a page whose day is not known
has none. On 13 Dec 2026, 9,014 of the live sitemap's 11,027 addresses said "changed today". The companies, figures and dates here are made up."""
import json
import re
from datetime import date

import pytest

from finlit import content_dates, seo, seofacts
from test_seo import BASE
from test_seo_company import sections


def _days(xml):
    return dict(re.findall(r"<loc>([^<]*)</loc>(?:<lastmod>([^<]*)</lastmod>)?", xml))


# ---------------------------------------------------------------- the sitemap itself
def test_a_page_whose_day_is_not_known_has_no_lastmod_and_no_page_is_dated_today_without_reason():
    today = date(2026, 12, 13)
    xml = seo.sitemap_xml(BASE, [("EXONE", date(2026, 11, 20)), ("EXTWO", None)], today, funds=((119551, date(2026, 11, 30)), (119552, None)),
                          written={})
    days = _days(xml)
    assert days[f"{BASE}/stocks/EXONE"] == "2026-11-20" and days[f"{BASE}/stocks/EXTWO"] == ""          # no day known: no lastmod at all
    assert days[f"{BASE}/funds/119551"] == "2026-11-30" and days[f"{BASE}/funds/119552"] == ""
    assert all(d == "" for p, d in days.items() if "/glossary/" in p or "/learn/fno-academy/" in p or "/superinvestors/" in p)   # written={}: unknown
    assert xml.count("<lastmod></lastmod>") == 0 and xml.count("<url>") == len(days)
    assert not [p for p, d in days.items() if d >= today.isoformat()]                                   # nothing given says today, so nothing is dated today
    assert days[f"{BASE}/"] == days[f"{BASE}/macro"] == days[f"{BASE}/editorial-policy"] == ""         # a page of its own whose day is not recorded


def test_a_hub_of_dated_pages_carries_the_day_of_its_newest_page_and_a_day_still_to_come_is_left_out():
    today = date(2026, 12, 13)
    xml = seo.sitemap_xml(BASE, [], today, letters=("e",), journal=(("a-post", date(2026, 12, 4)), ("older", date(2026, 12, 1))),
                          learn=(("/learn/economy/cpi-inflation", date(2026, 12, 9)), ("/learn/economy/repo-rate", None)),
                          ipos=((1913, date(2026, 12, 24)), (1800, date(2026, 11, 3))), written={"glossary/book-value": date(2026, 11, 5)})
    days = _days(xml)
    assert days[f"{BASE}/news/journal"] == "2026-12-04" and days[f"{BASE}/learn"] == "2026-12-09" and days[f"{BASE}/glossary"] == "2026-11-05"
    assert days[f"{BASE}/learn/economy/cpi-inflation"] == "2026-12-09" and days[f"{BASE}/learn/economy/repo-rate"] == ""
    assert days[f"{BASE}/ipo/1913"] == "" and days[f"{BASE}/ipo/1800"] == "2026-11-03"                 # its listing day has not come: no change yet
    assert days[f"{BASE}/companies/e"] == ""


def test_repository_written_pages_carry_the_day_their_own_text_last_changed():
    written = content_dates.dated(None)
    assert written and all(isinstance(d, date) for d in written.values())            # the committed file covers every term, lesson and investor
    term = next(p for p in written if p.startswith("glossary/"))
    xml = seo.sitemap_xml(BASE, [], max(written.values()))
    assert f"<loc>{BASE}/{term}</loc><lastmod>{written[term].isoformat()}</lastmod>" in xml
    spread = {d for p, d in written.items() if p.startswith("glossary/")}
    assert len(spread) >= 5                                                          # real days, not one day for every term


# ---------------------------------------------------------------- content_dates: a changed entry, the build's day
def test_an_entry_changed_after_the_file_was_updated_is_dated_by_the_build_not_by_today(monkeypatch, tmp_path):
    monkeypatch.setattr(content_dates, "_current", lambda: {"glossary/a": "aaa", "glossary/b": "bbb-new", "glossary/c": "ccc"})
    monkeypatch.setattr(content_dates, "_recorded", lambda: {"glossary/a": ["2026-11-05", "aaa"], "glossary/b": ["2026-11-06", "bbb-old"]})
    built = date(2026, 12, 12)
    assert content_dates.dated(built) == {"glossary/a": date(2026, 11, 5), "glossary/b": built, "glossary/c": built}
    assert content_dates.dated(None) == {"glossary/a": date(2026, 11, 5), "glossary/b": None, "glossary/c": None}


def test_the_build_day_comes_from_the_served_build_s_version_file(tmp_path):
    assert content_dates.build_day(None) is None and content_dates.build_day(str(tmp_path)) is None          # no build, or no version file
    (tmp_path / "version.json").write_text(json.dumps({"version": "abc1234", "builtAt": "2026-12-13T13:10:53.650Z"}))
    assert content_dates.build_day(str(tmp_path)) == date(2026, 12, 13)
    (tmp_path / "version.json").write_text("{not json")
    assert content_dates.build_day(str(tmp_path)) is None


def test_the_script_keeps_unchanged_days_dates_changed_and_new_entries_today_and_reads_history(monkeypatch):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("content_dates_script", Path(__file__).resolve().parents[1] / "scripts" / "content_dates.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    monkeypatch.setattr(content_dates, "_current", lambda: {"glossary/a": "aaa", "glossary/b": "bbb-new", "glossary/c": "ccc"})
    monkeypatch.setattr(content_dates, "_recorded", lambda: {"glossary/a": ["2026-11-05", "aaa"], "glossary/b": ["2026-11-06", "bbb-old"],
                                                              "glossary/gone": ["2026-10-01", "zzz"]})
    out = script.update("2026-12-14")
    assert out == {"glossary/a": ["2026-11-05", "aaa"], "glossary/b": ["2026-12-14", "bbb-new"], "glossary/c": ["2026-12-14", "ccc"]}
    # the history walk: an entry is dated by the commit that last changed it, in India's day
    commits = [("c1", "2026-11-01T20:00:00+00:00"), ("c2", "2026-11-05T10:00:00+00:00"), ("c3", "2026-11-09T10:00:00+00:00")]
    files = {"c1": ({"terms": [{"id": "a", "v": 1}, {"id": "b", "v": 1}]}, {}, {}),
             "c2": ({"terms": [{"id": "a", "v": 1}, {"id": "b", "v": 2}]}, {"tools": [{"id": "payoff", "v": 1}]}, {}),
             "c3": ({"terms": [{"id": "a", "v": 1}, {"id": "b", "v": 2}]}, {"tools": [{"id": "payoff", "v": 1}]}, {"investors": [{"key": "ex", "v": 1}]})}
    monkeypatch.setattr(script, "_git", lambda *a: "\n".join(f"{c} {w}" for c, w in commits) + "\n")
    monkeypatch.setattr(script, "_at", lambda commit, rel: files[commit][list(script.REL.values()).index(rel)])
    got = {p: v[0] for p, v in script.from_git().items()}
    assert got == {"glossary/a": "2026-11-02", "glossary/b": "2026-11-05", "learn/fno-academy/payoff": "2026-11-05", "superinvestors/ex": "2026-11-09"}


# ---------------------------------------------------------------- the company days, on real Postgres (TEST_DATABASE_URL)
from test_integration import store  # noqa: E402,F401

pg = pytest.mark.integration


@pg
async def test_a_company_is_dated_by_its_own_change_else_its_latest_results_before_its_build_else_not_at_all(store):  # noqa: F811
    from finlit.web import COMPANY_DATES
    syms = ("ZZDCHG", "ZZDRES", "ZZDNONE")
    async with store.pool.acquire() as conn:
        async def clean():
            await conn.execute("DELETE FROM feed_items WHERE symbol = ANY($1::text[]) AND title LIKE 'ZZD %'", list(syms))
            await conn.execute("DELETE FROM seo_facts WHERE symbol = ANY($1::text[])", list(syms))
            await conn.execute("DELETE FROM scores WHERE symbol = ANY($1::text[])", list(syms))
            await conn.execute("DELETE FROM companies WHERE symbol = ANY($1::text[])", list(syms))
        await clean()
        try:
            for s in syms:
                await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2)", s, f"{s} Example Ltd")
                await conn.execute("INSERT INTO scores (symbol, statement, model) VALUES ($1, 'consolidated', 'v1')", s)
            facts = json.dumps(seofacts.build(sections()))
            await conn.execute("INSERT INTO seo_facts (symbol, statement, facts, built_at, facts_hash, changed_at) VALUES "
                               "('ZZDCHG', 'consolidated', $1::jsonb, '2026-12-10', 'h', '2026-11-28 10:00+00'), "
                               "('ZZDRES', 'consolidated', $1::jsonb, '2026-12-10', 'h', NULL)", facts)
            await conn.executemany("INSERT INTO feed_items (kind, title, symbol, item_date) VALUES ('result', $1, $2, $3)",
                                   [("ZZD old", "ZZDCHG", date(2026, 11, 2)), ("ZZD q2", "ZZDRES", date(2026, 11, 7)),
                                    ("ZZD after build", "ZZDRES", date(2026, 12, 11)), ("ZZD only", "ZZDNONE", date(2027, 2, 1))])
            rows = {r["symbol"]: (r["changed"], r["results"]) for r in await conn.fetch(COMPANY_DATES) if r["symbol"] in syms}
        finally:
            await clean()
    assert rows["ZZDCHG"][0] == date(2026, 11, 28)                     # its own figures were seen to change: that day
    assert rows["ZZDRES"] == (None, date(2026, 11, 7))                  # else the latest results its figures were built after (not 11 Dec)
    assert rows["ZZDNONE"] == (None, None)                              # results not yet out, nothing kept: no day


@pg
async def test_a_learn_doc_is_dated_by_its_open_text_never_by_the_night_s_stamp_or_a_paid_section(store):  # noqa: F811
    """A section that reads live data is stamped again every night, and a paid or held section's text is never in the page's HTML: none of them dates it."""
    from datetime import datetime, timezone

    from finlit.learn import pack
    from finlit.learn.site import TEXT_DAYS
    add = ("INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, live_block_ids, as_of, held, is_current) "
           "VALUES ($1, $2, $3, $4, 1, 'Example', 'learn', $5, $6, $7, $8, $9)")

    def at(d):
        return datetime(2026, 12, d, 10, tzinfo=timezone.utc)
    async with store.pool.acquire() as conn:
        tr = conn.transaction()
        await tr.start()
        try:
            for doc in ("ZZLDOC", "ZZLDEEP", "ZZLLIVE"):
                await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, status, publisher) "
                                   "VALUES ($1, 'A', 'T', 'industry', $1, $1, '/learn/zz/' || $1, 'live', 'FinLit')", doc)
            await conn.executemany(add, [
                ("ZZLDOC", "quick", "what", 1, "free", [], at(1), False, False),          # the version before
                ("ZZLDOC", "quick", "what", 2, "free", [], at(5), False, True),           # its open text changed on 5 Dec
                ("ZZLDOC", "quick", "now", 1, "free", ["pulse"], at(20), False, True),    # live data: stamped every night
                ("ZZLDOC", "quick", "deep", 1, "paid", [], at(12), False, True),
                ("ZZLDOC", "quick", "bad", 1, "free", [], at(13), True, True),            # held by a check: not shown
                ("ZZLDOC", "full", "what", 1, "free", [], at(14), False, True),           # not on the page a crawler reads
                ("ZZLDEEP", "quick", "what", 1, "free", [], at(2), False, True),
                ("ZZLDEEP", "full", "what", 1, "free", [], at(9), False, True),           # a deep report's Quick view carries this text
                ("ZZLLIVE", "quick", "now", 1, "free", ["pulse"], at(20), False, True)])
            got = {r["doc_id"]: r["day"] for r in await conn.fetch(TEXT_DAYS, ["ZZLDEEP", *pack.deep_ids()]) if r["doc_id"].startswith("ZZL")}
        finally:
            await tr.rollback()
    assert got == {"ZZLDOC": date(2026, 12, 5), "ZZLDEEP": date(2026, 12, 9)}             # and no day at all for a doc of live data only
