"""Page-company cards (B3, 22 Dec 2026; OWN-AI's handover from B3's launch run: the bank's company questions that name no company, asked on a
company's page, fell to the data answer although FinLit holds the figures). With the page's company (card_for's page_symbol) and a question that
names no other company: dividends (COM-38), the 52-week range (COM-43, beta not held), insider trades (COM-32) and what foreign and domestic
institutions hold (COM-31), and the next results and record dates (COM-37). Every line with its source and date; never advice; None for anything FinLit does not hold."""
from __future__ import annotations

import pytest

from finlit.ask import cards, pagecards as PG
from test_ask import FakeGateway


@pytest.mark.parametrize("q, kind", [("What is the dividend yield and payout history?", "dividends"),
                                     ("How volatile is the stock (beta, 52-week range) compared with the market?", "range52"),
                                     ("Have insiders bought or sold shares recently?", "insiders"),
                                     ("Have FIIs or mutual funds been buying or selling this stock?", "holders"),
                                     ("What is its 52-week high and low?", "range52"), ("How much dividend does it pay?", "dividends")])
def test_page_questions_are_read(q, kind):
    assert PG.asks_page(q) == kind


@pytest.mark.parametrize("q", ["Which mutual funds hold the most of this stock?",                  # a fund-level list: not held
                               "What is the Nifty's dividend yield?", "Should I buy it for the dividend?", "Will insiders sell?",
                               "What is the promoter holding, and how much of it is pledged?",        # the holding card's (#2113)
                               # the bank's other questions with these words, asked on a company's page, are not about the page's company
                               "How much did foreign investors (FIIs) buy or sell this month?", "Who is buying when FIIs sell: domestic funds or retail?",
                               "Which stocks hit a 52-week high with above- average volume?",
                               "What is a mutual fund, and how is it different from buying stocks directly?",
                               "What did mutual funds buy and sell most last month?",
                               "How are REIT distributions taxed (interest, dividend, repayment of capital)?",
                               "How are dividends, interest and F&O profits taxed?", "What are the insider trading rules, including the trading window?"])
def test_what_is_not_held_or_not_these_cards_is_none(q):
    assert PG.asks_page(q) is None


RATIOS = {"latest": {"dividend_yield": {"value": 0.51, "unit": "%", "period": "TTM", "label": "Dividend yield"},
                     "dividend_payout": {"value": 18.52, "unit": "%", "period": "FY26", "label": "Dividend payout"}},
          "history": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"dividend_payout": [12.24, 14.48, 19.19, 16.98]}},
          "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
EVENTS = {"dividendsByFY": {"periods": ["FY24", "FY25", "FY26"], "dps": [5.0, 5.5, 6.0], "basis": "Declared for each financial year, adjusted for later splits and bonuses"},
          "dividendYieldTtm": 0.51, "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}}
STOCK = {"profile": {"name": "Reliance Industries Ltd"}, "quote": {"price": 1431.3, "high52": 1608.8, "low52": 1114.85, "asOf": "2026-12-18T10:08:33+05:30"}}


def gw_for(**extra):
    return FakeGateway({"/api/stocks/search-index": {"rows": [["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
                        "/api/stocks/RELIANCE": STOCK, "/api/stocks/RELIANCE/ratios": RATIOS, "/api/stocks/RELIANCE/events": EVENTS, **extra})


async def test_dividends_yield_payout_by_year_and_per_share_each_with_its_source():
    c = await PG.page_card(gw_for(), "What is the dividend yield and payout history?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[0] == "Reliance Industries Ltd (RELIANCE), the company of this page: dividends, from its FinLit company report:"
    assert lines[1] == "- Dividend yield: 0.51% (TTM) [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[2] == "- Dividend payout: 18.52% (FY26); earlier years FY23 12.24%, FY24 14.48%, FY25 19.19% [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[3] == ("- Dividend per share by financial year: FY24 ₹5, FY25 ₹5.5, FY26 ₹6 (declared for each financial year, adjusted for later "
                        "splits and bonuses) [FinLit company report, dividends · updated 17 Dec 2026]")
    assert c["kind"] == "page" and c["subject"] == {"kind": "company", "id": "RELIANCE"} and c["shared"] is False


async def test_the_52_week_range_says_plainly_that_beta_is_not_held():
    c = await PG.page_card(gw_for(), "How volatile is the stock (beta, 52-week range) compared with the market?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == "- 52-week range: ₹1,114.85 to ₹1,608.80; price ₹1,431.30 [FinLit quote · 18 Dec 2026, 10:08 am IST]"
    assert lines[2] == "- Beta, and the stock's moves against the market: not held by FinLit, so not shown [FinLit company report]"


INSIDER = {"symbol": "RELIANCE", "total": 2, "since": "2024-01-02", "note": "x", "rows": [
    {"person": "A Person", "category": "Promoter Group", "direction": "Buy", "shares": 120000, "valueRs": 171756000.0, "beforePct": 0.5, "afterPct": 0.52,
     "mode": "Market Purchase", "formName": "Form C (insider trading)", "filed": "2026-11-20", "tradeTo": "2026-11-18"},
    {"person": "B Person", "category": "Director", "direction": "Sell", "shares": 5000, "valueRs": None, "beforePct": None, "afterPct": None,
     "mode": "Market Sale", "formName": "Form C (insider trading)", "filed": "2026-10-02", "tradeTo": "2026-09-30"}]}


async def test_insider_trades_newest_first_with_the_form_and_filing_date():
    c = await PG.page_card(gw_for(**{"/api/insider/RELIANCE": INSIDER}), "Have insiders bought or sold shares recently?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == ("- 18 Nov 2026: A Person (Promoter Group) bought 1,20,000 shares, ₹17 Cr, Market Purchase; holding 0.5% to 0.52% "
                        "[Form C (insider trading), filed 20 Nov 2026]")
    assert lines[2] == "- 30 Sep 2026: B Person (Director) sold 5,000 shares, Market Sale [Form C (insider trading), filed 2 Oct 2026]"
    none = await PG.page_card(gw_for(**{"/api/insider/RELIANCE": {**INSIDER, "rows": [], "total": 0}}), "Have insiders bought or sold shares recently?", "RELIANCE")
    assert none is None                                                                           # nothing filed in FinLit's records: the written answer


OWN = {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026"], "asOf": "Jun 2026",
       "series": {"fii": [19.21, 18.65, 18.67, 17.2], "dii": [19.8, 20.1, 20.6, 21.19]},
       "latest": [{"key": "fii", "label": "Foreign institutions (FII)", "value": 17.2, "change1yPts": -2.01},
                  {"key": "dii", "label": "Domestic institutions (DII)", "value": 21.19, "change1yPts": 1.39}]}


async def test_fii_and_dii_holdings_with_the_quarter_and_year_changes_mutual_funds_named_inside_dii():
    c = await PG.page_card(gw_for(**{"/api/stocks/RELIANCE/ownership": OWN}), "Have FIIs or mutual funds been buying or selling this stock?", "RELIANCE")
    lines = c["text"].splitlines()
    assert lines[1] == "- Foreign institutions (FII): 17.2% of the shares (Jun 2026), down 1.47 points from Mar 2026 and down 2.01 points in a year [FinLit shareholding pattern · Jun 2026 filing]"
    assert lines[2] == "- Domestic institutions (DII): 21.19% of the shares (Jun 2026), up 0.59 points from Mar 2026 and up 1.39 points in a year [FinLit shareholding pattern · Jun 2026 filing]"
    assert lines[3] == "- Mutual funds are part of the domestic institutions; the shareholding pattern FinLit holds does not show them on their own [FinLit shareholding pattern]"


async def test_card_for_uses_the_page_company_only_when_the_question_names_none(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())

    class R:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    class Conn:
        async def fetchrow(self, *a):
            return None

        async def fetch(self, *a):
            return []

        async def fetchval(self, *a):
            return None

    class Pool:
        def acquire(self):
            return self

        async def __aenter__(self):
            return Conn()

        async def __aexit__(self, *a):
            return False

    class S:
        redis, pool = R(), Pool()

    gw = gw_for()
    c = await cards.card_for(S(), gw, "What is the dividend yield and payout history?", ["free"], page_symbol="RELIANCE")
    assert c["kind"] == "page" and c["subject"]["id"] == "RELIANCE"
    assert await cards.page_card(gw, "What is TCS's dividend yield?", "RELIANCE") is None          # another company named: never the page's
    other = await cards.card_for(S(), gw, "What is the dividend yield and payout history?", ["free"])   # no page company: never a page card
    assert other is None or other["kind"] != "page"
    companies._cache.update(at=0.0, names=[], symbols=set())


# ---------------------------------------------------------------------------------------------------- the dates (COM-37)
@pytest.mark.parametrize("q", ["When are the next results, and what is the record date for the dividend?", "When are the next results?",
                               "When will it announce its results?", "What is the record date for the dividend?", "Results date?",
                               "When is the board meeting for the quarterly results?", "When is the book closure for the dividend?",
                               "When is its results day?"])
def test_the_dates_are_read(q):
    assert PG.asks_page(q) == "dates"


@pytest.mark.parametrize("q", ["Will the results be good?", "What do you expect from the next results?", "Should I buy before the next results?",
                               "Will it beat estimates in the next results?", "Which companies announce results this week?",
                               "When is the results season?", "What is a record date?", "What does record date mean?",
                               "When is the Nifty's next results?", "Why did the results date move?", "How will the next results look?",
                               "What is the options market implying for the move on results day?",           # EST-20: a view, not a date
                               "How much does the stock move on the next results?"])
def test_a_view_of_the_results_or_the_dates_of_many_companies_are_not_the_dates_card(q):
    assert PG.asks_page(q) is None


def test_the_next_results_line_or_plainly_none_announced_with_the_last_held():
    from datetime import date
    src = "[FinLit results calendar, board meetings for results as announced to the exchanges]"
    assert PG.results_line(date(2027, 1, 16), None) == f"- Next results: board meeting on 16 Jan 2027 {src}"
    assert PG.results_line(None, date(2026, 10, 17)) == f"- Next results: no date announced yet; the last board meeting for results was on 17 Oct 2026 {src}"
    assert PG.results_line(None, None) == f"- Next results: no date announced yet {src}"


def frow(i, d, title, cat="Record Date", lead=""):
    return {"id": i, "item_date": d, "title": title, "lead": lead, "category": cat}


def test_the_dividend_record_date_still_to_come_from_the_company_filings():
    from datetime import date
    today = date(2026, 12, 22)
    rows = [frow(3, date(2026, 12, 18), "Record date for the purpose of Bonus is 05-Jan-2027."),
            frow(2, date(2026, 12, 15), "Board meeting held on December 15, 2026 declared Interim Dividend; the record date is December 30, 2026", "Dividend"),
            frow(1, date(2026, 8, 20), "Record date for the purpose of Dividend is 01-Sep-2026.")]
    q = "When are the next results, and what is the record date for the dividend?"
    assert PG.record_lines(rows, today, q) == ["- Record date for the dividend: 30 Dec 2026 [Exchange filing of 15 Dec 2026]"]
    # a record date with no dividend asked: every purpose, soonest first, each named
    assert PG.record_lines(rows, today, "When is the record date?") == ["- Record date (dividend): 30 Dec 2026 [Exchange filing of 15 Dec 2026]",
                                                                         "- Record date (bonus): 5 Jan 2027 [Exchange filing of 18 Dec 2026]"]


def test_no_record_date_to_come_says_so_with_the_most_recent_one_or_plainly_none():
    from datetime import date
    today = date(2026, 12, 22)
    q = "What is the record date for the dividend?"
    past = [frow(1, date(2026, 11, 2), "Record date for the purpose of Dividend is 14-Nov-2026."),
            frow(2, date(2026, 12, 10), "Board meeting held on 10 Dec 2026 declared an interim dividend", "Dividend")]   # no date in its words
    assert PG.record_lines(past, today, q) == ["- Record date for the dividend: none still to come in the company's exchange filings of the last 120 days "
                                                "FinLit holds; the most recent was 14 Nov 2026 [Exchange filing of 2 Nov 2026]"]
    assert PG.record_lines([], today, q) == ["- Record date for the dividend: none still to come in the company's exchange filings of the last 120 days "
                                              "FinLit holds [Exchange filings]"]


class DatesConn:
    """feed_items as the dates card reads it: the results calendar's next and last dates, and the company's filings."""
    def __init__(self, nxt=None, last=None, rows=()):
        self.nxt, self.last, self.rows, self.calls = nxt, last, list(rows), []

    async def fetchval(self, sql, *a):
        self.calls.append((sql, a))
        return self.nxt if "min(item_date)" in sql else self.last

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        return self.rows


class DatesStore:
    def __init__(self, conn):
        self.conn = conn
        self.pool = self

    def acquire(self):
        return self

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


async def test_the_dates_card_for_the_page_company(monkeypatch):
    from datetime import date
    from finlit import calendars
    monkeypatch.setattr(calendars, "today_ist", lambda: date(2026, 12, 22))
    conn = DatesConn(nxt=date(2027, 1, 16), rows=[frow(1, date(2026, 12, 15), "Record date for the purpose of Dividend is 30-Dec-2026.")])
    c = await PG.page_card(gw_for(), "When are the next results, and what is the record date for the dividend?", "RELIANCE", DatesStore(conn))
    assert c["text"].splitlines() == [
        "Reliance Industries Ltd (RELIANCE), the company of this page: its dates, from FinLit's results calendar and its exchange filings:",
        "- Next results: board meeting on 16 Jan 2027 [FinLit results calendar, board meetings for results as announced to the exchanges]",
        "- Record date for the dividend: 30 Dec 2026 [Exchange filing of 15 Dec 2026]"]
    assert c["pages"] == [{"to": "/stocks/RELIANCE", "label": "RELIANCE company report"}, {"to": "/results", "label": "Results calendar"}]
    assert c["kind"] == "page" and c["shared"] is False and c["subject"] == {"kind": "company", "id": "RELIANCE"}
    # the company's own rows only, from today on for the next results
    assert all(a[0] == "RELIANCE" for _, a in conn.calls) and conn.calls[0][1][2] == date(2026, 12, 22)
    # only the results asked: the filings are not read
    conn2 = DatesConn(nxt=None, last=date(2026, 10, 17))
    c2 = await PG.page_card(gw_for(), "When are the next results?", "RELIANCE", DatesStore(conn2))
    assert c2["text"].splitlines()[1:] == ["- Next results: no date announced yet; the last board meeting for results was on 17 Oct 2026 "
                                           "[FinLit results calendar, board meetings for results as announced to the exchanges]"]
    assert len(conn2.calls) == 2
    # no store (a caller without the app's): no dates card; another company named: never the page's
    assert await PG.page_card(gw_for(), "When are the next results?", "RELIANCE") is None
    assert await PG.page_card(gw_for(), "When are TCS's next results?", "RELIANCE", DatesStore(DatesConn())) is None


async def test_card_for_gives_the_dates_card_on_a_company_page(monkeypatch):
    from datetime import date
    from finlit import calendars
    from finlit.ask import companies
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setattr(calendars, "today_ist", lambda: date(2026, 12, 22))
    companies._cache.update(at=0.0, names=[], symbols=set())

    class R:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    s = DatesStore(DatesConn(nxt=date(2027, 1, 16), rows=[frow(1, date(2026, 12, 15), "Record date for the purpose of Dividend is 30-Dec-2026.")]))
    s.redis = R()
    c = await cards.card_for(s, gw_for(), "When are the next results, and what is the record date for the dividend?", ["free"], page_symbol="RELIANCE")
    assert c["kind"] == "page" and "board meeting on 16 Jan 2027" in c["text"] and "30 Dec 2026" in c["text"]


# ---------------------------------------------------------------------------------------------------- the last earnings call (COM-29)
@pytest.mark.parametrize("q, topic", [("What did management say about demand on the last earnings call?", "demand"),
                                      ("What did they say about margins in the concall?", "margins"),
                                      ("What did management say about expected demand on the call?", "demand"),
                                      ("What guidance did management talk about on its latest earnings call?", "guidance"),
                                      ("What did management say about capex on the conference call?", "capex"),
                                      ("What risks did management mention on the results call?", "risks")])
def test_the_last_call_questions_are_read_with_their_topic(q, topic):
    assert PG.asks_page(q) == "call" and PG.call_topic(q) == topic


@pytest.mark.parametrize("q", ["Should I trust what management said about demand on the call?", "Why did management sound worried about demand on the call?",
                               "What did management say on the last call?",                                  # no topic: not a section to quote
                               "What did the Nifty companies say about demand on their calls?",
                               "What did management of the top three FMCG companies say about rural demand in their latest earnings calls? "
                               "Quote them with the date.",                                                  # M6-24: many companies
                               "What do call options say about demand?", "Is demand good for the stock?"])
def test_a_judgement_many_companies_or_no_topic_is_not_the_call_card(q):
    assert PG.asks_page(q) is None


ARTICLE = {"sections": {
    "overview": [{"point": "A strong quarter", "page": 2, "quote": "we had a strong quarter across our businesses"}],
    "demand": [{"point": "Rural demand is recovering", "page": 4, "quote": "rural demand has started to recover in the last two months"},
               {"point": "Urban demand steady", "page": "5", "quote": "  urban demand remains   steady  "},
               {"point": "Too short", "page": 5, "quote": "demand is fine"},                                 # under four words: never quoted
               {"point": "Same again", "page": 6, "quote": "Rural demand has started to recover in the last two months"},   # the same words
               {"point": "Not on its page", "page": 4, "quote": "export demand doubled in every market we serve"}],    # fails the page check
    "guidance": [{"point": "Volume growth guided", "page": 7, "quote": "we expect volume growth of 6 to 8% in FY27"},
                 {"point": "Margin band", "page": 8, "quote": "EBITDA margin should stay in the 20 to 22% band"}]}}
PAGES = ["Cover page", "We had a strong quarter across our businesses.", "Safe harbour.",
         "Sanjiv: Rural demand has started to recover in the last two months, and we see it broadening.",
         "On cities, urban demand remains steady. Demand is fine.", "Rural demand has started to recover in the last two months",
         "Guidance: we expect volume growth of 6 to 8% in FY27.", "EBITDA margin should stay in the 20 to 22% band."]
CALL = {"link": "https://example.com/t.pdf", "filed": "2026-11-12", "article": ARTICLE, "pages": PAGES}


def test_the_call_quotes_are_the_transcript_words_with_page_and_date():
    call = CALL
    assert PG.call_lines(call, "demand") == [
        "- “rural demand has started to recover in the last two months” (page 4) [Call transcript filed 12 Nov 2026]",
        "- “urban demand remains steady” (page 5) [Call transcript filed 12 Nov 2026]",
        "- “we expect volume growth of 6 to 8% in FY27” (page 7) [Call transcript filed 12 Nov 2026]"]          # the tracker's guidance point on volumes
    assert PG.call_lines(call, "margins") == ["- The last earnings call FinLit has read (transcript filed 12 Nov 2026) has no point on margins and costs "
                                              "checked on its page [FinLit's checked article of the call transcript]"]
    assert PG.call_lines(None, "demand") == ["- FinLit has not read an earnings call of this company yet, so there is nothing to quote on demand "
                                             "[FinLit's checked article of the call transcripts]"]
    # the article's own summary lines are never shown
    assert not any("Rural demand is recovering" in x for x in PG.call_lines(call, "demand"))


def test_a_quote_not_on_its_cited_page_is_never_shown():
    shown = "\n".join(PG.call_lines(CALL, "demand"))
    assert "export demand doubled" not in shown                     # on no page of the transcript
    moved = {"sections": {"demand": [{"point": "x", "page": 2, "quote": "urban demand remains steady"}]}}    # on page 5, cited as page 2
    assert PG.call_lines(dict(CALL, article=moved), "demand") == [
        "- The last earnings call FinLit has read (transcript filed 12 Nov 2026) has no point on demand checked on its page "
        "[FinLit's checked article of the call transcript]"]
    assert PG.call_lines(dict(CALL, pages=[]), "demand")[0].startswith("- The last earnings call FinLit has read")   # no pages held: nothing shown


class CallConn:
    def __init__(self, row):
        self.row, self.calls = row, []

    async def fetchrow(self, sql, *a):
        self.calls.append((sql, a))
        return self.row


async def test_the_call_card_for_the_page_company():
    from datetime import date
    conn = CallConn({"link": "https://example.com/t.pdf", "filed": date(2026, 11, 12), "article": ARTICLE, "pages": PAGES})
    c = await PG.page_card(gw_for(), "What did management say about demand on the last earnings call?", "RELIANCE", DatesStore(conn))
    lines = c["text"].splitlines()
    assert lines[0] == ("Reliance Industries Ltd (RELIANCE), the company of this page: what management said about demand in its last earnings call FinLit "
                        "has read (transcript filed 12 Nov 2026), in the transcript's own words, each found on its page:")
    assert lines[1] == "- “rural demand has started to recover in the last two months” (page 4) [Call transcript filed 12 Nov 2026]"
    assert conn.calls[0][1] == ("RELIANCE",) and "kind = 'Call transcript'" in conn.calls[0][0] and "status = 'ok'" in conn.calls[0][0]
    assert c["sources"] == ["search_documents"] and c["shared"] is False
    none = await PG.page_card(gw_for(), "What did management say about demand on the last earnings call?", "RELIANCE", DatesStore(CallConn(None)))
    assert none["text"].splitlines() == ["Reliance Industries Ltd (RELIANCE), the company of this page: what management said about demand in its last "
                                         "earnings call FinLit has read:",
                                         "- FinLit has not read an earnings call of this company yet, so there is nothing to quote on demand "
                                         "[FinLit's checked article of the call transcripts]"]
    assert await PG.page_card(gw_for(), "What did management say about demand on the last earnings call?", "RELIANCE") is None    # no store


# ---------------------------------------------------------------------------------------------------- the dates, on the real tables
from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, make_settings, store  # noqa: E402,F401  (fixtures)


async def test_the_dates_are_read_from_the_results_calendar_and_the_company_filings_only(app):  # noqa: F811
    from datetime import date
    from finlit.calendars import SOURCE_RESULTS
    today = date(2026, 12, 22)
    async with app.state.store.pool.acquire() as conn:
        rows = [("result", "Pgd Ltd: board meeting for results", "PGDATES", SOURCE_RESULTS, None, date(2026, 10, 17), "Results date", "", "pgd-r1"),
                ("result", "Pgd Ltd: board meeting for results", "PGDATES", SOURCE_RESULTS, None, date(2027, 1, 16), "Results date", "", "pgd-r2"),
                ("result", "Pgd Ltd: board meeting for results", "PGDATES", SOURCE_RESULTS, None, date(2027, 4, 20), "Results date", "", "pgd-r3"),
                ("result", "Other Ltd: board meeting for results", "PGOTHER", SOURCE_RESULTS, None, date(2026, 12, 28), "Results date", "", "pgd-r4"),
                ("news", "Record date for the purpose of Dividend is 30-Dec-2026.", "PGDATES", "Exchange filing", "https://example.com/pgd1.pdf",
                 date(2026, 12, 15), "Record Date", "", "pgd-f1"),
                ("news", "Record date for the purpose of Dividend is 26-Dec-2026.", "PGOTHER", "Exchange filing", "https://example.com/pgd2.pdf",
                 date(2026, 12, 16), "Record Date", "", "pgd-f2"),
                ("news", "Record date for the purpose of Dividend is 01-Jun-2026.", "PGDATES", "Exchange filing", "https://example.com/pgd3.pdf",
                 date(2026, 5, 20), "Record Date", "", "pgd-f3"),                    # older than the 120 days read
                ("news", "Outcome of board meeting", "PGDATES", "Exchange filing", "https://example.com/pgd4.pdf", date(2026, 12, 10),
                 "Board Meeting", "the Board fixed the record date as December 24, 2026 for the interim dividend", "pgd-f4")]   # not a record-date filing
        for kind, title, sym, src, link, d, cat, lead, key in rows:
            await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, lead, auto, dedupe) "
                               "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, true, $10) ON CONFLICT (dedupe) DO NOTHING",
                               kind, title, sym, sym.title() + " Ltd", src, link, d, cat, lead or None, key)
    lines = await PG.dates_lines(app.state.store, "PGDATES", "When are the next results, and what is the record date for the dividend?", today)
    assert lines == ["- Next results: board meeting on 16 Jan 2027 [FinLit results calendar, board meetings for results as announced to the exchanges]",
                     "- Record date for the dividend: 30 Dec 2026 [Exchange filing of 15 Dec 2026]"]
    none = await PG.dates_lines(app.state.store, "PGNONE", "When are the next results, and what is the record date for the dividend?", today)
    assert none == ["- Next results: no date announced yet [FinLit results calendar, board meetings for results as announced to the exchanges]",
                    "- Record date for the dividend: none still to come in the company's exchange filings of the last 120 days FinLit holds [Exchange filings]"]
    after = await PG.dates_lines(app.state.store, "PGDATES", "When are the next results?", date(2027, 5, 1))
    assert after == ["- Next results: no date announced yet; the last board meeting for results was on 20 Apr 2027 "
                     "[FinLit results calendar, board meetings for results as announced to the exchanges]"]


async def test_the_last_call_is_the_newest_checked_call_article_of_the_company(app):  # noqa: F811
    import json
    from datetime import date
    async with app.state.store.pool.acquire() as conn:
        for link, sym, kind, filed, status in (("https://example.com/pgc-old.pdf", "PGCALL", "Call transcript", date(2026, 8, 10), "ok"),
                                               ("https://example.com/pgc-new.pdf", "PGCALL", "Call transcript", date(2026, 11, 12), "ok"),
                                               ("https://example.com/pgc-failed.pdf", "PGCALL", "Call transcript", date(2026, 12, 1), "failed"),
                                               ("https://example.com/pgc-ppt.pdf", "PGCALL", "Investor presentation", date(2026, 12, 2), "ok"),
                                               ("https://example.com/pgc-other.pdf", "PGOTHER", "Call transcript", date(2026, 12, 3), "ok")):
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, filed, pages) VALUES ($1, $2, $3, $4, $5::jsonb) "
                               "ON CONFLICT (link) DO UPDATE SET pages = EXCLUDED.pages", link, sym, kind, filed, json.dumps(PAGES))
            await conn.execute("INSERT INTO doc_articles (link, symbol, kind, filed, status, article) VALUES ($1, $2, $3, $4, $5, $6::jsonb) "
                               "ON CONFLICT (link) DO UPDATE SET article = EXCLUDED.article, status = EXCLUDED.status", link, sym, kind, filed, status,
                               json.dumps(ARTICLE))
    got = await PG.last_call(app.state.store, "PGCALL")
    assert got["link"] == "https://example.com/pgc-new.pdf" and got["filed"] == "2026-11-12" and got["article"]["sections"]["demand"]
    assert got["pages"] == PAGES
    assert PG.call_lines(got, "demand")[0] == "- “rural demand has started to recover in the last two months” (page 4) [Call transcript filed 12 Nov 2026]"
    assert await PG.last_call(app.state.store, "PGNONE") is None


# ---------------------------------------------------------------------------------------------------- the last call, asked without "call" (item 2)
@pytest.mark.parametrize("q, topics", [("What guidance did management give for revenue and margins?", ["guidance", "margins"]),    # EST-16
                                       ("What is the company's capex plan for the next three years, and how will it be funded?", ["capex"]),   # COM-17
                                       ("What are the main risks to this company's business?", ["risks"]),                       # COM-41
                                       ("What is management's guidance?", ["guidance"])])
def test_guidance_capex_plans_and_risks_are_the_call_card(q, topics):
    assert PG.asks_page(q) == "call" and PG.call_topics(q) == topics


@pytest.mark.parametrize("q", ["Is unsecured retail lending (personal loans, credit cards) a risk?", "What are the risks of investing in small caps?",
                               "How does the company's guidance compare with what analysts expect?",          # EST-19: estimates FinLit does not hold
                               "What capex plans do the top five cement companies have?", "Should I trust management's guidance?"])
def test_other_guidance_or_risk_questions_are_not_the_call_card(q):
    assert PG.asks_page(q) is None


ARTICLE2 = {"sections": {
    "guidance": [{"point": "Revenue growth guided", "page": 7, "quote": "we expect volume growth of 6 to 8% in FY27"}],
    "margins": [{"point": "Margin band", "page": 8, "quote": "EBITDA margin should stay in the 20 to 22% band"}],
    "capex": [{"point": "New plant", "page": 3, "quote": "we will commission the new plant at Dahej by March 2028"}],
    "risks": [{"point": "Input costs", "page": 2, "quote": "volatility in crude-linked input costs remains the key risk"}]}}
PAGES2 = ["Cover", "Volatility in crude-linked input costs remains the key risk for us.", "We will commission the new plant at Dahej by March 2028.",
          "x", "x", "x", "Guidance: we expect volume growth of 6 to 8% in FY27.", "EBITDA margin should stay in the 20 to 22% band."]
CALL2 = {"link": "https://example.com/t2.pdf", "filed": "2026-11-12", "article": ARTICLE2, "pages": PAGES2}


def test_guidance_and_margins_quotes_both_sections_and_the_title_names_both():
    lines = PG.call_lines(CALL2, ["guidance", "margins"], "What guidance did management give for revenue and margins?")
    assert lines == ["- “we expect volume growth of 6 to 8% in FY27” (page 7) [Call transcript filed 12 Nov 2026]",
                     "- “EBITDA margin should stay in the 20 to 22% band” (page 8) [Call transcript filed 12 Nov 2026]"]
    assert PG.topic_words(["guidance", "margins"]) == "guidance and the outlook and margins and costs"


def test_a_capex_plan_says_plainly_when_the_call_does_not_speak_of_its_funding():
    q = "What is the company's capex plan for the next three years, and how will it be funded?"
    assert PG.call_lines(CALL2, ["capex"], q) == [
        "- “we will commission the new plant at Dahej by March 2028” (page 3) [Call transcript filed 12 Nov 2026]",
        "- How it is funded: none of these points of that call speaks of it [FinLit's checked article of the call transcript]"]
    funded = dict(CALL2, article={"sections": {"capex": [{"point": "x", "page": 3, "quote": "the new plant at Dahej will be funded through internal accruals"}]}},
                  pages=["Cover", "x", "The new plant at Dahej will be funded through internal accruals."])
    assert PG.call_lines(funded, ["capex"], q) == ["- “the new plant at Dahej will be funded through internal accruals” (page 3) [Call transcript filed 12 Nov 2026]"]
    # funding not asked: no funding line
    assert len(PG.call_lines(CALL2, ["capex"], "What is the company's capex plan?")) == 1


async def test_the_risks_card_for_the_page_company():
    from datetime import date
    conn = CallConn({"link": "https://example.com/t2.pdf", "filed": date(2026, 11, 12), "article": ARTICLE2, "pages": PAGES2})
    c = await PG.page_card(gw_for(), "What are the main risks to this company's business?", "RELIANCE", DatesStore(conn))
    assert c["text"].splitlines() == [
        "Reliance Industries Ltd (RELIANCE), the company of this page: what management said about risks and challenges in its last earnings call "
        "FinLit has read (transcript filed 12 Nov 2026), in the transcript's own words, each found on its page:",
        "- “volatility in crude-linked input costs remains the key risk” (page 2) [Call transcript filed 12 Nov 2026]"]
@pytest.mark.parametrize("q", ["What is Adani's dividend yield and payout history?", "Have insiders bought or sold Tata's shares recently?",
                               "What is HDFC’s dividend yield?"])
async def test_a_company_the_index_does_not_resolve_is_never_answered_for_the_page_company(q):
    # B3's check layer (22 Dec): "Adani's" names a company FinLit's index does not resolve on its own; the page's company must not answer it
    assert PG.asks_page(q) is not None
    assert await PG.page_card(gw_for(), q, "RELIANCE") is None


async def test_the_page_company_own_words_still_get_the_card():
    for q in ("What is the company's dividend yield and payout history?", "What is the bank's dividend yield?", "What is its dividend yield?"):
        assert await PG.page_card(gw_for(), q, "RELIANCE") is not None, q


def test_plural_possessives_of_holders_are_not_another_company():
    assert not PG.OTHER_NAME.search("What is the FIIs' stake in this stock?") and not PG.OTHER_NAME.search("Have DIIs’ holdings risen in this stock?")


@pytest.mark.parametrize("q", ["What guidance did the RBI give on rates?", "What guidance does SEBI give on mutual fund risk?",
                               "What did the RBI governor say about inflation on the call?", "What did the finance minister say about demand on the call?",
                               "What is the government's guidance on the fiscal deficit?", "What did the Fed say about demand on its last call?"])
def test_a_regulator_or_the_government_is_never_the_page_company_management(q):
    # B3's check layer (22 Dec): what a regulator, the government or a central bank says is not the page company's call
    assert PG.asks_page(q) is None
@pytest.mark.parametrize("q", ["What is Adani's dividend yield and payout history?", "Have insiders bought or sold Tata's shares recently?",
                               "What is HDFC’s dividend yield?"])
async def test_a_company_the_index_does_not_resolve_is_never_answered_for_the_page_company(q):
    # B3's check layer (22 Dec): "Adani's" names a company FinLit's index does not resolve on its own; the page's company must not answer it
    assert PG.asks_page(q) is not None
    assert await PG.page_card(gw_for(), q, "RELIANCE") is None


async def test_the_page_company_own_words_still_get_the_card():
    for q in ("What is the company's dividend yield and payout history?", "What is the bank's dividend yield?", "What is its dividend yield?"):
        assert await PG.page_card(gw_for(), q, "RELIANCE") is not None, q


def test_plural_possessives_of_holders_are_not_another_company():
    assert not PG.OTHER_NAME.search("What is the FIIs' stake in this stock?") and not PG.OTHER_NAME.search("Have DIIs’ holdings risen in this stock?")
