"""27 Dec 2026 (task #938, the coordinator): 182 company-quarters on the Concall Monitor had two or more cards marked "Earnings call" with the
same quarter, so an answer could quote a broker meeting as the results call. A card was an earnings call when its letter said so OR when it
named a quarter, and FinLit AI's call tool handed every card to the model with nothing choosing "the Q2 FY27 call".

Now one function (service.results_calls), read by the page and by the tool alike: for each company and each quarter a stored results filing
reports on, the call on the filing's day or up to 10 days after (the earliest) is that quarter's results call. Every other call is an investor
call; no call in the window, no call is called so. The cards below are made up."""

from datetime import date

import pytest

from finlit.ask import concalls as AC
from finlit.concall import service as S


def _card(sym, day, quarter="Q2 FY27", kind="Earnings call"):
    return {"id": f"{sym}|{day}", "symbol": sym, "date": day, "kind": kind, "quarter": quarter, "upcoming": False}


def test_the_call_on_the_results_day_or_within_ten_days_is_the_one_results_call():
    cards = [_card("ACME", "2026-11-04"), _card("ACME", "2026-11-13"), _card("ACME", "2026-11-26")]
    stats = S.results_calls(cards, {"ACME": [date(2026, 11, 12)]})
    got = {c["date"]: (c["resultsCall"], c["kind"], c["quarter"]) for c in cards}
    assert got == {"2026-11-04": (False, "Investor call", "Q2 FY27"),           # before the results: a broker meeting about the quarter
                   "2026-11-13": (True, "Earnings call", "Q2 FY27"),
                   "2026-11-26": (False, "Investor call", "Q2 FY27")}            # more than 10 days after
    assert next(c for c in cards if c["resultsCall"])["resultsDay"] == "2026-11-12"
    assert stats["before"] == {"companyQuarters": 1, "withTwoOrMore": 1, "withNone": 0}
    assert stats["after"] == {"companyQuarters": 1, "withTwoOrMore": 0, "withNone": 0} and stats["windowDays"] == 10


def test_of_two_calls_in_the_window_the_earliest_is_the_results_call_and_the_same_day_counts():
    cards = [_card("ACME", "2026-11-16"), _card("ACME", "2026-11-12")]
    S.results_calls(cards, {"ACME": [date(2026, 11, 12)]})
    assert [c["date"] for c in cards if c["resultsCall"]] == ["2026-11-12"]


def test_no_call_in_the_window_or_no_stored_result_means_no_results_call():
    cards = [_card("BETA", "2026-11-25"), _card("GAMMA", "2026-11-13")]
    stats = S.results_calls(cards, {"BETA": [date(2026, 11, 5)]})               # BETA's call is 20 days after; GAMMA has no stored result
    assert not any(c["resultsCall"] for c in cards) and {c["kind"] for c in cards} == {"Investor call"}
    assert stats["after"]["withNone"] == 2


def test_the_results_filing_gives_the_quarter_and_each_quarter_has_its_own_call():
    cards = [_card("ACME", "2026-08-08", quarter=None), _card("ACME", "2026-11-13", quarter=None)]
    S.results_calls(cards, {"ACME": [date(2026, 8, 7), date(2026, 11, 12), date(2026, 11, 12)]})
    assert {c["date"]: c["quarter"] for c in cards} == {"2026-08-08": "Q1 FY27", "2026-11-13": "Q2 FY27"}
    assert all(c["resultsCall"] for c in cards)
    assert S.quarter_reported(date(2026, 5, 20)) == date(2026, 3, 31) and S.quarter_name(date(2026, 3, 31)) == "Q4 FY26"


def test_an_undated_card_is_never_the_results_call():
    cards = [_card("ACME", None)]
    S.results_calls(cards, {"ACME": [date(2026, 11, 12)]})
    assert cards[0]["resultsCall"] is False and cards[0]["kind"] == "Investor call"


def test_the_answer_tool_gives_the_flag_and_says_only_that_call_is_the_quarters():
    c = _card("ACME", "2026-11-13")
    S.results_calls([c], {"ACME": [date(2026, 11, 12)]})
    row = AC.call_row({**c, "listen": {}, "transcript": {}, "ppt": {}})
    assert row["resultsCall"] is True and row["resultsDay"] == "2026-11-12" and row["kind"] == "Earnings call"


def test_an_earlier_board_meeting_with_no_call_does_not_block_the_quarters_results_call():
    """An outcome filing of 2 Oct (a fund raise) reports on the same quarter by date; with no call in its window, the next results day counts."""
    cards = [_card("ACME", "2026-11-13")]
    S.results_calls(cards, {"ACME": [date(2026, 10, 2), date(2026, 11, 12)]})
    assert cards[0]["resultsCall"] and cards[0]["resultsDay"] == "2026-11-12"


def test_only_the_results_calendar_and_the_results_filings_give_a_results_day():
    assert S.RESULT_CATEGORIES == ("Results date", "Outcome of Board Meeting", "Integrated Filing- Financial")
    assert "Clarification - Financial Results" not in S.RESULT_CATEGORIES and "Press Release" not in S.RESULT_CATEGORIES


# ------------------------------------------------------------------------------------------------ one call split into two cards
def _row(kind, call, quarter="Q2 FY27", audio=(), link=None, filed=None):
    return {"link": link or f"https://nsearchives.nseindia.com/corporate/ACME_{kind}_{call:%d%b}.pdf", "symbol": "ACME", "kind": kind, "title": kind,
            "filed": filed or call, "call_date": call, "call_time": None, "earnings": True, "quarter": quarter, "audio": list(audio), "links": [],
            "pages": 1}


def test_a_recording_whose_own_link_names_the_other_cards_date_joins_it():
    rows = [_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6)),
            _row("recording", date(2026, 11, 16), audio=["https://acme.in/ir/Concall-ACME-13112026.mp3"])]   # its letter's date misread
    calls = S.group(rows)
    assert len(calls) == 1 and calls[0].day == date(2026, 11, 13) and set(calls[0].docs) == {"schedule", "recording"}


def test_a_transcript_file_named_with_the_date_joins_too_and_the_exchanges_own_timestamp_is_never_that_date():
    t = _row("transcript", date(2026, 11, 18), link="https://nsearchives.nseindia.com/corporate/ACME_18112026101500_Transcript_2026-11-13.pdf")
    assert len(S.group([_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6)), t])) == 1
    stamp = _row("transcript", date(2026, 11, 18), link="https://nsearchives.nseindia.com/corporate/ACME_13112026101500_Transcript.pdf")
    assert len(S.group([_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6)), stamp])) == 2     # 13112026101500 is the filing's stamp


def test_cards_are_never_joined_on_nearness_alone_nor_across_quarters():
    plain = _row("recording", date(2026, 11, 16), audio=["https://acme.in/ir/q2-call.mp3"])   # 3 days apart (within 1 day was always one call)
    assert len(S.group([_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6)), plain])) == 2
    other_q = _row("recording", date(2026, 11, 16), quarter="Q1 FY27", audio=["https://acme.in/ir/Concall-ACME-13112026.mp3"])
    assert len(S.group([_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6)), other_q])) == 2
    no_q = _row("recording", date(2026, 11, 16), quarter=None, audio=["https://acme.in/ir/Concall-ACME-13112026.mp3"])
    assert len(S.group([_row("schedule", date(2026, 11, 13), filed=date(2026, 11, 6), quarter=None), no_q])) == 2


# ------------------------------------------------------------------------------------------------ the page, from the database
from test_auth import app  # noqa: E402,F401  (fixtures)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)


@pytest.mark.integration
async def test_the_page_and_its_counts_mark_one_results_call_per_company_and_quarter(app):
    from datetime import timedelta
    today = date.today()
    r_day = today - timedelta(days=20)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_docs")
        for link, d in (("https://nsearchives.nseindia.com/corporate/ACME_a.pdf", r_day - timedelta(days=5)),
                        ("https://nsearchives.nseindia.com/corporate/ACME_b.pdf", r_day + timedelta(days=1))):
            await conn.execute("INSERT INTO concall_docs (link, symbol, kind, title, filed, call_date, earnings, status, tries, read_at) "
                               "VALUES ($1, 'ACME', 'schedule', 'call', $2, $2, true, 'read', 1, now())", link, d)
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                           "VALUES ('result', 'Acme results', 'ACME', 'Acme', 'NSE', 'https://example.com/acme-r', $1, 'Outcome of Board Meeting', true, "
                           "'acme-r-938') ON CONFLICT (dedupe) DO NOTHING", r_day)
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "   # not a results day
                           "VALUES ('result', 'Clarification', 'ACME', 'Acme', 'NSE', 'https://example.com/acme-c', $1, "
                           "'Clarification - Financial Results', true, 'acme-c-938') ON CONFLICT (dedupe) DO NOTHING", r_day - timedelta(days=6))
    await app.state.store.redis.delete("concall:cards:v2")
    from test_auth import new_client
    body = (await new_client(app).get("/api/concalls")).json()
    acme = sorted((x for x in body["items"] if x["symbol"] == "ACME"), key=lambda x: x["date"])
    assert [(x["resultsCall"], x["kind"]) for x in acme] == [(False, "Investor call"), (True, "Earnings call")]
    assert acme[1]["resultsDay"] == r_day.isoformat()
    assert body["resultsCalls"]["after"]["withTwoOrMore"] == 0 and body["resultsCalls"]["windowDays"] == 10
