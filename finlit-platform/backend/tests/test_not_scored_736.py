"""Task #736 (Chinmay Jain, 14 Dec 2026): "give reason of not scored something rational and logical that user understands that it is not because of us".

The News sentiments page said only "Not read" or "Routine" for an item with no score. The database knows the real reason (feed_sentiment.state and
content_source, filing_reads, the item's link and lead, job_state for the last run), and the feed now sends it as `notScored` beside `sentiment`."""
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import sentiment as S
from finlit.auth.routes import _not_scored_json, feed_json, feed_list_sql

TODAY = date(2026, 12, 15)
NSE = "https://nsearchives.nseindia.com/corporate/X_15122026.pdf"


def ns(state, **kw):
    kw.setdefault("has_row", True)
    kw.setdefault("today", TODAY)
    kw.setdefault("item_date", TODAY)
    return S.not_scored(state, **kw)


def test_a_scored_item_has_no_reason():
    assert ns("read", source="pdf") is None


@pytest.mark.parametrize("title,category,kind", [
    ("PDS Limited has informed the Exchange about Schedule of meet", "Analysts/Institutional Investor Meet/Con. Call Updates", "meet schedule"),
    ("Allotment of 44116 securities pursuant to ESOP/ESPS", "ESOP/ESOS/ESPS", "esop"),
    ("Closure of Trading Window", "Trading Window", "trading window"),
    ("Certificate under Regulation 74(5) of SEBI (DP) Regulations, 2018", "Certificate under SEBI (Depositories and Participants) Regulations, 2018", "reg 74(5) certificate"),
    ("Loss of share certificates", "Loss of Share Certificates", "loss of share certificate"),
    ("Copy of newspaper publication", "Newspaper Publication", "newspaper copy"),
    ("Compliance certificate under Regulation 7(3)", "Compliance Certificate", "compliance certificate"),
])
def test_a_routine_filing_names_the_kind_that_made_it_routine(title, category, kind):
    assert ns("routine", title=title, category=category) == {"why": "routine", "routine": kind}


def test_a_routine_mark_from_a_category_only_the_table_knows_still_says_routine():
    assert ns("routine", title="Something new", category="New kind") == {"why": "routine", "routine": None}


def test_an_item_with_no_reading_yet_is_pending_unless_older_than_the_jobs_reach():
    assert ns(None, has_row=False) == {"why": "pending"}
    assert ns(None, has_row=False, item_date=TODAY - timedelta(days=S.LOOKBACK_DAYS)) == {"why": "pending"}
    assert ns(None, has_row=False, item_date=TODAY - timedelta(days=S.LOOKBACK_DAYS + 1)) == {"why": "too_old"}


def test_words_that_arrived_after_the_last_run_make_it_pending():
    assert ns("empty", source="none", has_lead=True, link=NSE, read_status="ok") == {"why": "pending"}


def test_too_little_text_says_how_long_it_is():
    assert ns("empty", source="pdf", chars=42, has_lead=True) == {"why": "too_short", "chars": 42}
    assert ns("empty", source="description", chars=61) == {"why": "too_short", "chars": 61}


def test_what_became_of_the_pdf_is_the_reason():
    retry = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
    assert ns("empty", source="none", link=NSE, read_status="no_text") == {"why": "no_text"}
    assert ns("empty", source="none", link=NSE, read_status="failed", retry_after=retry) == {"why": "pdf_unavailable", "retry": "2026-12-18"}
    assert ns("empty", source="none", link=NSE, read_status="failed", retry_after=None) == {"why": "pdf_unavailable", "retry": None}
    assert ns("empty", source="none", link=NSE, read_status="too_large") == {"why": "too_large"}
    assert ns("empty", source="none", link=NSE, read_status="skipped") == {"why": "long_report"}


def test_only_a_subject_line_says_whether_a_document_is_coming():
    assert ns("empty", source="none", link=NSE) == {"why": "awaiting_pdf"}
    assert ns("empty", source="none", link="https://www.bseindia.com/xml-data/corpfiling/AttachLive/x.pdf") == {"why": "awaiting_pdf"}
    assert ns("empty", source="none", link=None) == {"why": "no_document"}
    assert ns("empty", source="none", link="  ") == {"why": "no_document"}
    assert ns("empty", source="none", link="https://example.com/a.pdf") == {"why": "subject_only"}


class Row(dict):
    def keys(self):
        return super().keys()


BASE = dict(id=1, kind="news", title="t", symbol="X", company="X", source="Exchange filing", link=NSE, item_date=TODAY, category=None, period=None,
            summary=None, auto=True, topic="other")


def test_the_feed_item_carries_the_reason_beside_an_unchanged_sentiment():
    routine = feed_json(Row(BASE, title="Schedule of meet", s_score=None, s_state="routine", s_has_row=True, s_source="none", s_chars=0,
                            r_status=None, r_retry=None, has_lead=False))
    assert routine["sentiment"] == {"score": None, "band": "routine"} and routine["notScored"] == {"why": "routine", "routine": "meet schedule"}
    read = feed_json(Row(BASE, s_score=0.42, s_state="read", s_has_row=True, s_source="pdf", s_chars=600, r_status=None, r_retry=None, has_lead=True))
    assert read["sentiment"] == {"score": 0.42, "band": "positive"} and read["notScored"] is None
    scan = feed_json(Row(BASE, s_score=None, s_state="empty", s_has_row=True, s_source="none", s_chars=0, r_status="no_text", r_retry=None, has_lead=False))
    assert scan["sentiment"] is None and scan["notScored"] == {"why": "no_text"}
    new = feed_json(Row(BASE, s_score=None, s_state=None, s_has_row=False, s_source=None, s_chars=None, r_status=None, r_retry=None, has_lead=False))
    assert new["sentiment"] is None and new["notScored"] == {"why": "pending"}


def test_a_row_read_without_the_sentiment_columns_gives_no_reason():
    assert _not_scored_json(Row(BASE)) is None
    assert feed_json(Row(BASE))["notScored"] is None


def test_the_list_reads_the_pdf_outcome_only_for_an_empty_row_and_never_the_lead_text():
    sql = feed_list_sql(["news"], ["TRUE"], 1, upcoming=False)
    assert "FROM filing_reads fr WHERE fr.feed_id = f.id AND s.state = 'empty' LIMIT 1) r ON true" in sql
    assert "(lead IS NOT NULL AND lead <> '') AS has_lead" in sql and " lead," not in sql and "f.lead" not in sql


# ------------------------------------------------------------------------------------------------------------------------- against Postgres
from tests.test_integration import make_settings, store  # noqa: E402,F401  (the fixture)


@pytest.mark.integration
async def test_the_feed_answer_gives_each_items_real_reason(store):  # noqa: F811
    import httpx

    from finlit.api import create_app
    from finlit.hotcache import CACHE

    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    async with store.pool.acquire() as conn:
        # the fixture drops feed_items (ids start again at 1) but keeps these tables: rows left by an earlier test would claim the new ids
        await conn.execute("DELETE FROM feed_sentiment s WHERE NOT EXISTS (SELECT 1 FROM feed_items f WHERE f.id = s.feed_id)")
        await conn.execute("DELETE FROM filing_reads r WHERE NOT EXISTS (SELECT 1 FROM feed_items f WHERE f.id = r.feed_id)")
        items = [("routine", "PDS Limited has informed the Exchange about Schedule of meet", NSE, None),
                 ("scan", "X has informed the Exchange about Credit Rating", NSE, None),
                 ("refused", "X has informed the Exchange about General Updates", NSE, None),
                 ("waiting", "X has informed the Exchange about Updates", NSE, None),
                 ("nolink", "X has informed the Exchange about Updates", None, None),
                 ("short", "X has informed the Exchange about Updates", NSE, "A short line."),
                 ("arrived", "X has informed the Exchange about Updates", NSE, "x" * 300),
                 ("new", "X has informed the Exchange about an order", NSE, None),
                 ("scored", "X has informed the Exchange about an order of Rs 120 crore", NSE, "y" * 300)]
        ids = {}
        for tag, title, link, lead in items:
            ids[tag] = await conn.fetchval("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, lead) "
                                           "VALUES ('news', $1, 'NS736', 'Test Co', 'Exchange filing', $2, $3, 'General Updates', true, $4, $5) RETURNING id",
                                           title, link, today, f"ns736:{tag}", lead)
        st = {"routine": ("routine", "none", 0), "scan": ("empty", "none", 0), "refused": ("empty", "none", 0), "waiting": ("empty", "none", 0),
              "nolink": ("empty", "none", 0), "short": ("empty", "pdf", 13), "arrived": ("empty", "none", 0), "scored": ("read", "pdf", 300)}
        for tag, (state, src, chars) in st.items():
            await conn.execute("INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state, content_source, content_chars) "
                               "VALUES ($1, $2, NULL, NULL, NULL, 'test', $3, $4, $5)", ids[tag], 0.31 if state == "read" else None, state, src, chars)
        await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, retry_after) VALUES ($1, 'no_text', 1, 'scan', NULL), "
                           "($2, 'failed', 1, 'refused', now() + interval '3 days')", ids["scan"], ids["refused"])
        await conn.execute("INSERT INTO job_state (job, last_success_at) VALUES ('news-sentiment', '2026-12-14T21:07:16+00:00') "
                           "ON CONFLICT (job) DO UPDATE SET last_success_at = EXCLUDED.last_success_at")
    CACHE.clear()
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            r = await c.get("/api/feed", params={"kind": "news", "symbol": "NS736", "limit": 20})
    assert r.status_code == 200, r.text
    got = {i["id"]: i for i in r.json()["items"]}
    why = {tag: got[i]["notScored"] for tag, i in ids.items()}
    assert why["routine"] == {"why": "routine", "routine": "meet schedule"}
    assert why["scan"] == {"why": "no_text"}
    assert why["refused"]["why"] == "pdf_unavailable" and why["refused"]["retry"] >= today.isoformat()
    assert why["waiting"] == {"why": "awaiting_pdf"}
    assert why["nolink"] == {"why": "no_document"}
    assert why["short"] == {"why": "too_short", "chars": 13}
    assert why["arrived"]["why"] == "pending" and why["arrived"]["lastRun"].startswith("2026-12-14T21:07:16")
    assert why["new"]["why"] == "pending" and why["new"]["lastRun"].startswith("2026-12-14T21:07:16")
    assert why["scored"] is None and got[ids["scored"]]["sentiment"] == {"score": 0.31, "band": "positive"}
    assert got[ids["routine"]]["sentiment"] == {"score": None, "band": "routine"}
    assert "lead" not in got[ids["arrived"]]                                              # the filing's text is never sent in the list
