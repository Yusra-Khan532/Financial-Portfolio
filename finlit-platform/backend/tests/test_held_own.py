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
    return asyncio.run(H.answer(gw or GW(), q, "KESTREL", time.monotonic() + 5, today=TODAY))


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
    ("Who is X's CEO?", 1), ("What does X do?", 1), ("Why is X down today?", 1), ("Did promoters increase their stake in X?", 1),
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

def test_a_rating_line_is_given_as_filed_and_a_downgrade_is_not_claimed():
    got = ask("What is Kestrel Forge's credit rating?")
    assert got["text"].startswith(f"On 20 Dec 2026, {CO} said in an exchange filing: CARE AA, a reaffirmation.")
    got = ask("Has Kestrel Forge's rating been downgraded?")["text"]
    assert not got.startswith("Yes") and "doesn't say the rating was downgraded" in got


def test_a_rating_filing_whose_held_text_gives_no_rating_says_so_and_reads_the_filing_when_kept():
    feed = [F(2, "2026-12-20", "Credit Rating", "", category="Credit Rating", line_kind="Credit rating", topic="rating")]
    got = ask("Has Kestrel Forge's rating been downgraded?", GW(feed=feed))["text"]
    assert got.startswith(f"{CO} filed a credit-rating update on 20 Dec 2026; the text FinLit holds doesn't give the rating or say whether it changed.")
    fid = H._filing_id(LINK.format(2))
    gw = GW(feed=feed, filings={fid: "Dear Sir. ICRA has downgraded the long-term rating to ICRA A+ (Stable). Kindly take note."})
    got = ask("Has Kestrel Forge's rating been downgraded?", gw)["text"]
    assert got.startswith(f"Yes: on 20 Dec 2026, {CO} said in an exchange filing that ICRA downgraded its rating, to ICRA A+.")
    assert 'The filing reads: "ICRA has downgraded the long-term rating to ICRA A+ (Stable)."' in got


def test_an_auditor_resignation_is_yes_with_the_reason_only_as_filed():
    got = ask("Has Kestrel Forge's auditor resigned?")["text"]
    assert got.startswith(f"Yes: on 2 Nov 2026, {CO} filed a resignation:")
    got = ask("Kestrel ka auditor kyun gaya?")["text"]
    assert 'The reason, as filed: "due to pre-occupation in other assignments"' in got


def test_an_appointment_is_never_told_as_a_resignation():
    got = ask("Did Kestrel Forge's CFO resign?")["text"]
    assert not got.startswith("Yes") and "That filing is an appointment, not a resignation." in got
    assert ask("Who is Kestrel Forge's new CFO?")["text"].startswith(f"On 15 Oct 2026, {CO} filed an appointment:")


def test_a_why_without_a_filed_reason_says_the_filing_gives_none():
    got = ask("Why did Kestrel Forge appoint a new CFO?")["text"]
    assert "The filing FinLit holds doesn't give a reason." in got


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
    assert "ex-date on 12 Jun 2025 (past)" in got and "Bonus 1:1, ratio 1:1" in got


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
    assert got.startswith(f"Yes: {CO}'s newest sale by a promoter in FinLit's copy of its insider-trade filings was filed on 22 Nov 2026. "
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
    assert ask("Who is Kestrel Forge's CEO?") is None


def test_the_rung_reads_one_or_two_sources_and_nothing_outside():
    gw = GW()
    ask("What is Kestrel Forge's credit rating?", gw)
    assert gw.calls == ["/api/feed"]
    gw = GW()
    got = ask("Did Kestrel Forge announce a bonus?", gw)["text"]
    assert gw.calls == ["/api/feed", "/api/stocks/KESTREL/events"] and got.startswith(f"{CO}'s latest bonus")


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
    assert got.startswith(f"FinLit's copy of {CO}'s exchange filings and news (newest item 22 Dec 2026) holds no SEBI penalty filing. "
                          "FinLit reads exchange filings and news, not court records. Its newest legal or regulatory filing, of 30 Sep 2026: ")


def test_an_action_missing_from_both_lists_names_both():
    got = ask("When did Kestrel Forge last split its shares?")["text"]
    assert got == f"FinLit's copy of {CO}'s corporate actions and exchange filings and news (newest item 22 Dec 2026) holds no split item."


def test_one_item_is_said_once_with_its_source():
    got = ask("Has Kestrel Forge's auditor resigned?")["text"]
    assert got.count("Resignation of statutory auditor") == 1 and got.endswith(LINK.format(3))


def test_a_held_summary_is_shown_as_the_item_s_own_words_and_a_grade_naming_its_agency_once():
    feed = [F(8, "2026-12-23", "Update on NCLT petition filed by a supplier", category="Litigation", topic="legal",
              summary="A supplier claims ₹14 crore; the company disputes the claim.")]
    got = ask("Is Kestrel Forge in any court case?", GW(feed=feed))["text"]
    assert got.startswith(f"On 23 Dec 2026, {CO} said in an exchange filing: Update on NCLT petition filed by a supplier. It says: A supplier "
                          "claims ₹14 crore; the company disputes the claim.")
    feed = [F(9, "2026-12-24", "CARE reaffirms Kestrel Forge at CARE A+ (Stable)", category="Credit Rating")]
    got = ask("What is Kestrel Forge's credit rating?", GW(feed=feed))["text"]
    assert ": CARE A+, a reaffirmation." in got and "CARE CARE" not in got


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
