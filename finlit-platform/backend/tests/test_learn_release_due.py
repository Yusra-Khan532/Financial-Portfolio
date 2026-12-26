"""A doc's meta line once its "Next release" day has passed (the coordinator, 26 Dec 2026): it reads "Release was due <date>", nothing removed and no
date guessed; a later day only from FinLit's own release calendar for exactly the same series. The rule is applied where the page is served
(api.doc_payload), so the Learn page, the crawler copy and FinLit AI's doc reader change on the day, with no new pack or deploy."""
from datetime import date, datetime, timezone

import pytest

from finlit import seo
from finlit.learn import api as learn_api
from finlit.learn import content, tree
from test_auth import new_client  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

DUE = {"B04": "Fri 18 Dec 2026", "B05": "Mon 14 Dec 2026, 4 pm", "B06": "Mon 14 Dec 2026", "B09": "Around 21 Dec 2026", "B12": "Mid-Dec 2026",
       "B14": "Fri 18 Dec 2026", "B15": "Fri 18 Dec 2026", "B16": "Tue 15 Dec 2026"}
DAY = date(2026, 12, 27)


def _meta(doc_id):
    return content.head(doc_id)["meta"]


def test_the_pages_whose_release_day_has_passed_say_it_was_due_and_keep_the_date():
    for doc_id, when in DUE.items():
        m = _meta(doc_id)
        assert f"<span>Next release <b>{when}</b></span>" in m, doc_id
        out = content.dated_meta(m, DAY)
        assert f"<span>Release was due <b>{when}</b></span>" in out and "Next release" not in out, doc_id
        assert out.replace("Release was due", "Next release") == m, doc_id          # nothing else on the line moves


def test_releases_still_ahead_or_unreadable_stay_as_written():
    for doc_id in ("B50", "B66", "B08", "B17", "B26"):     # end-December; mid-January 2027; 28 Dec; 31 Dec; late Dec
        assert content.dated_meta(_meta(doc_id), DAY) == _meta(doc_id), doc_id
    for phrase in ("When SEBI amends the regulations", "A method; no data to refresh", "Early 2027", "H.10, each Monday"):
        m = f"<span>Next release <b>{phrase}</b></span>"
        assert content.release_latest_day(phrase) is None and content.dated_meta(m, DAY) == m, phrase
    assert content.dated_meta(None, DAY) is None and content.dated_meta("", DAY) == ""


def test_a_phrase_without_an_exact_day_counts_as_past_only_after_its_latest_day():
    seen = "<span>Latest: <b>Apr–Jun 2026</b>, released 30 Sep 2026</span>"
    cases = [("Around 21 Dec 2026", "", date(2026, 12, 26)), ("Mid-Dec 2026", "", date(2026, 12, 20)), ("Early Jan 2027", "", date(2027, 1, 10)),
             ("Late Dec 2026", "", date(2026, 12, 31)), ("mid-January 2027", "", date(2027, 1, 20)), ("Jan–Feb 2027 results", "", date(2027, 2, 28)),
             ("COFER for Jul–Sep 2026, end-December", seen, date(2026, 12, 31)), ("end-Mar", seen, date(2027, 3, 31)),
             ("3–5 Feb 2027", "", date(2027, 2, 5)), ("about Oct 2027", "", date(2027, 11, 5))]
    for phrase, meta, last in cases:
        assert content.release_latest_day(phrase, meta) == last, phrase
    # a day or month without a year and no "released" date on the line to place it: not read, left as written
    assert content.release_latest_day("end-December") is None and content.release_latest_day("14 Dec") is None
    b09 = _meta("B09")
    assert content.dated_meta(b09, date(2026, 12, 26)) == b09 and content.dated_meta(b09, date(2026, 12, 27)) != b09


def test_the_day_turns_at_midnight_in_india():
    b16 = _meta("B16")      # Tue 15 Dec 2026
    before = content.today_ist(datetime(2026, 12, 15, 18, 29, 59, tzinfo=timezone.utc))     # 23:59:59 IST, 15 Dec
    after = content.today_ist(datetime(2026, 12, 15, 18, 30, 0, tzinfo=timezone.utc))       # 00:00 IST, 16 Dec
    assert (before, after) == (date(2026, 12, 15), date(2026, 12, 16))
    assert content.dated_meta(b16, before) == b16 and "Release was due <b>Tue 15 Dec 2026</b>" in content.dated_meta(b16, after)


def test_a_later_day_comes_only_from_the_calendar_for_the_same_series():
    assert {d: content.release_series(d) for d in ("B05", "B06", "B12", "B08", "B11")} == \
        {"B05": "cpi", "B06": "wpi", "B12": "trade", "B08": "iip", "B11": "gst"}
    assert all(content.release_series(d) is None for d in ("B04", "B09", "B14", "B15", "B16", "B50"))    # no calendar series: never matched by topic
    out = content.dated_meta(_meta("B05"), DAY, date(2027, 1, 12))
    assert "<span>Next release <b>Tue 12 Jan 2027</b> (FinLit's release calendar)</span>" in out and "14 Dec" not in out


@pytest.mark.integration
async def test_the_page_the_crawler_copy_and_the_calendar_on_the_day(app, monkeypatch):  # noqa: F811
    await _seed(app.state.store)
    monkeypatch.setattr(content, "today_ist", lambda now=None: DAY)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM econ_events WHERE key LIKE 'test-due:%'")
        await conn.execute("""INSERT INTO econ_events (key, country, country_name, code, title, scheduled_at, source_id)
                              VALUES ('test-due:cpi', 'IN', 'India', 'in-cpi', 'CPI (YoY)', '2027-01-12 10:30+05:30', 'test')""")
    try:
        async with new_client(app) as c:
            b05 = (await c.get("/api/learn/doc", params={"path": tree.by_id()["B05"]["slug"]})).json()["meta"]
            b16 = (await c.get("/api/learn/doc", params={"path": tree.by_id()["B16"]["slug"]})).json()["meta"]
        assert "Next release <b>Tue 12 Jan 2027</b> (FinLit's release calendar)" in b05
        assert "Release was due <b>Tue 15 Dec 2026</b>" in b16 and "Next release" not in b16
        async with app.state.store.pool.acquire() as conn:
            from finlit.auth.service import Ctx
            page = await learn_api.doc_payload(conn, tree.by_id()["B09"], "quick", Ctx(), record=False)
        assert "Release was due Around 21 Dec 2026" in seo.render_learn_doc("https://example.test", page).body
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM econ_events WHERE key LIKE 'test-due:%'")
