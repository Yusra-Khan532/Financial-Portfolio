"""The held-items rung (ask/held.py) and the one owner table (ask/owners.py): OWN-AI, 27 Dec 2026, on the coordinator's ten rules.

An invented company, Kestrel Forge Ltd (KESTREL), with served filings, news, corporate actions and insider trades. No database."""

from __future__ import annotations

import asyncio
import time
from datetime import date

import pytest

from finlit.ask import held as H
from finlit.ask.owners import held_kind, owner

TODAY = date(2026, 12, 27)
CO = "Kestrel Forge Ltd"
LINK = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/k{}.pdf"


def F(i, d, title, line="", kind="news", category="", line_kind=None, topic=None, source=H.FILING, summary=""):
    return {"id": i, "kind": kind, "title": title, "symbol": "KESTREL", "company": CO, "source": source, "link": LINK.format(i), "date": d,
            "category": category, "summary": summary, "topic": topic, "line": line, "lineKind": line_kind}


FEED = [
    F(1, "2027-02-10", "Kestrel Forge results", kind="result", source=H.CALENDAR),
    F(2, "2026-12-20", "Credit Rating", "Credit rating: CARE AA, reaffirmed", category="Credit Rating", line_kind="Credit rating", topic="rating"),
    F(3, "2026-11-02", "Resignation of Statutory Auditor", "Resignation of statutory auditor M/s Lark & Co due to pre-occupation in other assignments",
      category="Change in Auditors", line_kind="Auditor change", topic="people"),
    F(4, "2026-10-15", "Appointment of Mr. R. Iyer as Chief Financial Officer", "Appointment of Chief Financial Officer",
      category="Change in Management", line_kind="Management change", topic="people"),
    F(5, "2026-09-30", "Order passed by NCLT in the matter of its wholly owned subsidiary Kestrel Rail Pvt Ltd",
      "NCLT order on wholly owned subsidiary Kestrel Rail", category="Insolvency and Bankruptcy", line_kind="Insolvency", topic="legal"),
    F(6, "2026-08-01", "Notice of 31st Annual General Meeting", "General meeting on 14 Aug 2026", category="AGM", line_kind="General meeting",
      topic="meetings"),
    F(7, "2026-12-22", "Kestrel Forge wins rail axle order", source="Business Daily", kind="news"),
]
EVENTS = {"actions": [{"date": "2025-06-12", "type": "bonus", "title": "Bonus 1:1", "ratio": "1:1"},
                      {"date": "2026-07-30", "type": "final_dividend", "title": "Final dividend", "amount": 4.5}]}
INSIDER = {"rows": [
    {"person": "Asha Rao", "category": "Promoter Group", "promoter": True, "how": "pledge", "direction": "disposed", "shares": 200000,
     "valueRs": 30000000, "tradeTo": "2026-12-10", "filed": "2026-12-12", "afterPct": 12.4, "company": CO, "link": LINK.format(90)},
    {"person": "Vikram Rao", "category": "Promoter", "promoter": True, "how": "sale", "direction": "disposed", "shares": 50000,
     "valueRs": 7500000, "tradeTo": "2026-11-20", "filed": "2026-11-22", "afterPct": 20.1, "company": CO, "link": LINK.format(91)}],
    "since": "2025-04-01"}


class GW:
    def __init__(self, feed=FEED, events=EVENTS, insider=INSIDER, fail=(), filings=None):
        self.feed, self.events, self.insider, self.fail, self.filings, self.calls = feed, events, insider, set(fail), filings or {}, []

    async def json(self, path, params=None):
        self.calls.append(path)
        if any(path.startswith(f) for f in self.fail):
            raise RuntimeError("down")
        if path == "/api/feed":
            return {"items": self.feed}
        if path.endswith("/events"):
            return self.events
        if path.startswith("/api/insider/"):
            return self.insider
        if path.startswith("/api/filings/"):
            fid = path.split("/")[3]
            if fid in self.filings:
                return {"text": self.filings[fid]}
            raise RuntimeError("404")
        raise AssertionError(path)


def ask(q, gw=None):
    return asyncio.run(H.answer(gw or GW(), q, "KESTREL", time.monotonic() + 5, today=TODAY, names=[CO, "Kestrel Forge", "KESTREL"]))


# ---------------------------------------------------------------- the one owner table (rule 10)

TAKES = [
    ("What is X's credit rating?", "rating"), ("Has X's rating been downgraded?", "rating"), ("Which agency rates X?", "rating"),
    ("Has X's auditor resigned?", "auditor"), ("Who is X's new CFO?", "people"), ("Did X's CEO quit?", "people"),
    ("Is there an NCLT case against X?", "legal"), ("Has SEBI penalised X?", "legal"), ("When is X's AGM?", "agm"),
    ("When is X's next board meeting?", "board"), ("When are X's results?", "results_date"), ("What is the record date for X's dividend?", "record_date"),
    ("Did X announce a bonus?", "action"), ("When did X last split its shares?", "action"), ("Is X doing a buyback?", "action"),
    ("Did X's promoters sell shares?", "insider"), ("Who bought X shares recently, insiders?", "insider"), ("Any news on X this week?", "news"),
    ("What did X file today?", "news"), ("What is the latest announcement from X?", "news"),
    # Hinglish
    ("X ka auditor kyun gaya?", "auditor"), ("X ke promoters ne shares beche?", "insider"), ("X ki AGM kab hai?", "agm"),
    ("X ke results kab aayenge?", "results_date"),
]
NEAR = [   # (question, companies named): never the held rung's
    ("How does news affect X's share price?", 1), ("Why did X fall after its results?", 1), ("Is X a good buy after the rating upgrade?", 1),
    ("What does a credit rating mean?", 0), ("How do credit rating agencies work?", 0), ("What is a record date?", 0),
    ("What happens at an AGM?", 0), ("What is X's dividend yield?", 1), ("How much dividend has X paid over 5 years?", 1),
    ("What are X's revenue and profit?", 1), ("Who are X's biggest shareholders?", 1), ("How much have promoters pledged in X?", 1),
    ("What did X's management say about margins?", 1), ("What is X's guidance for FY27?", 1), ("Should I sell X before the AGM?", 1),
    ("What is insider trading?", 0), ("Which companies got rating upgrades this week?", 0), ("What news moved the market today?", 0),
    ("Who are X's directors?", 1), ("What does X do?", 1), ("Why is X down today?", 1), ("Did promoters increase their stake in X?", 1),
]


@pytest.mark.parametrize("q,kind", TAKES)
def test_each_held_shape_has_the_held_rung_as_its_one_owner(q, kind):
    assert held_kind(q) == kind and owner(q, 1) == "held"


@pytest.mark.parametrize("q,n", NEAR)
def test_each_near_miss_is_never_the_held_rung_s(q, n):
    assert owner(q, n) == "explainer"


def test_the_holders_and_document_rungs_never_claim_a_held_shape():
    from finlit.ask import ladder as L
    for q, _ in TAKES:
        assert not L.holders_ask(q, ["KESTREL"]), q


def test_a_run_of_tabs_is_read_fast_and_the_same():
    t = time.monotonic()
    held_kind("what is\t" + "\t\t" * 5000 + "rating")
    assert time.monotonic() - t < 1.0
    assert held_kind("When\t\tis X's\t\tAGM?") == held_kind("When is X's AGM?") == "agm"


# ---------------------------------------------------------------- rule 1 and 2: only what the held text says; Yes only when filed

def test_a_rating_is_quoted_as_filed_and_no_direction_is_read_into_it():
    got = ask("What is Kestrel Forge's credit rating?")
    assert got["text"].startswith(f'The newest credit-rating filing FinLit holds about {CO}, of 20 Dec 2026, says: "Credit rating: CARE AA, reaffirmed".')
    got = ask("Has Kestrel Forge's rating been downgraded?")["text"]
    assert not got.startswith("Yes") and "downgraded" not in got


def test_a_rating_filing_whose_held_text_gives_no_rating_says_so_and_quotes_the_filing_when_kept():
    feed = [F(2, "2026-12-20", "Credit Rating", "", category="Credit Rating", line_kind="Credit rating", topic="rating")]
    got = ask("Has Kestrel Forge's rating been downgraded?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest credit-rating filing FinLit holds about {CO}, of 20 Dec 2026, is titled "Credit Rating"; the text FinLit '
                          "holds doesn't give the rating.")
    fid = H._filing_id(LINK.format(2))
    gw = GW(feed=feed, filings={fid: "Dear Sir. ICRA has downgraded the long-term rating to ICRA A+ (Stable). Kindly take note."})
    got = ask("Has Kestrel Forge's rating been downgraded?", gw)["text"]
    assert got.startswith(f"The newest credit-rating filing FinLit holds about {CO} is of 20 Dec 2026. The filing's text reads: "
                          '"ICRA has downgraded the long-term rating to ICRA A+ (Stable)".')
    assert "Yes" not in got


def test_an_auditor_resignation_is_quoted_with_the_reason_only_as_filed():
    got = ask("Has Kestrel Forge's auditor resigned?")["text"]
    assert got.startswith(f'The newest filing FinLit holds for {CO} that names an auditor, of 2 Nov 2026, says: "Resignation of Statutory Auditor".') and "Yes" not in got
    got = ask("Kestrel Forge ka auditor kyun gaya?")["text"]
    assert 'It gives this reason: "due to pre-occupation in other assignments".' in got


def test_an_appointment_is_quoted_never_told_as_a_resignation():
    got = ask("Did Kestrel Forge's CFO resign?")["text"]
    assert got.startswith(f'The newest filing FinLit holds for {CO} that names a CFO, of 15 Oct 2026, says: "Appointment of Mr. R. Iyer as Chief Financial Officer".')
    assert "Yes" not in got and "resign" not in got.lower()


def test_a_why_without_a_filed_reason_says_the_filing_gives_none():
    got = ask("Why did Kestrel Forge appoint a new CFO?")["text"]
    assert "The filing FinLit holds gives no reason." in got


# ---------------------------------------------------------------- rule 3: absence, and a failed read

def test_nothing_held_names_the_sources_and_their_newest_date_and_cases_add_court_records():
    feed = [x for x in FEED if x["lineKind"] != "Insolvency"]
    got = ask("Is there an NCLT case against Kestrel Forge?", GW(feed=feed))["text"]
    assert got == (f"FinLit's copy of {CO}'s exchange filings and news (newest item 22 Dec 2026) holds no legal or regulatory item. "
                   "FinLit reads exchange filings and news, not court records.")
    assert "there is none" not in got.lower()


def test_a_failed_read_is_said_to_have_failed():
    got = ask("What is Kestrel Forge's credit rating?", GW(fail=["/api/feed"]))["text"]
    assert "couldn't read" in got and "holds no" not in got
    got = ask("Did Kestrel Forge's promoters sell shares?", GW(fail=["/api/insider"]))["text"]
    assert "couldn't read" in got


# ---------------------------------------------------------------- rule 4 and 5: dates first, windows, past dates

def test_this_week_means_its_window_and_then_the_newest_older_item():
    feed = [x for x in FEED if x["id"] not in (2, 7)]
    got = ask("Any news on Kestrel Forge this week?", GW(feed=feed))["text"]
    assert got.startswith(f"FinLit holds no filing or news item from {CO} in the last 7 days (newest item read 2 Nov 2026).")
    assert "The newest one before that:\n- 2 Nov 2026:" in got


def test_a_past_agm_is_told_as_past_and_no_next_date_is_said():
    got = ask("When is Kestrel Forge's AGM?")["text"]
    assert got.startswith(f"FinLit holds no coming general meeting date for {CO}. The last one was 14 Aug 2026 (past)")


def test_the_next_results_date_comes_from_the_calendar():
    got = ask("When are Kestrel Forge's results?")["text"]
    assert got.startswith(f"{CO}'s next results are listed for 10 Feb 2027, by the results calendar FinLit reads")


def test_a_past_bonus_is_told_as_past_with_its_ex_date():
    got = ask("Did Kestrel Forge announce a bonus?")["text"]
    assert "ex-date 12 Jun 2025 (past)" in got and "Bonus 1:1, ratio 1:1" in got


# ---------------------------------------------------------------- rule 6 and 7: sources, subsidiaries

def test_a_news_item_is_its_publisher_s_and_a_filing_the_company_s():
    got = ask("What is the latest news on Kestrel Forge?")["text"]
    assert got.startswith("On 22 Dec 2026, Business Daily reported: Kestrel Forge wins rail axle order. Source: ")
    assert f"Earlier:\n- 20 Dec 2026: {CO} said in an exchange filing: Credit rating: CARE AA, reaffirmed." in got


def test_a_subsidiary_s_matter_is_said_to_be_the_subsidiary_s():
    got = ask("Is there an NCLT case against Kestrel Forge?")["text"]
    assert "(the filing is about its wholly owned subsidiary, not the company itself)" in got
    assert "FinLit reads" not in got


# ---------------------------------------------------------------- rule 8 and 9: insider trades, no motive, no advice

def test_insider_trades_carry_person_category_kind_value_and_date_and_a_pledge_is_not_a_sale():
    got = ask("Did Kestrel Forge's promoters sell shares?")["text"]
    assert got.startswith(f"{CO}'s newest sale by a promoter in FinLit's copy of its insider-trade filings was filed on 22 Nov 2026. "
                          "A newer filing, of 12 Dec 2026, is a pledge, not a sale.")
    assert "- filed 22 Nov 2026: Vikram Rao (Promoter), a sale, 50,000 shares, worth ₹0.75 crore, traded 20 Nov 2026" in got
    got = ask("Who bought Kestrel Forge shares recently, insiders?")["text"]
    assert got.startswith(f"FinLit's copy of {CO}'s insider-trade filings (read from 1 Apr 2025) holds no purchase in the last 31 days.")
    assert "- filed 12 Dec 2026: Asha Rao (Promoter Group), a pledge, 200,000 shares, worth ₹3.00 crore, traded 10 Dec 2026" in got
    for word in ("suspicious", "signal", "bearish", "bullish", "buy", "should"):
        assert word not in got.lower().replace("buyback", "")


def test_no_reply_links_an_item_to_the_price_or_advises():
    for q, _ in TAKES:
        got = ask(q.replace("X", "Kestrel Forge"))
        if got:
            low = got["text"].lower()
            assert not any(w in low for w in ("share price", "stock fell", "stock rose", "you should", "good buy", "suspicious"))


def test_a_question_that_is_not_held_is_left_to_the_ladder():
    assert ask("What is Kestrel Forge's dividend yield?") is None
    assert ask("Who are Kestrel Forge's directors?") is None


def test_the_rung_reads_one_or_two_sources_and_nothing_outside():
    gw = GW()
    ask("What is Kestrel Forge's credit rating?", gw)
    assert gw.calls == ["/api/feed", "/api/feed"]
    gw = GW()
    got = ask("Did Kestrel Forge announce a bonus?", gw)["text"]
    assert sorted(gw.calls) == ["/api/feed", "/api/feed", "/api/stocks/KESTREL/events"] and got.startswith(f"{CO}'s latest bonus")


# ---------------------------------------------------------------- the hook: behind ASK_EXPLAIN, one company only

def test_no_model_answers_from_held_items_only_with_the_switch_on_and_one_company(monkeypatch):
    from finlit.ask import explain, ladder
    seen = []

    async def fake(gw, question, symbol, until=None, today=None):
        seen.append(symbol)
        return {"rung": "data", "text": "held", "calls": [], "tools": [], "pages": []}

    monkeypatch.setattr(H, "answer", fake)

    async def rungs(*a, **k):
        return {"rung": "have", "text": "ladder", "calls": [], "tools": [], "pages": []}

    monkeypatch.setattr(ladder, "_rungs", rungs)
    monkeypatch.setattr(explain, "on", lambda: True)
    assert asyncio.run(ladder.no_model(GW(), "When is Kestrel Forge's AGM?", named=["kestrel"]))["text"] == "held"
    assert seen == ["KESTREL"]
    assert asyncio.run(ladder.no_model(GW(), "When is the AGM?", named=["KESTREL", "OTHER"]))["text"] == "ladder"
    monkeypatch.setattr(explain, "on", lambda: False)
    assert asyncio.run(ladder.no_model(GW(), "When is Kestrel Forge's AGM?", named=["KESTREL"]))["text"] == "ladder"
    assert seen == ["KESTREL"]


def test_the_legal_matter_asked_is_looked_for_and_its_absence_said_with_the_newest_legal_filing():
    got = ask("Has SEBI penalised Kestrel Forge?")["text"]
    assert got.startswith(f"FinLit's copy of {CO}'s exchange filings and news (newest item 22 Dec 2026) holds no SEBI penalty filing or news item. "
                          "FinLit reads exchange filings and news, not court records. Its newest legal or regulatory item, of 30 Sep 2026, is a filing: ")


def test_an_action_missing_from_both_lists_names_both():
    got = ask("When did Kestrel Forge last split its shares?")["text"]
    assert got == f"FinLit's copy of {CO}'s corporate actions and exchange filings holds no split."


def test_one_item_is_said_once_with_its_source():
    got = ask("Has Kestrel Forge's auditor resigned?")["text"]
    assert got.count("Resignation of Statutory Auditor") == 1 and got.endswith(LINK.format(3))


def test_a_held_summary_is_shown_as_the_item_s_own_words_and_a_rating_title_is_quoted_whole():
    feed = [F(8, "2026-12-23", "Update on NCLT petition filed by a supplier", category="Litigation", topic="legal",
              summary="A supplier claims ₹14 crore; the company disputes the claim.")]
    got = ask("Is Kestrel Forge in any court case?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest legal or regulatory item FinLit holds about {CO}, of 23 Dec 2026, is a filing: "Update on NCLT petition '
                          'filed by a supplier". It says: A supplier claims ₹14 crore; the company disputes the claim.')
    feed = [F(9, "2026-12-24", "CARE reaffirms Kestrel Forge at CARE A+ (Stable)", category="Credit Rating")]
    got = ask("What is Kestrel Forge's credit rating?", GW(feed=feed))["text"]
    assert 'says: "CARE reaffirms Kestrel Forge at CARE A+ (Stable)".' in got


@pytest.mark.parametrize("q", [
    "What is Reliance's revenue split by segment and by geography?",
    "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26, adjusted for the October 2024 1:1 bonus issue? Show the calculation.",
    "What does the bonus issue or stock split mean for my holding?", "How does the buyback work, and what is the acceptance ratio likely to be?",
    "What does a credit rating downgrade from AA to A mean for a bond?", "What is a QIP, and why do companies use it instead of a rights issue?",
    "What are the insider trading rules, including the trading window?", "When must a company get a credit rating or appoint independent directors?",
    "What did SEBI change at its latest board meeting?", "What did the Finance Minister announce today, and which sectors are affected?",
    "Has the rating agency actually downgraded the US, or is this an old story?", "What were the key announcements in the Union Budget for markets?",
    "What does this company's credit rating rationale say about its liquidity?", "What is the options market implying for the move on results day?",
])
def test_bank_questions_that_only_mention_a_held_word_are_never_the_held_rung_s(q):
    """The 623 bank, 27 Dec 2026: a segment split, a bonus-adjusted calculation, an explanation, a rule or another body's news is not a
    company's held item (on a company's page the page's company counts as named, so these must stay out of the table)."""
    assert held_kind(q) is None


@pytest.mark.parametrize("q,kind", [("Have insiders bought or sold shares recently?", "insider"),
                                    ("Has the auditor resigned or qualified the accounts recently?", "auditor"),
                                    ("When are the next results, and what is the record date for the dividend?", "record_date")])
def test_bank_questions_about_the_page_company_s_held_items_are_the_held_rung_s(q, kind):
    assert held_kind(q) == kind


# ---------------------------------------------------------------- the coordinator's read of 33420ef3 (A: false replies, B: owner table, C)

def P(i, d, title, line=""):
    return F(i, d, title, line, category="Change in Management", line_kind="Management change", topic="people")


def R(i, d, line):
    return F(i, d, "Credit Rating", line, category="Credit Rating", line_kind="Credit rating", topic="rating")


def M(i, d, title, line):
    return F(i, d, title, line, category="AGM", line_kind="General meeting", topic="meetings")


def test_a1_the_role_is_looked_for_in_every_held_filing_before_three_are_shown():
    feed = [P(11, "2026-12-24", "Appointment of Independent Director"), P(12, "2026-12-23", "Appointment of Company Secretary"),
            P(13, "2026-12-22", "Resignation of Independent Director"), P(14, "2026-12-21", "Appointment of Mr. S. Pai as Chief Financial Officer")]
    got = ask("Who is Kestrel Forge's new CFO?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest filing FinLit holds for {CO} that names a CFO, of 21 Dec 2026, says: "Appointment of Mr. S. Pai as Chief Financial Officer".')
    assert "holds no" not in got


@pytest.mark.parametrize("q,title", [
    ("Has Kestrel Forge's CEO resigned?", "Resignation of Chief Financial Officer and appointment of Chief Executive Officer"),
    ("Has Kestrel Forge's CEO resigned?", "The company denies that its CEO has resigned"),
    ("Has Kestrel Forge's CFO resigned?", "Board to consider resignation of CFO on 5 January"),
    ("Did Kestrel Forge's CFO resign?", "Withdrawal of resignation by CFO"),
    ("Does Kestrel Forge have a new CEO?", "Re-appointment of Mr. A. Rao as CEO"),
    ("Who is Kestrel Forge's CFO?", "Ms. K. Sen as Interim CFO"),
])
def test_a2_a_person_gets_no_verdict_only_the_newest_filing_naming_the_role_quoted(q, title):
    got = ask(q, GW(feed=[P(15, "2026-12-24", title)]))["text"]
    role = "CFO" if "CFO" in q else "CEO"
    assert got == f'The newest filing FinLit holds for {CO} that names a {role}, of 24 Dec 2026, says: "{title}". Source: {LINK.format(15)}'


def test_a3_never_yes_on_a_subsidiary_s_matter():
    feed = [P(16, "2026-12-24", "Resignation of CEO of its wholly owned subsidiary Kestrel Rail")]
    got = ask("Has Kestrel Forge's CEO resigned?", GW(feed=feed))["text"]
    assert got.startswith(f"FinLit holds no such filing about {CO} itself; its newest one, of 24 Dec 2026, is about its wholly owned subsidiary: ")
    assert "Yes" not in got


@pytest.mark.parametrize("line", [
    "CARE reaffirmed CARE AA on bank loans; ICRA downgraded ICRA A on NCDs", "ICRA revised the outlook to Negative and reaffirmed ICRA AA",
    "CRISIL upgraded the rating to CRISIL A from CRISIL BBB+"])
def test_a4_each_rating_clause_is_quoted_whole_agency_by_agency(line):
    got = ask("Has Kestrel Forge's rating been downgraded?", GW(feed=[R(17, "2026-12-24", line)]))["text"]
    assert got == f'The newest credit-rating filing FinLit holds about {CO}, of 24 Dec 2026, says: "{line}". Source: {LINK.format(17)}'
    assert H.rating_clauses("CARE reaffirmed CARE AA; ICRA downgraded ICRA A") == ["CARE reaffirmed CARE AA", "ICRA downgraded ICRA A"]


def test_a5_a_withdrawal_is_quoted_as_filed():
    got = ask("What is Kestrel Forge's credit rating?", GW(feed=[R(18, "2026-12-24", "CRISIL withdraws rating; earlier CRISIL AA")]))["text"]
    assert got.startswith(f'The newest credit-rating filing FinLit holds about {CO}, of 24 Dec 2026, says: "CRISIL withdraws rating; earlier CRISIL AA".')


def test_a6_a_read_cut_at_its_limit_never_says_holds_no_and_the_kind_s_topic_is_read():
    big = [F(100 + i, "2026-12-%02d" % (1 + i % 25), "Business update %d" % i) for i in range(200)]
    gw = GW(feed=big)
    got = ask("What is Kestrel Forge's credit rating?", gw)["text"]
    assert got == (f"FinLit read {CO}'s newest 200 filings and news, back to 1 Dec 2026; none of them is a credit-rating item, "
                   "and older ones were not read for this answer.")
    assert gw.calls == ["/api/feed", "/api/feed"]

    class Topic(GW):
        async def json(self, path, params=None):
            self.calls.append((params or {}).get("topic"))
            return {"items": FEED[1:2] if (params or {}).get("topic") == "rating" else big}

    got = ask("What is Kestrel Forge's credit rating?", Topic())["text"]
    assert got.startswith(f'The newest credit-rating filing FinLit holds about {CO}, of 20 Dec 2026, says: "Credit rating: CARE AA, reaffirmed".')
    rows = [dict(INSIDER["rows"][1], filed="2026-10-%02d" % (1 + i % 28), how="purchase") for i in range(H.INSIDER_LIMIT)]
    got = ask("Did Kestrel Forge's insiders sell shares?", GW(insider={"rows": rows, "since": "2025-04-01"}))["text"]
    assert got.startswith(f"FinLit's copy of {CO}'s newest {H.INSIDER_LIMIT} insider-trade filings, back to 1 Oct 2026 holds no sale.")


def test_a7_a_new_filing_leads_an_older_corporate_action():
    feed = [F(19, "2026-12-20", "Board approves bonus issue in the ratio 1:1", "Bonus 1:1 approved by the board", category="Bonus",
              line_kind="Bonus or split", topic="capital")]
    got = ask("Did Kestrel Forge announce a bonus?", GW(feed=feed))["text"]
    assert got.startswith(f"On 20 Dec 2026, {CO} said in an exchange filing: Bonus 1:1 approved by the board.")
    assert "Bonus 1:1, ratio 1:1, ex-date 12 Jun 2025 (in FinLit's list of corporate actions; past)." in got


def test_a8_no_coming_date_is_said_first_then_the_last_one_as_past():
    got = ask("When is Kestrel Forge's next dividend?")["text"]
    assert got.startswith(f"FinLit holds no coming dividend date for {CO}. The last one, told as past:\n- Final dividend, ₹4.5 a share, ex-date 30 Jul 2026")


def test_a9_last_results_are_the_last_past_date():
    feed = FEED + [F(20, "2026-11-05", "Kestrel Forge results", kind="result", source=H.CALENDAR)]
    got = ask("When did Kestrel Forge last announce results?", GW(feed=feed))["text"]
    assert got.startswith(f"{CO}'s last results in the results calendar FinLit reads were on 5 Nov 2026 (past)") and "10 Feb 2027" not in got


def test_a10_a_legal_news_item_counts_by_its_own_words_and_dismissed_is_told():
    feed = [F(21, "2026-12-24", "Court dismisses plea seeking insolvency of Kestrel Forge", source="Business Daily", category="News")]
    got = ask("Is there any insolvency case against Kestrel Forge?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest legal or regulatory item FinLit holds about {CO}, of 24 Dec 2026, is Business Daily: '
                          '"Court dismisses plea seeking insolvency of Kestrel Forge".')


def test_a_suit_the_company_filed_is_put_as_the_newest_legal_item_not_a_yes():
    feed = [F(9, "2026-12-24", "Kestrel Forge files suit against supplier in Bombay High Court", category="Litigation", topic="legal")]
    got = ask("Is there any case against Kestrel Forge?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest legal or regulatory item FinLit holds about {CO}, of 24 Dec 2026, is a filing: "Kestrel Forge files suit')
    assert "Yes" not in got


def test_a11_a_postponement_names_the_earlier_notice():
    feed = [M(22, "2026-12-24", "AGM postponed", "Annual general meeting postponed"), M(23, "2026-12-01", "Notice of AGM", "General meeting on 14 Jan 2027")]
    got = ask("Has Kestrel Forge's AGM been postponed?", GW(feed=feed))["text"]
    assert got.startswith(f"On 24 Dec 2026, {CO} said in an exchange filing: Annual general meeting postponed.")
    assert got.endswith("The earlier notice, of 1 Dec 2026, gave 14 Jan 2027.")


def test_a12_no_sale_held_says_no_sale_not_no_trade():
    got = ask("Did Kestrel Forge's insiders sell shares?", GW(insider={"rows": [INSIDER["rows"][0]], "since": "2025-04-01"}))["text"]
    assert got.startswith(f"FinLit's copy of {CO}'s insider-trade filings (read from 1 Apr 2025) holds no sale. The newest insider filing, of "
                          "12 Dec 2026, is a pledge.")
    assert "no trade" not in got


ORDINARY = [   # (question, the company's own names): held words in another sense; the held rung never takes them
    ("What is CRISIL's revenue?", ["CRISIL Ltd", "CRISIL"]), ("What does ICRA do?", ["ICRA Ltd", "ICRA"]),
    ("How has CARE Ratings grown?", ["CARE Ratings Ltd", "CARE Ratings"]), ("What is NDTV's news business margin?", ["New Delhi Television Ltd", "NDTV"]),
    ("Does TV Today own news channels?", ["TV Today Network Ltd", "TV Today"]), ("What is ITC's revenue split?", ["ITC Ltd", "ITC"]),
    ("How does HDFC Bank detect fraud?", ["HDFC Bank Ltd", "HDFC Bank"]), ("How much did SBI lose to fraud?", ["State Bank of India", "SBI"]),
    ("What is Quick Heal's threat investigation business?", ["Quick Heal Technologies Ltd", "Quick Heal"]),
    ("Does the company build court complexes?", []), ("What is the legal name of Titan?", ["Titan Company Ltd", "Titan"]),
    ("How many patent filings does Biocon have?", ["Biocon Ltd", "Biocon"]), ("When did results start improving at Tata Motors?", ["Tata Motors Ltd", "Tata Motors"]),
    ("When will the new plant show in results?", []), ("Is TCS's last dividend higher than Infosys's?", ["Tata Consultancy Services Ltd", "TCS"]),
    ("Is the latest dividend covered by profit?", []), ("How much bonus is paid to employees at Infosys?", ["Infosys Ltd", "Infosys"]),
    ("Did Zomato change its CEO's pay?", ["Zomato Ltd", "Zomato"]), ("What new products did the director mention?", []),
    ("What is Bajaj Finance's rating of its loans?", ["Bajaj Finance Ltd", "Bajaj Finance"]), ("Is TCS good after the recent news?", ["TCS"]),
    ("What does the news business of Zee earn?", ["Zee Entertainment Enterprises Ltd", "Zee"]), ("How big is the news segment?", []),
    ("Does the company sell news subscriptions?", []), ("What is the board's size?", []), ("How independent is the board?", []),
    ("Who are the company's independent directors?", []), ("Who are the directors?", []), ("What is the company's dividend yield?", []),
    ("How much dividend did the company pay over five years?", []), ("What is the payout ratio?", []), ("What is the record of the company in exports?", []),
    ("How does a stock split work?", []), ("What is a bonus issue?", []), ("What does a buyback mean for shareholders?", []),
    ("What is the company's case for growth?", []), ("Is there a bull case for the stock?", []), ("What is the base case for margins?", []),
    ("Does the company make legal software?", []), ("How much legal expense did the company book?", []), ("What does the company's tax rate look like?", []),
    ("How did the court ruling on telecom dues affect Vodafone Idea's numbers?", ["Vodafone Idea Ltd", "Vodafone Idea"]),
    ("What is the company's auditor fee as a share of revenue?", []), ("How does the company report its results?", []),
    ("What are the results of the company's cost cuts?", []), ("Which segment drove the results?", []), ("What do the results show about margins?", []),
    ("What are the company's rating products?", []), ("How does a rating agency make money?", []), ("Is CRISIL a monopoly?", ["CRISIL"]),
    ("What share of revenue comes from ratings at ICRA?", ["ICRA"]), ("What does the company announce in its sustainability report?", []),
    ("What is the market share of the company's news app?", []), ("Does the company have a probe card business?", []),
    ("What insider knowledge does management have of the sector?", []), ("Who buys the company's products?", []),
    ("What do promoters own in the company?", []), ("How do directors get paid?", []), ("What is the company's update on capex?", []),
    ("What is the company's plan for its rights in the brand?", []), ("How much did the company split between capex and dividends?", []),
    ("What was the company's AGM speech theme?", []),
]


@pytest.mark.parametrize("q,names", ORDINARY)
def test_b_an_ordinary_question_with_a_held_word_in_another_sense_is_never_taken(q, names):
    assert held_kind(q, names) is None and owner(q, 1, names) == "explainer"


def test_b_there_are_at_least_sixty_ordinary_questions():
    assert len(ORDINARY) >= 60


@pytest.mark.parametrize("q,names,kind", [
    ("Kya ITC ke khilaf koi case hai?", ["ITC Ltd", "ITC"], "legal"), ("Has any director of ITC sold shares?", ["ITC Ltd", "ITC"], "insider"),
    ("Who audits TCS?", ["Tata Consultancy Services Ltd", "TCS"], "auditor"), ("Did ICRA's rating get downgraded?", ["ICRA Ltd", "ICRA"], "rating"),
    ("Did Infosys split its shares?", ["Infosys Ltd", "Infosys"], "action"), ("What happened at Titan's AGM?", ["Titan Company Ltd", "Titan"], "agm"),
])
def test_b_the_missed_shapes_are_taken_with_the_name_out(q, names, kind):
    assert held_kind(q, names) == kind


def test_b_the_company_s_own_name_is_taken_out_before_the_question_is_read():
    feed = [dict(x, company="CRISIL Ltd") for x in FEED]
    assert asyncio.run(H.answer(GW(feed=feed), "What is CRISIL's revenue?", "CRISIL", today=TODAY, names=["CRISIL Ltd", "CRISIL"])) is None
    got = asyncio.run(H.answer(GW(feed=feed), "What is CRISIL's credit rating?", "CRISIL", today=TODAY, names=["CRISIL Ltd", "CRISIL"]))
    assert got["text"].startswith('The newest credit-rating filing FinLit holds about CRISIL Ltd, of 20 Dec 2026, says: "Credit rating: CARE AA, reaffirmed".')


def test_b_who_audits_with_no_filing_naming_the_auditor_says_so():
    got = ask("Who audits Kestrel Forge?", GW(feed=[FEED[1]]))["text"]
    assert got == f"FinLit's copy of {CO}'s exchange filings and news (newest item 20 Dec 2026) holds no filing naming the auditor."


def test_c_a_two_part_question_says_in_one_line_what_it_did_not_answer():
    got = ask("When is Kestrel Forge's AGM and what is its credit rating?")["text"]
    assert got.splitlines()[-1] == "This answers the credit rating part; the general meeting part is answered when asked on its own."
    assert "\nThis answers" not in ask("What is Kestrel Forge's credit rating?")["text"]


# ---------------------------------------------------------------- the coordinator's read of de0e3757: no verdict, general questions, misses

@pytest.mark.parametrize("q", ["What is the meaning of record date?", "How do I read a credit rating?", "What is insider trading?",
                               "What is a record date?", "What happens at an AGM?"])
def test_a_general_question_is_never_the_held_rung_s_end_to_end_even_on_a_company_s_page(q, monkeypatch):
    """A held kind needs one company named in the question itself: asked on Kestrel Forge's page (the symbol is known, nothing named),
    the ladder answers, never the held rung."""
    from finlit.ask import explain, ladder

    async def rungs(*a, **k):
        return {"rung": "have", "text": "ladder", "calls": [], "tools": [], "pages": []}

    async def names(gw, symbol):
        return [CO, "Kestrel Forge", "KESTREL"]

    monkeypatch.setattr(ladder, "_rungs", rungs)
    monkeypatch.setattr(H, "company_names", names)
    monkeypatch.setattr(explain, "on", lambda: True)
    assert held_kind(q, [CO, "Kestrel Forge"]) is None
    assert asyncio.run(ladder.no_model(GW(), q, symbol="KESTREL"))["text"] == "ladder"
    assert asyncio.run(ladder.no_model(GW(), q, named=["KESTREL"]))["text"] == "ladder"
    # the same page, the company named: the held rung answers
    got = asyncio.run(ladder.no_model(GW(), "When is Kestrel Forge's AGM?", symbol="KESTREL"))["text"]
    assert got.startswith(f"FinLit holds no coming general meeting date for {CO}.")


@pytest.mark.parametrize("q,names,kind", [
    ("Who quit at Paytm this month?", ["One 97 Communications Ltd", "Paytm"], "people"),
    ("Has Wipro got a new chief executive?", ["Wipro Ltd", "Wipro"], "people"),
    ("Infosys ka naya CEO kaun hai?", ["Infosys Ltd", "Infosys"], "people"),
    ("Any penalty on HDFC Bank from the RBI?", ["HDFC Bank Ltd", "HDFC Bank"], "legal"),
    ("When will Tata Motors announce its quarterly numbers?", ["Tata Motors Ltd", "Tata Motors"], "results_date"),
    ("Has anyone at Zomato bought shares in the last month?", ["Zomato Ltd", "Zomato"], "insider"),
    ("What has Cipla told the exchanges this week?", ["Cipla Ltd", "Cipla"], "news"),
    ("Kya SBI ke chairman badle?", ["State Bank of India", "SBI"], "people"),
    ("Is Vedanta's rating cut", ["Vedanta Ltd", "Vedanta"], "rating"),
    ("TCS news today", ["Tata Consultancy Services Ltd", "TCS"], "news"),
    ("When will Infosys declare Q3 results?", ["Infosys Ltd", "Infosys"], "results_date"),
    ("Who is Kestrel's CFO?", ["Kestrel Forge Ltd", "Kestrel"], "people"),
])
def test_the_coordinator_s_second_misses_are_taken(q, names, kind):
    assert held_kind(q, names) == kind


def test_other_rbi_news_stays_with_the_ladder():
    assert held_kind("What did RBI announce today?") is None and held_kind("How will the RBI rate cut affect HDFC Bank?", ["HDFC Bank"]) is None


def test_no_person_legal_or_rating_reply_gives_a_verdict():
    for q in ("Has Kestrel Forge's auditor resigned?", "Did Kestrel Forge's CFO resign?", "Has Kestrel Forge's rating been downgraded?",
              "Is there an NCLT case against Kestrel Forge?", "Who is Kestrel Forge's new CFO?", "Did Kestrel Forge's promoters sell shares?"):
        got = ask(q)["text"]
        assert not got.startswith("Yes") and "filed a resignation" not in got and "filed an appointment" not in got, q


def test_no_filing_naming_the_role_asked_says_so_and_quotes_no_other_role_s_filing():
    got = ask("Who is Kestrel Forge's CEO?")["text"]
    assert got == f"FinLit's copy of {CO}'s exchange filings and news (newest item 22 Dec 2026) holds no filing naming the CEO."


def test_a_quoted_title_is_plain_text_and_an_item_making_a_trading_call_is_skipped():
    feed = [F(30, "2026-12-26", "Kestrel Forge: buy the stock now, target 500", source="Tips Daily", category="News"),
            F(31, "2026-12-25", "Order win &amp;amp;amp; &lt;b&gt;expansion&lt;/b&gt; plan")]
    got = ask("What is the latest news on Kestrel Forge?", GW(feed=feed))["text"]
    assert got.startswith(f"On 25 Dec 2026, {CO} said in an exchange filing: Order win & expansion plan.")
    assert "target" not in got and "&amp;" not in got and "<b>" not in got
    feed = [F(32, "2026-12-26", "Analyst: accumulate Kestrel Forge, target price Rs 500; CEO change seen", category="News", source="Tips Daily"),
            P(33, "2026-12-20", "Appointment of &lt;i&gt;Mr. A. Rao&lt;/i&gt; as CEO")]
    got = ask("Who is Kestrel Forge's CEO?", GW(feed=feed))["text"]
    assert got.startswith(f'The newest filing FinLit holds for {CO} that names a CEO, of 20 Dec 2026, says: "Appointment of Mr. A. Rao as CEO".')
    assert H.calls_a_trade({"title": "Board approves buyback at Rs 500 per share"}) is False


def test_a_possessive_after_the_role_is_not_a_people_question():
    assert held_kind("How is Wipro's new CEO's plan working for margins?", ["Wipro Ltd", "Wipro"]) is None
    assert held_kind("Has Wipro got a new CEO?", ["Wipro Ltd", "Wipro"]) == "people"


def test_an_initialism_takes_its_article_by_sound():
    assert (H._a("MD"), H._a("CEO"), H._a("CFO"), H._a("auditor"), H._a("director")) == ("an", "a", "a", "an", "a")
