"""Task #885 (FinLit AI plan A8, "Order books and order wins"): order wins read by rules from the filings FinLit stores (no model, nothing
fetched), a light job, a public route and FinLit AI's get_order_wins. The texts are shaped like real exchange subjects and filing openings."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.orders import api as OA, rules as R
from finlit.jobs.registry import FILING_HOURS, build_jobs

IST = timezone(timedelta(hours=5, minutes=30))
CAT = "Bagging/Receiving of orders/contracts"
NHAI = ("Pursuant to Regulation 30 of SEBI (LODR) Regulations, 2015, we wish to inform you that the Company has received a Letter of Acceptance "
        "from National Highways Authority of India (NHAI) for construction of four-lane Bhadrachalam-Kovvur section of NH-365BB in the State of "
        "Telangana on EPC mode for a bid project cost of Rs. 1,391.79 Crores (inclusive of GST). The project is to be completed within 24 months "
        "from the appointed date. Kindly take the same on record.")


def _flat(s):
    return re.sub(r"\s+", " ", s or "")


def _quoted(quote, *texts):
    """A quote is the filing's own words: each part between ellipses is in one of the texts."""
    return all(any(p.strip() in _flat(t) for t in texts if t) for p in quote.split("…") if p.strip())


# ------------------------------------------------------------------------------------------------ the rules, pure
def test_a_letter_of_acceptance_gives_every_stated_fact_with_its_quote():
    title = "Ashoka Buildcon Limited has informed the Exchange about Receipt of Letter of Acceptance (LOA)"
    r = R.parse(CAT, title, NHAI)
    assert r["status"] == "order" and r["text_read"] == "subject and opening text"
    assert (r["value_num"], r["value_unit"], r["value_currency"], r["value_cr"], r["value_basis"]) == (1391.79, "crore", "INR", 1391.79, "inclusive of GST")
    assert r["value_text"] == "Rs. 1,391.79 Crores" and R.figures_in_quote(r["value_text"], r["value_quote"])
    assert r["counterparty"] == "National Highways Authority of India (NHAI)"
    assert r["scope"] == "construction of four-lane Bhadrachalam-Kovvur section of NH-365BB in the State of Telangana on EPC mode"
    assert r["period"] == "within 24 months" and r["period_quote"] == "The project is to be completed within 24 months from the appointed date."
    for k in ("value_quote", "counterparty_quote", "scope_quote", "period_quote"):
        assert _quoted(r[k], title, NHAI), k
        assert len(r[k]) <= R.QUOTE_MAX + 2
    assert r["value_why"] is None and r["book_why"] == "the filing's subject and opening text state no order book"


@pytest.mark.parametrize("category,title,lead,want", [
    (CAT, "Bharat Electronics Limited has informed the Exchange about receiving orders worth Rs 572 crore for radar systems", None,
     {"value_num": 572.0, "value_currency": "INR", "value_cr": 572.0, "scope": "radar systems", "counterparty": None, "text_read": "subject"}),
    ("General Updates", "Jupiter Wagons Limited secures repeat order worth over INR 128 crore from JSW (South) Rail Logistics", None,
     {"value_num": 128.0, "value_qualifier": "over", "counterparty": "JSW (South) Rail Logistics"}),
    (CAT, "TEXMACO RAIL & ENGINEERING LIMITED HAS INFORMED THE EXCHANGE ABOUT RECEIPT OF ORDER FROM INDIAN RAILWAYS FOR SUPPLY OF 1,000 BOXN WAGONS", None,
     {"value_num": None, "counterparty": "INDIAN RAILWAYS", "scope": "SUPPLY OF 1,000 BOXN WAGONS"}),
    (CAT, "Sterling Tools Limited has informed the Exchange about order",
     "The Company has received a purchase order of USD 3.5 million from a leading global OEM for supply of EV motor controllers, to be executed over a period of 3 years.",
     {"value_num": 3.5, "value_unit": "million", "value_currency": "USD", "value_cr": None, "counterparty": "a leading global OEM",
      "scope": "supply of EV motor controllers", "period": "over a period of 3 years"}),
    (CAT, "X Limited has informed the Exchange about Receipt of work order",
     "The Company has received a work order from Maharashtra State Electricity Distribution Co. Ltd. for an amount of Rs. 25,00,00,000/- (Rupees Twenty "
     "Five Crores only) excluding GST. The execution period is 18 months.",
     {"value_num": 250000000.0, "value_unit": "rupees", "value_cr": 25.0, "value_basis": "excluding GST", "scope": None, "period": "18 months",
      "counterparty": "Maharashtra State Electricity Distribution Co. Ltd."}),
    (CAT, "Kalpataru Projects International Limited has informed the Exchange about New orders",
     "KPIL along with its international subsidiaries has secured new orders of Rs. 2,273 Crores. With these orders, our order intake till date in FY27 "
     "stands at Rs. 15,000 Crores. The current order book stands at Rs. 62,000 Crores.",
     {"value_num": 2273.0, "book_num": 62000.0, "book_cr": 62000.0}),        # the running total for the year is not the order; the book is kept apart
    (CAT, "W Limited has informed the Exchange about orders",
     "W Limited has received orders aggregating Rs 300 crore, including an order of Rs 120 crore from NTPC and Rs 180 crore from Power Grid.",
     {"value_num": 300.0, "value_qualifier": "aggregating", "counterparty": "NTPC; Power Grid"}),          # the stated total; both who placed orders
])
def test_real_shaped_order_filings(category, title, lead, want):
    r = R.parse(category, title, lead)
    for k, v in want.items():
        assert r[k] == v, (k, r[k])
    for k in ("value_quote", "counterparty_quote", "scope_quote", "period_quote", "book_quote", "value_class_quote"):
        if r.get(k):
            assert _quoted(r[k], title, lead), k
    for k in ("counterparty", "scope", "period"):          # every blank has its reason
        assert (r[k] is None) == bool(r[f"{k}_why"]), k


def test_no_value_stated_keeps_a_null_with_its_reason_never_a_guess():
    r = R.parse(CAT, "Rossell Techsys Limited has informed the Exchange about Receiving of orders.")
    assert r["status"] == "order" and r["value_num"] is None and r["value_cr"] is None and r["subject"] == "Receiving of orders"
    assert r["value_why"].startswith("FinLit holds only this filing's subject line so far") and r["value_why"].endswith("states no amount")
    assert all(r[k] is None and r[f"{k}_why"] for k in ("counterparty", "scope", "period"))
    # with its opening text, the reason says the text states none
    r2 = R.parse(CAT, "Y Limited has informed the Exchange about Receipt of order", "We are pleased to inform that the Company has received an order. Kindly take it on record.")
    assert r2["value_num"] is None and r2["value_why"] == "the filing's subject and opening text state no amount"


def test_a_size_class_is_kept_as_the_companys_word_never_as_a_figure():
    r = R.parse(CAT, "Larsen & Toubro Limited has informed the Exchange about L&T Wins (Significant*) Orders for its Power Transmission & Distribution Business",
                "The Power Transmission & Distribution business of L&T has secured significant orders in India and overseas. The orders are for 400 kV "
                "substations from a leading state utility.")
    assert r["value_num"] is None and r["value_class"] == "significant" and "(Significant*)" in r["value_class_quote"]
    assert "does not turn a class into a figure" in r["value_why"]
    assert r["scope"] == "400 kV substations" and r["counterparty"] == "a leading state utility"      # not "its ... Business": the business that won it


def test_several_amounts_with_no_word_tying_one_to_the_order_stay_blank():
    r = R.parse(CAT, "Y Ltd has informed the Exchange about Orders", "The Company has received two orders. The first is Rs 45 crore and the second Rs 30 crore.")
    assert r["value_num"] is None and r["value_why"].startswith("several amounts are stated (Rs 45 crore; Rs 30 crore)")


def test_an_amount_without_a_currency_and_a_foreign_currency_are_never_converted():
    r = R.parse(CAT, "Z Ltd has informed the Exchange about order", "Z Ltd has bagged orders worth 210 crore from Bharat Heavy Electricals Limited (BHEL).")
    assert (r["value_num"], r["value_unit"], r["value_currency"], r["value_cr"]) == (210.0, "crore", None, None)
    assert "without naming its currency" in r["value_currency_why"] and "not put in rupees crore" in r["value_cr_why"]
    usd = R.parse(CAT, "S Ltd has informed the Exchange about order", "S Ltd has received an order worth USD 12 million from a US utility.")
    assert usd["value_cr"] is None and usd["value_cr_why"] == "the amount is stated in USD; FinLit does not convert currencies"
    assert R.in_crore(2.5, "lakh crore", "INR") == 250000.0 and R.in_crore(50, "lakh", "INR") == 0.5 and R.in_crore(500, "million", "INR") == 50.0
    assert R.in_crore(10, "crore", "USD") is None


def test_a_tax_order_filed_under_the_order_category_is_not_an_order_win():
    r = R.parse(CAT, "X Limited has informed the Exchange about Order passed by Commissioner of GST raising tax demand")
    assert r["status"] == "not_order" and "tax, customs or appeal authority" in r["status_why"]
    assert R.parse(CAT, "Q Ltd has informed the Exchange about order worth Rs 120 crore (excluding GST) from NHAI")["status"] == "order"


def test_a_cut_title_is_read_from_its_whole_description():
    desc = ("Hindustan Aeronautics Limited has informed the Exchange regarding receipt of a contract from the Ministry of Defence for the supply of "
            "12 Su-30MKI aircraft worth Rs 13,500 crore, to be delivered within 36 months.")
    title = f"{CAT}: {desc[:140]}"
    segs = R.segments(title, desc, CAT)
    assert segs == [("opening text", desc)]
    r = R.parse(CAT, title, desc)
    assert r["value_num"] == 13500.0 and r["counterparty"] == "the Ministry of Defence" and r["period"] == "within 36 months"
    assert R.segments(f"{CAT}: {desc[:140]}", None, CAT)[0][1] == desc[:140].rsplit(" ", 1)[0]      # no text: the cut last word is dropped


def test_the_route_row_shows_each_figure_with_its_quote_and_each_blank_with_its_reason():
    p = R.parse(CAT, "Rossell Techsys Limited has informed the Exchange about Receiving of orders.")
    rec = {"symbol": "ROSSTECH", "company": "Rossell Techsys", "industry": "Aerospace & Defence", "filed": date(2026, 12, 18),
           "link": "https://nsearchives.nseindia.com/corporate/x.pdf", "category": CAT, **p}
    out = OA.row(rec)
    assert out["value"] is None and out["valueWhy"] == p["value_why"] and out["counterparty"] == {"text": None, "why": p["counterparty_why"]}
    assert out["filed"] == "2026-12-18" and out["link"].endswith("x.pdf") and out["orderBook"] is None and out["orderBookWhy"]
    p2 = R.parse(CAT, "Bharat Electronics Limited has informed the Exchange about receiving orders worth Rs 572 crore for radar systems")
    out2 = OA.row({**rec, **p2})
    assert out2["value"]["amount"] == 572.0 and out2["value"]["quote"].endswith("Rs 572 crore for radar systems") and "valueWhy" not in out2
    assert out2["scope"]["text"] == "radar systems" and out2["scope"]["quote"]


def test_the_wording_describes_and_never_advises():
    from finlit.ask import orders as AO
    banned = re.compile(r"\b(buy|sell|hold|accumulate|target|best|multibagger|top pick|avoid|reduce)\b", re.I)
    for text in (AO.TOOL.description, AO.SOURCE, *AO.NOTES, OA.NOTE, R.WHY_NOT_STATED, R.WHY_SUBJECT_ONLY):
        assert not banned.search(text), text
    assert "not investment advice" in OA.NOTE


def test_the_job_tool_and_family_are_registered():
    j = next(x for x in build_jobs({}) if x.name == "order-wins")
    assert j.cls == "light" and j.resumable and j.probe == "order-wins" and j.time_rule is FILING_HOURS and j.weight_mb <= 200
    assert not FILING_HOURS.ok(datetime(2026, 12, 16, 11, 0)) and FILING_HOURS.ok(datetime(2026, 12, 16, 19, 0))     # IST: a Wednesday in and after market hours
    from finlit.jobs.probes import build
    assert "order-wins" in build(None)
    from finlit.ask import coverage as C, tools as T
    fam = next(f for f in C.FAMILIES if f.key == "orders")
    assert fam.tables == ("order_win",) and fam.tools == ("get_order_wins",) and fam.jobs == ("order-wins",)
    names = [d["name"] for d in T.definitions()]
    # with the company tools: after the filing history and the unlisted-company tool (task #806), which came in first
    assert names.index("search_company_filings") + 2 == names.index("get_unlisted_company") + 1 == names.index("get_order_wins") and T.DOING["get_order_wins"]
    assert T.label("get_order_wins", {"symbol": "bel"}) == "Reading the order wins (BEL)"
    from finlit.ask.pages import page_links
    assert page_links([("get_order_wins", {"symbol": "BEL"})]) == [{"to": "/stocks/BEL", "label": "BEL company report"}, {"to": "/news", "label": "News & filings"}]
    mig = next((Path(__file__).resolve().parents[1] / "finlit" / "migrations").glob("*_order_wins.sql")).read_text()
    assert mig.count("IF NOT EXISTS") >= 4 and not re.search(r"\b(DROP|TRUNCATE|DELETE FROM)\b|ON DELETE CASCADE", mig, re.I)     # idempotent; removes nothing
    root = Path(__file__).resolve().parents[2]
    assert "order-wins" in (root / "docs" / "JOBS.md").read_text() and "order_win" in (root / "docs" / "STORAGE.md").read_text()


# ------------------------------------------------------------------------------------------------ with the real database
from test_ask import pg  # noqa: E402
from test_auth import app  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401

SYM = "ZZOW885"


@pg
async def test_the_job_reads_the_order_wins_the_route_serves_them_and_finlit_ai_cites_them(app):  # noqa: F811
    from finlit import filing_lines as FL
    from finlit.ask import tools as T
    from finlit.feed import save_announcements
    from finlit.mcp.gateway import Gateway
    from finlit.orders import job as J
    st = app.state.store
    today = datetime.now(IST).date().isoformat()
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM order_win WHERE symbol = $1", SYM)           # the test database only
        await conn.execute("DELETE FROM feed_items WHERE symbol = $1", SYM)
        await conn.execute("INSERT INTO companies (symbol, name, industry, sector) VALUES ($1, 'Zz Wagons Ltd', 'Railway Wagons', 'Capital Goods') "
                           "ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, sector = EXCLUDED.sector", SYM)
        await save_announcements(conn, SYM, "Zz Wagons Ltd", [
            {"date": today, "category": CAT, "description": "Zz Wagons Limited has informed the Exchange about receiving orders worth Rs 572 crore for supply of BOXN wagons",
             "link": "https://nsearchives.nseindia.com/corporate/zz1.pdf"},
            {"date": today, "category": CAT, "description": "Zz Wagons Limited has informed the Exchange about Receiving of orders.",
             "link": "https://nsearchives.nseindia.com/corporate/zz2.pdf"},
            {"date": today, "category": "General Updates", "description": "Zz Wagons Limited has informed the Exchange about General Updates",
             "link": "https://nsearchives.nseindia.com/corporate/zz3.pdf"}])
    try:
        await FL.run(st, max_minutes=1)                                            # the line job kinds them first (task #793)
        assert await J.has_work(st) is True
        rep = await J.run(st, max_minutes=1)
        assert rep["status"] == "ok" and rep["read"] >= 2 and rep["withValue"] >= 1
        async with st.pool.acquire() as conn:
            rows = {r["link"][-7:]: r for r in await conn.fetch("SELECT * FROM order_win WHERE symbol = $1", SYM)}
            assert set(rows) == {"zz1.pdf", "zz2.pdf"}                                 # the general update is not an order win
            assert rows["zz1.pdf"]["value_cr"] == 572 and rows["zz1.pdf"]["scope"] == "supply of BOXN wagons" and not rows["zz1.pdf"]["from_lead"]
            assert rows["zz2.pdf"]["value_num"] is None and rows["zz2.pdf"]["value_why"].startswith("FinLit holds only this filing's subject line")
            # the filing's opening text arrives later (the filing-text job): the row is read again from it
            await conn.execute("UPDATE feed_items SET lead = 'The Company has received an order worth Rs. 85.40 crore from Indian Railways for 120 BCNA "
                               "wagons, to be executed within 15 months. Kindly take the same on record.' WHERE symbol = $1 AND link LIKE '%zz2.pdf'", SYM)
        assert await J.has_work(st) is True
        await J.run(st, max_minutes=1)
        async with st.pool.acquire() as conn:
            r2 = await conn.fetchrow("SELECT * FROM order_win WHERE symbol = $1 AND link LIKE '%zz2.pdf'", SYM)
        assert r2["from_lead"] and float(r2["value_cr"]) == 85.4 and r2["counterparty"] == "Indian Railways" and r2["period"] == "within 15 months"
        assert r2["rules"] == R.RULES
        # the route, then FinLit AI's tool through the website's own route (an anonymous gateway: the route is public, the same for every plan)
        got = await OA.for_symbol(st.pool, SYM)
        assert got["total"] == 2 and got["withValue"] == 2 and got["rows"][0]["link"].startswith("https://nsearchives")
        gw = Gateway(app, "test", "127.0.0.1")
        try:
            out = await T.run(gw, "get_order_wins", {"symbol": SYM.lower()})
            assert not out["error"], out["text"]
            text = out["text"]
            assert "Rs 572 crore" in text and "zz1.pdf" in text and "Indian Railways" in text and "within 15 months" in text and '"asOf":"' + today in text
            ind = await T.run(gw, "get_order_wins", {"industry": "railway wagons", "limit": 5})
            assert not ind["error"] and SYM in ind["text"]
            none = await T.run(gw, "get_order_wins", {"industry": "no such industry words"})
            assert not none["error"] and "No order win is held" in none["text"]
        finally:
            await gw.aclose()
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM order_win WHERE symbol = $1", SYM)       # the test database only
            await conn.execute("DELETE FROM feed_items WHERE symbol = $1", SYM)
            await conn.execute("DELETE FROM companies WHERE symbol = $1", SYM)
