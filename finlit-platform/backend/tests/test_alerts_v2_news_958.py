"""Task #958, step 5: company news. The sorter and the size on lines that real filings of 4 Oct 2026 to 1 Jan 2027 carry, then the run on a real database: the same
news from two exchanges, the files that must be read, the review page, and who gets an alert."""
import json
from datetime import datetime, timedelta

import pytest

from finlit.alerts2 import news, newskinds, options
from finlit.alerts2 import newssort as ns
from finlit.alerts2.text import IST
from test_alerts_v2_runs_958 import World, at
from test_integration import store  # noqa: F401  (fixture)

REG30 = "Regulation 30 of SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015"
SORTED = [   # category, title, the filing's words, kind, what
    ("Fraud/Default/Arrest", "X Limited has informed the Exchange about Fraud/Default/Arrest", "Of default on bank loan account", "fraud", "default"),
    ("General Updates", "X Limited has informed the Exchange about the Misappropriation of its funds involving the company's former CFO", None, "fraud", "fraud"),
    ("Corporate Insolvency Resolution Process", "X has informed the Exchange about filing of application by Indian Bank under Section 7 of the Insolvency and Bankruptcy Code, 2016", None, "fraud", "insolvency"),
    ("Corporate Insolvency Resolution Process", "X has informed the Exchange about the intimation of 29th COC meeting", None, "left_out", ""),
    ("Initiation of Forensic Audit", "X has informed the Exchange about Initiation of Forensic Audit", None, "fraud", "forensic"),
    ("Delay/default in the payment of fines/penalties/dues etc. to authority", "X has informed the Exchange about Delay/default in the payment of fines/penalties/dues etc. to authority",
     "Order dated 21st December, 2026 passed by the Office of the Assistant Commissioner, GST", "action", "tax"),
    ("Resignation", "Insolation Energy Limited has informed the Exchange regarding Resignation of Mr Ravi Dusad as Chief Financial Officer of the company w.e.f. December 14, 2026.", None, "resignation", "CFO"),
    ("Resignation of Statutory Auditor", "X has informed the Exchange about Resignation of Statutory Auditor", None, "resignation", "auditor"),
    ("Resignation", "X has informed the Exchange regarding Resignation of M/s. Nath Ahuja & Co. as Internal Auditor of the company", None, "left_out", ""),
    ("Cessation", "X has informed the Exchange regarding Cessation of Mr S Devarajan as Independent Director of the company w.e.f. December 1", None, "left_out", ""),
    ("Company Update", f"Disclosure under {REG30} - Cessation of term of Managing Director of the Company", None, "left_out", ""),
    ("Cessation", "X has informed the Exchange regarding Cessation of Mr Pradeep Jain as Chief Financial Officer of the company", None, "not_sure", "resignation"),
    ("Retirement", "X has informed the Exchange regarding Retirement of Mr A as Managing Director of the company", None, "left_out", ""),
    ("Action(s) taken or orders passed", "X has informed the Exchange about Action(s) taken or orders passed", "The Securities and Exchange Board of India (\u201cSEBI\u201d) has passed an Adjudication Order", "action", "sebi"),
    ("Action(s) taken or orders passed", "X has informed the Exchange about Action(s) taken or orders passed", f"Under {REG30} we inform you of an order of the GST Appellate Authority, Noida", "action", "tax"),
    ("General Updates", "X has informed the Exchange about General Updates", "The Enforcement Directorate, Ministry of Finance, conducted search proceedings at the registered office", "action", "search"),
    ("Action(s) initiated or orders passed", "NSE has levied a fine on the Company for delayed compliance with Regulation 33 of the SEBI (LODR) Regulations, 2015.", None, "left_out", ""),
    ("Updates", "X has informed the Exchange regarding receipt of Income Tax Refund under Income Tax Act, 1961.", None, "left_out", ""),
    ("Credit Rating", "X has informed the Exchange about Credit Rating", "CARE Ratings has revised the rating from CARE A- to CARE BBB+", "rating_cut", "cut"),
    ("Credit Rating", "X has informed the Exchange about Credit Rating", "The rating was revised from CARE BBB+ to CARE A-", "left_out", ""),
    ("Credit Rating", "X has informed the Exchange about Credit Rating", "ICRA has reaffirmed the rating; the outlook was revised from Stable to Negative", "left_out", ""),
    ("Credit Rating", "X has informed the Exchange about Credit Rating", "ICRA AA, the outlook was changed from Stable to Negative", "rating_cut", "outlook"),
    ("Credit Rating- Others", "X has informed the Exchange about ESG Rating.", None, "left_out", ""),
    ("Buyback", "Buyback: The Board approved buyback of up to 82,50,000 fully paid-up equity shares", None, "buyback_bonus", "buyback"),
    ("Updates", "X has informed the Exchange regarding 'Board Meeting to be held to consider and approve Issuance of Bonus Equity", None, "left_out", ""),
    ("Buyback", "X has informed the Exchange about the Letter of Offer for the Buyback.", None, "left_out", ""),
    ("Bagging/Receiving of orders/contracts", "KEC International wins New Orders of Rs. 1,030 crores", None, "order", "won"),
    ("General Updates", "Magellanic Cloud Limited Secures Purchase Order Worth \u20b93.39 Crore (Inclusive of GST) from Webfil Limited", None, "order", "won"),
    ("Updates", "X has informed the Exchange regarding cancellation of work order by NHAI", None, "order", "lost"),
    ("Bagging/Receiving of orders/contracts", "RITES Limited has informed the Exchange about RITES emerges as Lowest Bidder (L-1) in tender floated by THDC India Limited.", None, "left_out", ""),
    ("Awarding of order(s)/contract(s)", "X has informed the Exchange about Award of Purchase Orders to Avudari Engineering Limited", None, "left_out", ""),
    ("Acquisition", "X has informed the Exchange about Acquisition of SmartSchool Education Limited.", None, "deal", "bought"),
    ("Acquisition", "X has informed the Exchange about incorporation of step-down subsidiary company", None, "left_out", ""),
    ("Updates", "X has informed the Exchange regarding Share Purchase Agreement with RRWL for sale of its entire stake held in EPAVO Electricals", None, "deal", "sold"),
    ("Disruption of Operations", "X has informed the Exchange about fire incident at its plant situated at Sanand, Gujarat", None, "plant", "fire"),
    ("General Updates", "X has informed the Exchange about Receipt of Insurance Claim in respect of Fire Incident at the Company's Unit.", None, "left_out", ""),
    ("General Updates", "Bank Of Baroda has informed the Exchange about Notice of Strike", None, "left_out", ""),
    ("Press Release", "Alembic Pharmaceuticals Limited receives USFDA Final Approval for Binimetinib Tablets, 15 mg and 45 mg.", None, "licence", "won"),
    ("Granting/withdrawal/surrender/cancellation/suspension of key licenses/ regulatory approvals", "X has informed the Exchange about renewal of Certificate of Registration", None, "left_out", ""),
    ("Trading Window", "X has informed the Exchange about Trading Window closure", None, "left_out", ""),
    ("Copy of Newspaper Publication", "X has informed the Exchange about Copy of Newspaper Publication", None, "left_out", ""),
    ("Investor Presentation", "X has informed the Exchange about Investor Presentation", None, "left_out", ""),
]


@pytest.mark.parametrize("cat,title,text,kind,what", SORTED, ids=[f"{i}-{x[3]}" for i, x in enumerate(SORTED)])
def test_the_ten_kinds(cat, title, text, kind, what):
    s = ns.sort(cat, title, text)
    assert s.kind == kind and (not what or s.what == what), s


def test_a_heading_that_says_nothing_is_read_not_guessed():
    for cat in ("Bagging/Receiving of orders/contracts", "Credit Rating", "Action(s) taken or orders passed", "General Updates", "Disruption of Operations"):
        s = ns.sort(cat, f"X Limited has informed the Exchange about {cat}")
        assert s.read and s.kind in ("order", "not_sure"), (cat, s)
    assert ns.sort("General Updates", "X has informed the Exchange about General Updates", "Regula\u019fon 30: Receipt of LeƩer of Acceptance from the Railways").kind == "order"


def test_the_size():
    for text, want in (("order worth Rs 523.21 crore", 523.21), ("orders amounting to INR 70.8 crores for supply", 70.8), ("Contract value of \u20b95,600.99 Crores", 5600.99), ("an order worth Rs 21.93 Lakhs", 0.2193),
                       ("an Order, valued at Rs.58,32,42,345/- inclusive GST", 58.3242), ("secured new order worth approximately Rs. 1", None), ("an order worth USD 12 million", None),
                       ("an order of Rs. 20 crore and another order of Rs. 35 crore", None), ("orders of Rs. 20 crore and Rs. 35 crore aggregating to Rs. 55 crore", 55.0),
                       ("a contract; our order book is Rs. 9,000 crore", None), ("The order is for valves", None)):
        assert ns.amount(text, "order") == want, text
    assert ns.amount("GST demand of \u20b94,99,37,681/- comprising Tax, Interest and penalty", "action") == 4.9938


def test_every_sentence_is_a_fact_with_its_size():
    from finlit.learn.checks import check_words
    assert ns.said("order", "won", 340, 9.2, "sales") == "won a \u20b9340 Cr order, 9.20% of last year's sales" or ns.said("order", "won", 340, 9.2, "sales").startswith("won a \u20b9340 Cr order, 9")
    assert ns.said("order", "won", 340, 9.0, "sales") == "won a \u20b9340 Cr order, 9% of last year's sales"
    for k, whats in {"fraud": ("forensic", "default", "arrest", "fraud", "insolvency"), "resignation": ("auditor", "CFO", "CEO", "managing director"), "action": ("search", "agency", "sebi", "tax"), "rating_cut": ("cut", "outlook"),
                     "buyback_bonus": ("buyback", "bonus"), "order": ("won", "lost"), "deal": ("sold", "merger", "bought"), "promoter": ("sale", "pledge"), "plant": ("start", "shut", "fire", "strike"), "licence": ("won", "lost")}.items():
        assert k in newskinds.IDS
        for w_ in whats:
            t = ns.said(k, w_, 340 if k in ("order", "deal", "action", "fraud") else None, 9, "sales")
            assert 8 <= len(t) <= 120 and not check_words("x", t) and news.checked_headline(t) == t and "  " not in t, t


# ------------------------------------------------------------------------------------------------------------------ on a real database

pytest_db = pytest.mark.integration
NOW = at(11, 12)
NSE = "https://nsearchives.nseindia.com/corporate/{}_23122026{}_x.pdf"


class NewsWorld(World):
    def __init__(self, store):  # noqa: F811
        super().__init__(store)
        self.files, self.asked = {}, []

    async def filing(self, sym, cat, title, link=None, lead=None, day="2026-12-23", seen=None):
        link = link or NSE.format(sym, "110200") + f"?{len(self.asked)}{title[:5]}{cat[:4]}".replace(" ", "")
        return (await self.sql("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, lead, created_at) VALUES ('news', $1, $2, $2, 'Exchange filing', $3, $4::text::date, $5, true, $6, $7, $8) "
                               "RETURNING id", title, sym, link, day, cat, f"{sym}{title}{link}", lead, seen or NOW - timedelta(minutes=8)))[0][0]

    async def figures(self, sym, sales=1000, profit=100, cap=5000):
        await self.sql("INSERT INTO scores (symbol, statement, model, market_cap, metrics) VALUES ($1, 'consolidated', 'general', $2, $3::jsonb)", sym, cap, json.dumps({"revenue": sales, "net_profit": profit}))

    async def run(self, now=NOW, **kw):
        return await news.run(self.store, now, self, **kw)

    async def pdf(self, link, cap=None):           # the fetcher: a file is its own text
        from finlit.earnings import transcripts as T
        self.asked.append(link)
        if link not in self.files:
            raise T.FetchFailed("gone")
        return self.files[link].encode()

    async def news(self):
        return await self.sql("SELECT * FROM company_news ORDER BY id")


@pytest.fixture
async def n(store, monkeypatch):  # noqa: F811
    from finlit.earnings import transcripts as T
    monkeypatch.setattr(T, "extract_pages", lambda b, max_pages=4: [b.decode()] if b else [])
    await store.redis.flushdb()
    x = NewsWorld(store)
    await x.sql("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
    await x.names("SATPURA", "MALABAR")
    await x.figures("MALABAR")
    return x


@pytest_db
async def test_off_reads_nothing(n):
    await n.sql("UPDATE feature_flags SET enabled = false WHERE name = 'alerts_v2'")
    await n.filing("MALABAR", "Resignation", "M has informed the Exchange regarding Resignation of Mr A as Chief Financial Officer")
    assert (await n.run())["status"] == "off" and not await news.due(n.store) and not await n.news()


@pytest_db
async def test_an_order_is_measured_reviewed_and_sent_once(n):
    u, other = await n.member(held=("MALABAR",)), await n.member("ravi", held=("SATPURA",))
    await n.filing("MALABAR", "Bagging/Receiving of orders/contracts", "Malabar Limited has informed the Exchange about Bagging of orders worth Rs. 90 crore")
    await n.filing("MALABAR", "Trading Window", "Malabar Limited has informed the Exchange about Trading Window closure")
    did = await n.run()
    assert did["filings"] == 2 and did["order"] == 1 and did["left_out"] == 1 and did["alerts"] == 0
    r, = await n.news()
    assert (r["kind"], r["review"], r["headline"]) == ("order", "waiting", "won a \u20b990 Cr order, 9% of last year's sales") and not await n.sent()
    async with n.pool.acquire() as conn:
        out = await news.decide(conn, r["id"], True, None, None, "team@example.com", NOW)
        with pytest.raises(news.Refused):
            await news.decide(conn, r["id"], False, None, None, "team@example.com", NOW)
    assert out["review"] == "approved" and not out["changed"]
    assert (await n.run())["alerts"] == 1 and (await n.run())["alerts"] == 0
    e, = await n.sent()
    assert e["user_id"] == u and other != u and e["title"] == "Malabar won a \u20b990 Cr order, 9% of last year's sales"
    assert e["body"] == "News on Malabar: won a \u20b990 Cr order, 9% of last year's sales. It was filed with the exchange at 11:02 am."
    assert json.loads(e["facts"])["tpl"] == ["finlit_company_news", ["Malabar", "won a \u20b990 Cr order, 9% of last year's sales", "11:02 am"]]


@pytest_db
async def test_small_ones_are_left_out_and_unreadable_sizes_wait(n):
    await n.figures("SATPURA", profit=-4)
    await n.filing("MALABAR", "Bagging/Receiving of orders/contracts", "Malabar Limited has informed the Exchange about Bagging of orders worth Rs. 40 crore")          # 4% of sales
    await n.filing("MALABAR", "Acquisition", "Malabar Limited has informed the Exchange about Acquisition of Xyz Private Limited", lead="for a total consideration of Rs. 300 crore")   # 6% of value
    link = NSE.format("SATPURA", "100000")
    n.files[link] = "We have received an order from the GST department with a demand of Rs. 12 crore towards tax and penalty for the year 2022 to 2023"
    await n.filing("SATPURA", "Action(s) taken or orders passed", "Satpura Limited has informed the Exchange about Action(s) taken or orders passed", link)
    await n.filing("MALABAR", "Awarding of order(s)/contract(s)", "Malabar Limited has informed the Exchange about receipt of an order from Sulzer Pumps", NSE.format("MALABAR", "103000"))
    did = await n.run()
    rows = {r["guess"]: r for r in await n.news()}
    assert rows["deal"]["kind"] == "deal" and float(rows["deal"]["size_percent"]) == 6 and rows["deal"]["headline"] == "agreed a takeover worth \u20b9300 Cr, 6% of its market value"
    assert rows["action"]["kind"] == "not_sure" and "no profit" in rows["action"]["why"] and float(rows["action"]["size_value"]) == 12
    assert "order" not in rows and did["files_read"] == 1 and did["left_to_read"] == 1                # the second file failed: asked again later
    assert (await n.sql("SELECT why FROM company_news_filings WHERE sorted = 'left_out'"))[0][0] == "below 5% of last year's sales"
    asked = len(n.asked)
    await n.run(NOW + timedelta(minutes=5))
    assert len(n.asked) == asked                                                                       # not before its time
    for k in (1, 2):
        await n.run(NOW + timedelta(minutes=45 * k))
    r = [r for r in await n.news() if r["guess"] == "order"][0]
    assert r["kind"] == "not_sure" and r["why"] == "The file could not be opened" and len(n.asked) == asked + 2


@pytest_db
async def test_nse_and_bse_are_one_piece_of_news(n):
    bse = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/a.pdf"
    await n.filing("MALABAR", "Company Update", "Resignation of Statutory Auditor", bse, seen=NOW - timedelta(minutes=50))
    await n.run()
    await n.filing("MALABAR", "Resignation of Statutory Auditor", "Malabar Limited has informed the Exchange about Resignation of Statutory Auditor")
    await n.run()
    r, = await n.news()
    assert [s["source"] for s in json.loads(r["sources"])] == ["BSE", "NSE"]
    await n.filing("MALABAR", "Resignation", "Malabar Limited has informed the Exchange regarding Resignation of Mr B as Chief Financial Officer", NSE.format("MALABAR", "110300").replace("23122026", "25122026"), day="2026-12-25",
                   seen=at(11, 5) + timedelta(days=2))
    await n.run(NOW + timedelta(days=2))
    assert len(await n.news()) == 2                                                                    # two days later: news of its own


@pytest_db
async def test_once_a_day_is_one_evening_message(n):
    u = await n.member(held=("MALABAR", "SATPURA"))
    await n.sql("INSERT INTO alert_automatic (user_id, alert, frequency, channel, is_on) VALUES ($1, 'company_news', 'day', 'whatsapp', true)", u)
    await n.filing("MALABAR", "Resignation", "M has informed the Exchange regarding Resignation of Mr A as Chief Financial Officer")
    await n.filing("SATPURA", "Initiation of Forensic Audit", "S has informed the Exchange about Initiation of Forensic Audit")
    async with n.pool.acquire() as conn:
        await options.put(conn, "news_review", False, "test")
    assert (await n.run())["alerts"] == 2
    m, = await n.queue()
    assert m["n"] == 2 and m["send_after"].astimezone(IST) == at(19)
    await n.filing("MALABAR", "Press Release", "Malabar Limited receives USFDA Final Approval for Binimetinib Tablets", seen=at(19, 20))
    await n.run(at(19, 30))
    assert [x["send_after"].astimezone(IST) for x in await n.queue()] == [at(19), at(19) + timedelta(days=1)]


@pytest_db
async def test_without_review_only_the_sure_ones_go(n):
    await n.member(held=("MALABAR",))
    async with n.pool.acquire() as conn:
        await options.put(conn, "news_review", False, "test")
    await n.filing("MALABAR", "Cessation", "M has informed the Exchange regarding Cessation of Mr A as Chief Financial Officer", "https://nsearchives.nseindia.com/corporate/x.zip")
    await n.filing("MALABAR", "Initiation of Forensic Audit", "M has informed the Exchange about Initiation of Forensic Audit")
    assert (await n.run())["alerts"] == 1
    assert {(r["kind"], r["review"]) for r in await n.news()} == {("fraud", "approved"), ("not_sure", "waiting")}


@pytest_db
async def test_promoter_sales_and_pledges(n):
    await n.member(held=("MALABAR",))

    async def trade(sym, how, pct, form="pit_form_c", direction="disposed", promoter=True, row=0):
        await n.sql("INSERT INTO insider_trade (symbol, source, form, person, promoter, direction, how, shares, change_pct, filed, doc_key, row_no, checked, read_at) VALUES ($1, 'filing_pdf', $2, 'P', $3, $4, $5, 100, $6, '2026-12-23', $7, $8, 'ok', $9)",
                    sym, form, promoter, direction, how, pct, f"{sym}{how}{form}", row, NOW)
    await trade("MALABAR", "sale", -0.7)
    await trade("MALABAR", "sale", -0.5, row=1)
    await trade("MALABAR", "sale", -1.2, "sast_29_2")                 # the same sale in the other form
    await trade("SATPURA", "sale", -0.9)                              # below 1 point
    await trade("SATPURA", "gift", -5)
    await trade("SATPURA", "purchase", 3, direction="acquired")
    assert (await n.run())["promoter"] == 1 and (await n.run())["promoter"] == 0
    r, = await n.news()
    assert r["headline"] == "had 1.20% of the company sold by its promoters" and r["kind"] == "promoter"


@pytest_db
async def test_the_review_page_needs_an_administrator_and_a_plain_fact(n):
    await n.filing("MALABAR", "Cessation", "M has informed the Exchange regarding Cessation of Mr A as Chief Financial Officer", "https://nsearchives.nseindia.com/corporate/x.zip")
    await n.filing("MALABAR", "Initiation of Forensic Audit", "M has informed the Exchange about Initiation of Forensic Audit")
    await n.run()
    async with n.pool.acquire() as conn:
        page = await news.listing(conn, "waiting", NOW)
        a, b = page["news"]                                            # newest first
        assert (a["kind"], b["kind"], b["guess"], b["why"]) == ("fraud", None, "resignation", "The file is not a PDF") and a["sources"][0]["source"] == "NSE"
        for kind, text, part in ((None, "said that its CFO has left", "Choose the kind"), ("resignation", "had a good year and a new order", "view"), ("resignation", "should sell now: CFO left the company", "advice"),
                                 ("resignation", "Malabar Limited said its CFO left", "Ltd"), ("nonsense", "said that its CFO has left", "Choose the kind"), ("resignation", "left", "8 to 160")):
            with pytest.raises(news.Refused, match=part):
                await news.decide(conn, b["id"], True, kind, text, "t", NOW)
        assert (await news.decide(conn, b["id"], True, "resignation", "said that its CFO has left.", "t", NOW))["headline"] == "said that its CFO has left"
        assert (await news.decide(conn, a["id"], True, None, "reported that a forensic audit has started", "t", NOW))["changed"]
        c = await news.counts(conn, datetime.now(IST))
        assert (c["filings"], c["kinds"]["fraud"], c["not_sure"], c["approved"], c["sure"], c["wrong"]) == (2, 1, 1, 2, 1, 1)      # one the rules were sure of, and it was changed
        with pytest.raises(news.Refused, match="Already"):
            await news.decide(conn, a["id"], True, None, None, "t", NOW)
    from fastapi.testclient import TestClient  # noqa: F401 - the routes are checked with the rest of the API below
    from finlit.alerts2 import admin
    from finlit.auth.routes import admin_ctx
    for r in admin.router.routes:
        assert any(d.call is admin_ctx for d in r.dependant.dependencies), r.path


@pytest_db
async def test_old_news_is_not_sent(n):
    await n.member(held=("MALABAR",))
    await n.filing("MALABAR", "Initiation of Forensic Audit", "M has informed the Exchange about Initiation of Forensic Audit")
    await n.run()
    r, = await n.news()
    async with n.pool.acquire() as conn:
        with pytest.raises(news.Refused, match="too old"):
            await news.decide(conn, r["id"], True, None, None, "t", NOW + timedelta(days=5))
        assert [x["id"] for x in (await news.listing(conn, "late", NOW + timedelta(days=5)))["news"]] == [r["id"]]
