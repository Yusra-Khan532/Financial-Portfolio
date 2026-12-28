"""OWN-AI B12 (the coordinator's queue, 23 Dec 2026): with no model, IPOs open or upcoming (DEA-01), how this year's listings did (DEA-07) and one
issue named are read from FinLit's IPO record (/api/ipos/history) and described with dates, terms, subscription and listing figures. Never
whether to apply; GMP said as the informal figure it is."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import ipoapi
from finlit.ask import ladder
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

D = date(2026, 12, 23)
WEEK = "Which IPOs open this week, and what are their price bands and lot sizes?"
AFTER = "How have this year's IPOs done after listing?"


def ipo(name, status, opened, closed, **kw):
    return {"id": kw.pop("id", 7), "name": name, "status": status, "board": kw.pop("board", "mainboard"), "openDate": opened, "closeDate": closed, **kw}


@pytest.mark.parametrize("q, want", [
    (WEEK, {"kind": "soon", "week": True, "sme": False}),
    (AFTER, {"kind": "after", "sme": False}),
    ("How have recent IPOs performed?", {"kind": "after", "sme": False}),
    ("Upcoming SME IPOs", {"kind": "soon", "week": False, "sme": True}),
    ("How many times was the Tata Capital IPO subscribed?", {"kind": "one", "name": "Tata Capital", "sme": False}),
])
def test_open_and_upcoming_this_years_listings_or_one_issue_named_read_the_ipo_record(q, want):
    assert ladder.ipo_ask(q) == want


@pytest.mark.parametrize("q", ["How many times was this IPO subscribed, by category (QIB, NII, retail)?",       # DEA-02: "this IPO", no name
                               "Is the IPO priced high compared with listed peers?",                           # DEA-08: a verdict on price
                               "How much of the IPO is fresh issue and how much is an offer for sale?",        # DEA-04: no issue named
                               "What is the typical time from first funding to IPO or acquisition?",
                               "How are PE funds exiting Indian investments: IPOs, block deals or sales to strategics?",
                               "How have Indian new-age tech IPOs performed after listing?",                   # a kind of company: not held by kind
                               "Should I apply for the LG Electronics IPO?", "What is an IPO?"])
def test_advice_a_verdict_this_ipo_or_a_kind_of_company_does_not(q):
    assert ladder.ipo_ask(q) is None


def test_this_week_lists_open_first_then_opening_within_seven_days_with_terms_and_leaves_out_later_and_sme():
    rows = {"items": [ipo("Later Ltd", "upcoming", "2027-01-08", "2027-01-12"),
                      ipo("Soon Ltd", "upcoming", "2026-12-26", "2026-12-30", priceLow=95, priceHigh=100, lotSize=150, minAmount=15000,
                          issueSizeCr=500.0, freshCr=200.0, ofsCr=300.0),
                      ipo("Small SME", "open", "2026-12-22", "2026-12-24", board="sme"),
                      ipo("Now Ltd", "open", "2026-12-22", "2026-12-24", priceLow=210, priceHigh=222, lotSize=67)]}
    got = ladder.ipo_lines(ladder.ipo_ask(WEEK), rows, D)
    assert got[0] == "- Mainboard IPOs open now or opening by 29 Dec 2026, as of 23 Dec 2026, from FinLit's IPO record (finlitventures.com/ipo):"
    assert got[1] == "- Now Ltd: open, bidding 2026-12-22 to 2026-12-24; price band ₹210 to ₹222, lot 67 shares."
    assert got[2] == ("- Soon Ltd: upcoming, bidding 2026-12-26 to 2026-12-30; price band ₹95 to ₹100, lot 150 shares (₹15,000 at the top of the band), "
                      "size ₹500 crore (₹200 crore fresh issue, ₹300 crore offer for sale).")     # the coordinator, 28 Dec 2026: crore as written
    assert len(got) == 3
    assert ladder.ipo_lines(ladder.ipo_ask(WEEK), {"items": rows["items"][:1]}, D)[0].startswith("- FinLit's IPO record holds no mainboard IPO open now")


def test_this_years_listings_are_counted_with_the_median_gain_and_the_largest_listed_never_a_forecast():
    rows = {"items": [ipo("A", "listed", "2026-03-01", "2026-03-03", listingDate="2026-03-06", listingPct=10.0, issueSizeCr=1000.0, sinceIpoPct=25.0,
                          lastDay="2026-12-22"),
                      ipo("B", "listed", "2026-05-01", "2026-05-03", listingDate="2026-05-06", listingPct=-4.0, issueSizeCr=3000.0, sinceIpoPct=-12.5,
                          lastDay="2026-12-22"),
                      ipo("C", "listed", "2026-07-01", "2026-07-03", listingDate="2026-07-06", listingPct=30.0, issueSizeCr=200.0),
                      ipo("Old", "listed", "2025-07-01", "2025-07-03", listingDate="2025-07-06", listingPct=90.0, issueSizeCr=9000.0)]}
    got = ladder.ipo_lines(ladder.ipo_ask(AFTER), rows, D)
    assert got[0] == ("- 3 mainboard IPOs listed in 2026 to 23 Dec 2026, from FinLit's IPO record (finlitventures.com/ipo): 2 listed above their issue "
                      "price and 1 below; the median listing-day gain was +10.00%; at their latest close, 1 of 2 were above the issue price. "
                      "Past listings do not say how the next will do.")
    # the coordinator (28 Dec 2026, point 8, approved): "₹3,000 crore", never "₹3,000.00 Cr"; a real part of a crore stays
    assert got[2] == "- B (listed 2026-05-06, ₹3,000 crore): listing -4.00% on the issue price, -12.50% at the close of 2026-12-22."
    assert got[4] == "- C (listed 2026-07-06, ₹200 crore): listing +30.00% on the issue price."
    assert ladder._ipo_money(62.5) == "₹62.5 crore" and ladder._ipo_money(5200.0) == "₹5,200 crore" and ladder._ipo_money(None) == ""
    assert "Old" not in " ".join(got)


def test_one_issue_named_gives_its_book_and_listing_matched_by_every_word_and_grey_market_said_as_unofficial():
    r = ipo("Tata Capital Ltd", "listed", "2026-10-06", "2026-10-08", id=1849, listingDate="2026-10-13", priceLow=310, priceHigh=326, lotSize=46,
            subscription=1.95, subQib=3.42, subNii=1.98, subRetail=1.1, listingPrice=330.0, issuePrice=326.0, listingPct=1.23, lastClose=340.5,
            lastDay="2026-12-22", sinceIpoPct=4.45)
    got = ladder.ipo_lines({"kind": "one", "name": "Tata Capital"}, {"items": [ipo("Tata Motors Finance", "listed", "2026-11-01", "2026-11-03"), r]}, D)
    assert got[0] == ("- Tata Capital Ltd IPO (mainboard), listed: bidding 2026-10-06 to 2026-10-08, listing 2026-10-13; price band ₹310 to ₹326, "
                      "lot 46 shares; from FinLit's IPO record (finlitventures.com/ipo/1849).")
    assert got[1] == "- Subscribed 1.95 times in all (QIB 3.42 times, NII 1.98 times, retail 1.10 times), as the exchanges' bid book shows."
    assert got[2] == ("- Listed at ₹330.00 against the issue price of ₹326.00 (+1.23%); latest close ₹340.50 on 2026-12-22 (+4.45% since the "
                      "issue price).")
    upcoming = ipo("Grey Ltd", "upcoming", "2026-12-28", "2026-12-30", gmp=12.0)
    assert "informal, unofficial figure, not an exchange price" in ladder.ipo_lines({"kind": "one", "name": "Grey"}, {"items": [upcoming]}, D)[-1]
    assert ladder.ipo_lines({"kind": "one", "name": "Nothing Here"}, {"items": [r]}, D) == [
        "- FinLit's IPO record holds no issue named \"Nothing Here\"; nothing is guessed (finlitventures.com/ipo)."]
    assert ladder.ipo_lines({"kind": "one", "name": "X"}, None, D)[0].startswith("- FinLit could not read its IPO record right now")
    assert not any(w in " ".join(got).lower() for w in ("should", "apply", "worth"))


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_asking_which_ipos_open_this_week_gets_the_records_open_issue(app, ingested):  # noqa: F811
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp")
        await conn.execute("""INSERT INTO ipo_gmp (ig_id, url, name, board, listed, open_date, close_date, issue_price, detail)
            VALUES (501, 'u501', 'Open Now Industries', 'mainboard', false, $1, $2, 222, $3::jsonb),
                   (502, 'u502', 'Far Away Ltd', 'mainboard', false, $4, $5, 100, '{}'::jsonb)""",
                           today - timedelta(days=1), today + timedelta(days=1), json.dumps({"issue": {"priceLow": 210, "priceHigh": 222, "lotSize": 67}}),
                           today + timedelta(days=20), today + timedelta(days=22))
    ipoapi._history.update(t=0.0, body=None)                       # the five-minute copy would hide this test's rows
    m = await signed_in(app, "ipos-gold@example.com", plan="gold")
    r, ev = await ask(m, WEEK)
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
    assert "- Open Now Industries: open, bidding" in text and "price band ₹210 to ₹222, lot 67 shares" in text, text[:1500]
    assert "Far Away Ltd" not in text
