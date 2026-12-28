"""A results filing FinLit LISTS but has not read is said so, with its date and link; "holds no results filing" only when none is listed
(task #899, the coordinator, 27 Dec 2026, after D.B. Corp's 15 Oct 2026 filing: listed in the feed, its text never kept). finlit/filing_listed.py
and its first reader, the reported-EPS block (repeps/service.missing_reasons, blocks)."""
from __future__ import annotations

from datetime import date

import pytest

from finlit import filing_listed as FL
from finlit.repeps import adjust as A
from finlit.repeps import service as S
from test_integration import ingested, store  # noqa: F401

TODAY = date(2026, 12, 27)
DB_LINK = "https://nsearchives.nseindia.com/corporate/DBCORP_15102026.pdf"
LISTED = [{"filed": date(2026, 10, 15), "link": DB_LINK, "title": "D.B.Corp Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026."},
          {"filed": date(2026, 5, 12), "link": "https://nsearchives.nseindia.com/corporate/DBCORP_12052026.pdf", "title": "Outcome of Board Meeting"}]


def pg(f):
    return pytest.mark.integration(f)


def test_the_period_s_own_filing_comes_first_then_a_later_one_printing_its_column():
    fy26_end, q2_end = date(2026, 3, 31), date(2026, 9, 30)
    # both listed for FY26: the year's own results (12 May 2026) win over the newer quarter filing (15 Oct 2026)
    assert FL.filing_for_period(LISTED, fy26_end, FL.YEAR_OWN_DAYS)["filed"] == date(2026, 5, 12)
    # the quarter ended 30 Sep 2026: its own filing of 15 Oct 2026
    assert FL.filing_for_period(LISTED, q2_end, FL.QUARTER_OWN_DAYS)["link"] == DB_LINK
    # FY25 (ended 31 Mar 2025): no own filing within 90 days; the newest within 480 days that prints its column (12 May 2026)
    assert FL.filing_for_period(LISTED, date(2025, 3, 31), FL.YEAR_OWN_DAYS)["filed"] == date(2026, 5, 12)
    assert FL.filing_for_period(LISTED, date(2025, 3, 31), FL.YEAR_OWN_DAYS, also_days=None) is None
    # two in the own window (a revision): the earliest, the declaration
    twice = LISTED + [{"filed": date(2026, 5, 30), "link": "https://x/revised.pdf", "title": "Financial results (revised)"}]
    assert FL.filing_for_period(twice, fy26_end, FL.YEAR_OWN_DAYS)["filed"] == date(2026, 5, 12)
    assert FL.filing_for_period(LISTED, date(2026, 10, 15), FL.QUARTER_OWN_DAYS) is None      # filed ON the end day is not after it
    assert FL.filing_for_period([], fy26_end, FL.YEAR_OWN_DAYS) is None
    assert FL.not_read_text(LISTED[0]) == "FinLit hasn't read the results filing of 15 Oct 2026 yet"


def test_a_year_whose_filing_is_listed_but_unread_says_so_with_its_link():
    got = S.missing_reasons(["FY26"], [], {}, TODAY, LISTED)["FY26"]
    assert got == {"reason": "FinLit hasn't read the results filing of 12 May 2026 yet, so the company's own figure for this year is not held yet",
                   "link": "https://nsearchives.nseindia.com/corporate/DBCORP_12052026.pdf", "filed": "2026-05-12"}   # the year's own results, not the newer quarter
    only_q2 = S.missing_reasons(["FY26"], [], {}, TODAY, LISTED[:1])["FY26"]                                       # only the Oct filing listed: it prints FY26
    assert only_q2["link"] == DB_LINK and only_q2["filed"] == "2026-10-15"
    assert "holds no" not in got["reason"]


def test_holds_no_only_when_none_is_listed_and_the_other_reasons_are_unchanged():
    assert S.missing_reasons(["FY25"], [], {}, TODAY, [])["FY25"] == "FinLit holds no results filing or annual report of the company from the months after FY25"
    assert S.missing_reasons(["FY25"], [], {}, TODAY)["FY25"] == "FinLit holds no results filing or annual report of the company from the months after FY25"
    old = S.missing_reasons(["FY19"], [], {}, TODAY, [])["FY19"]
    assert old.startswith("FinLit holds no results filing or annual report from after FY19")
    assert S.missing_reasons(["FY27"], [], {}, date(2027, 4, 20), LISTED)["FY27"] == "the year's results are not due yet"   # not due beats listed
    far = [{"filed": date(2028, 1, 10), "link": "https://x/late.pdf", "title": "Financial Results"}]
    assert S.missing_reasons(["FY25"], [], {}, TODAY, far)["FY25"].startswith("FinLit holds no")                           # outside the year's window
    held = [{"link": "https://x/kept.pdf", "filed": date(2026, 10, 15)}]
    assert S.missing_reasons(["FY26"], held, {}, TODAY, LISTED)["FY26"] == "1 of the company's filings from after FY26 are held but not read for EPS yet"


def test_the_block_carries_the_link_and_date_beside_the_reason():
    pl = {"periods": ["FY25", "FY26"], "rows": {"eps": [10.0, 11.0]}}
    rep, _ = A.block(pl, [], None, "consolidated", {"FY25": "FinLit holds no results filing", "FY26": S.missing_reasons(["FY26"], [], {}, TODAY, LISTED[:1])["FY26"]})
    gaps = {g["fiscalYear"]: g for g in rep["missing"]}
    assert gaps["FY25"] == {"fiscalYear": "FY25", "reason": "FinLit holds no results filing"}
    assert gaps["FY26"]["link"] == DB_LINK and gaps["FY26"]["filed"] == "2026-10-15" and gaps["FY26"]["reason"].startswith("FinLit hasn't read")


SYM = "ZZ899LST"


async def _clean(st):
    async with st.pool.acquire() as c:
        for t in ("feed_items", "document_pages", "reported_eps", "reported_eps_reads"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)   # nosec B608 - constant table names


@pg
async def test_listed_results_takes_the_documents_page_rule(store):  # noqa: F811
    await _clean(store)
    rows = [("result", "D.B.Corp Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.", "Outcome of Board Meeting",
             DB_LINK, date(2026, 10, 15)),
            ("result", "Board Meeting Intimation for results", "Board Meeting Intimation", "https://x/intimation.pdf", date(2026, 10, 5)),
            ("result", "Press Release on financial results", "Press Release", "https://x/pr.pdf", date(2026, 10, 15)),
            ("document", "Financial results for the quarter", "Outcome of Board Meeting", "https://x/doc.pdf", date(2026, 10, 15)),
            ("result", "Financial results for the quarter ended June 30, 2026", "Outcome of Board Meeting", "http://x/plain-http.pdf", date(2026, 8, 1)),
            ("result", "Financial results for the quarter ended June 30, 2026", "Outcome of Board Meeting", "https://x/q1.pdf", date(2026, 8, 1))]
    try:
        async with store.pool.acquire() as c:
            for i, (kind, title, cat, link, day) in enumerate(rows):
                await c.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                                "VALUES ($1, $2, $3, 'X', 'Exchange filing', $4, $5, $6, true, $7)", kind, title, SYM, link, day, cat, f"zz899lst:{i}")
            got = await FL.listed_results(c, SYM, date(2026, 4, 1))
            assert [g["link"] for g in got] == [DB_LINK, "https://x/q1.pdf"]                  # newest first; never an intimation, press release, document or http link
            assert [g["link"] for g in await FL.listed_results(c, SYM, date(2026, 9, 1))] == [DB_LINK]
    finally:
        await _clean(store)


@pg
async def test_the_served_block_names_the_listed_filing_when_no_text_is_kept(store):  # noqa: F811
    await _clean(store)
    try:
        async with store.pool.acquire() as c:
            await c.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) VALUES "
                            "('result', $1, $2, 'X', 'Exchange filing', $3, $4, 'Outcome of Board Meeting', true, 'zz899lst:fy26')",
                            "Financial results for the period ended March 31, 2026", SYM, "https://x/fy26.pdf", date(2026, 5, 12))
            fin = {"yearly": {"pl": {"periods": ["FY25", "FY26"], "rows": {"eps": [10.0, 11.0]}}}}
            rep, _ = await S.blocks(c, SYM, fin, None, "consolidated", TODAY)
        gaps = {g["fiscalYear"]: g for g in rep["missing"]}
        assert gaps["FY26"]["link"] == "https://x/fy26.pdf" and gaps["FY26"]["reason"].startswith("FinLit hasn't read the results filing of 12 May 2026 yet")
        assert gaps["FY25"]["link"] == "https://x/fy26.pdf"          # FY25's months after it (to Jul 2026) hold the same listed filing
    finally:
        await _clean(store)
