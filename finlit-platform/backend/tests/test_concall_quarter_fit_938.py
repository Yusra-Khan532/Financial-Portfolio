"""27 Dec 2026 (task #938, the coordinator; found by B3): /api/concalls/company/BRITANNIA labelled its earnings call of 6 Nov 2026 "Q2 FY26";
it is Q2 FY27. Of the 1,833 calls on the Concall Monitor that day, 36 of the 83 not labelled Q2 FY27 carried a quarter that did not fit the
call's date (24 of them "Q2 FY26" on October and November 2026 calls, one "Q2 FY02", one "Q3 FY27" on a September call).

The rule now: a quarter label fits a call when the quarter ended 5 to 100 days before the call (the call's date as the letter states it; with
no call date, the filing's date, 0 to 130 days after the quarter, since a transcript can follow its call by a month). parse.quarter_of reads
every quarter the letter names, "FY 26-27" and "FY2026-27" as FY27, and keeps the first that fits; when none fits, the call has no label (a
wrong quarter is never shown). The page applies the same check to the rows read before this rule, and the `concalls` job reads those letters
again, a few each run, to put the right label in (or none).

The letters below are made up in the shapes the filings use (no filing text: the 24 Dec rule)."""

import logging
from datetime import date

import pytest

from finlit.concall import parse as P
from finlit.concall import service as S


def test_a_two_year_financial_year_is_read_as_its_second_year():
    assert P.quarter_of("Earnings call for Q2 FY 26-27 results") == "Q2 FY27"
    assert P.quarter_of("Earnings call for Q2FY26-27") == "Q2 FY27"
    assert P.quarter_of("results for Q2 FY 2026-27") == "Q2 FY27"
    assert P.quarter_of("results for Q2 FY2026-2027") == "Q2 FY27"
    assert P.quarter_of("Q2 & H1 FY27 results") == "Q2 FY27"          # the old shapes unchanged


def test_the_first_quarter_that_fits_the_call_is_kept():
    text = "Further to our letter on the Q1 FY27 results, the earnings call on the Q2 FY27 results will be held on November 6, 2026 at 4:00 PM."
    assert P.quarter_of(text, date(2026, 11, 6)) == "Q2 FY27"
    L = P.read_letter("Date: October 30, 2026 " + text, "schedule", date(2026, 10, 30))
    assert L.call_date == date(2026, 11, 6) and L.quarter == "Q2 FY27"


def test_a_label_that_fits_no_date_is_dropped_never_shown():
    """A letter printing last year's quarter for this year's call ("Q2 FY26" on a call of 6 Nov 2026) gets no label, not a guessed one."""
    L = P.read_letter("Date: October 30, 2026 Earnings conference call on the results for Q2 FY26 will be held on November 6, 2026 at 4:00 PM.",
                      "schedule", date(2026, 10, 30))
    assert L.call_date == date(2026, 11, 6) and L.quarter is None
    assert P.quarter_of("Q2 FY 02 call", date(2026, 11, 5)) is None
    assert P.quarter_of("earnings call for Q3 FY27", date(2026, 9, 11)) is None             # a quarter not ended yet


def test_with_no_call_date_the_filing_date_is_the_reference():
    assert P.quarter_of("transcript of the earnings call for the quarter ended September 30, 2026", None, date(2026, 12, 2)) == "Q2 FY27"
    assert P.quarter_of("transcript of the earnings call for the quarter ended September 30, 2025", None, date(2026, 12, 2)) is None
    assert P.fits("Q2 FY27", date(2026, 10, 1), call_known=False) and not P.fits("Q2 FY27", date(2026, 10, 1), call_known=True)
    assert P.fits("Q2 FY27", date(2026, 10, 5)) and P.fits("Q2 FY27", date(2027, 1, 8)) and not P.fits("Q2 FY27", date(2027, 1, 9))
    assert not P.fits("garbage", date(2026, 11, 6)) and not P.fits(None, date(2026, 11, 6))


def _row(kind, quarter, call=date(2026, 11, 6), filed=date(2026, 11, 6), sym="ACME"):
    return {"link": f"https://nsearchives.nseindia.com/{sym}_{kind}_{quarter}.pdf", "symbol": sym, "kind": kind, "title": kind, "filed": filed,
            "call_date": call, "call_time": "16:00", "earnings": True, "quarter": quarter, "audio": [], "links": [], "pages": 1}


def test_the_page_never_shows_a_stored_label_that_does_not_fit_and_takes_another_filings_that_does():
    today = date(2026, 11, 20)
    only_bad = S.card(S.group([_row("schedule", "Q2 FY26", filed=date(2026, 10, 30))])[0], {}, today)
    assert only_bad["quarter"] is None
    both = S.group([_row("schedule", "Q2 FY26", filed=date(2026, 10, 30)), _row("transcript", "Q2 FY27", filed=date(2026, 11, 10))])
    assert len(both) == 1 and S.card(both[0], {}, today)["quarter"] == "Q2 FY27"


# ------------------------------------------------------------------------------------------------ the repair, through the `concalls` job
from test_auth import app  # noqa: E402,F401  (fixtures)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)


@pytest.mark.integration
async def test_the_job_reads_a_stored_letter_with_a_label_that_does_not_fit_again_and_keeps_only_a_fitting_one(app, caplog):
    good = "https://nsearchives.nseindia.com/corporate/ACME_ok.pdf"
    fixable = "https://nsearchives.nseindia.com/corporate/ACME_fix.pdf"
    wrong = "https://nsearchives.nseindia.com/corporate/BETA_wrong.pdf"
    gone = "https://nsearchives.nseindia.com/corporate/GAMMA_gone.pdf"
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_docs")
        for link, sym, q in ((good, "ACME", "Q2 FY27"), (fixable, "ACME2", "Q2 FY26"), (wrong, "BETA", "Q2 FY26"), (gone, "GAMMA", "Q2 FY26")):
            await conn.execute("INSERT INTO concall_docs (link, symbol, kind, title, filed, call_date, earnings, quarter, status, tries, read_at) "
                               "VALUES ($1, $2, 'schedule', 'call', $3, $4, true, $5, 'read', 1, now())", link, sym, date(2026, 10, 30), date(2026, 11, 6), q)
    letters = {fixable: ["Date: October 30, 2026 The earnings call on the Q2 FY 26-27 results will be held on November 6, 2026 at 4:00 PM."],
               wrong: ["Date: October 30, 2026 The earnings call on the Q2 FY26 results will be held on November 6, 2026 at 4:00 PM."]}
    reads = []

    async def pages_of(link):
        reads.append(link)
        if link not in letters:
            raise S.asyncio.TimeoutError()
        return letters[link]

    with caplog.at_level(logging.INFO, logger="finlit.concall"):
        res = await S.run(app.state.store, pages_of=pages_of)
    assert res["quarterMisfits"] == 3                                           # the job's own count, printed in its result and log
    assert any("BETA" in r.getMessage() and "quarter Q2 FY26 -> None" in r.getMessage() for r in caplog.records)   # the old label, to undo
    assert good not in reads and {fixable, wrong, gone} <= set(reads)          # only the labels that do not fit are read again
    assert res["relabelled"] == 2
    async with app.state.store.pool.acquire() as conn:
        got = {r["link"]: (r["quarter"], r["status"], r["call_date"]) for r in await conn.fetch("SELECT link, quarter, status, call_date FROM concall_docs")}
    assert got[good][0] == "Q2 FY27" and got[fixable][0] == "Q2 FY27"
    assert got[wrong][0] is None                                                # no fitting label: no label, never the wrong one
    assert got[gone][0] == "Q2 FY26"                  # the file not given: kept for the next run (the page hides it), the coordinator's note
    assert all(v[1] == "read" and v[2] == date(2026, 11, 6) for v in got.values())   # nothing else on the row changes
    n = len(reads)
    again = await S.run(app.state.store, pages_of=pages_of)
    assert again["quarterMisfits"] == 1 and again["relabelled"] == 0 and reads[n:] == [gone]          # only the one not given is tried again
    third = await S.run(app.state.store, pages_of=pages_of)
    assert third["relabelled"] == 1 and reads[n + 1:] == [gone]                 # the third time (MAX_TRIES): the label is emptied
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT quarter FROM concall_docs WHERE link = $1", gone) is None
    last = await S.run(app.state.store, pages_of=pages_of)
    assert last["quarterMisfits"] == 0 and len(reads) == n + 2                  # nothing left to read again
